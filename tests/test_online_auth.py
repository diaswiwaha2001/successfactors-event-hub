"""Synthetic online-auth tests: no GitHub/SAP network calls and no real credentials."""
import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import parse_qs, urlparse

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from backend.online_auth import COOKIE, OnlineSettings, authorize_online, github_allowed, install_online


class OnlineAuthTests(unittest.TestCase):
    def setUp(self):
        self.settings=OnlineSettings('https://hub.example.test','fixture-client','fixture-secret',frozenset({'123'}))
        app=FastAPI()
        @app.middleware('http')
        async def gate(request,call_next):
            return await authorize_online(request,call_next,self.settings)
        @app.get('/')
        async def homepage(): return {'private':True}
        @app.get('/api/employees')
        async def employees(): return {'employees':[{'id':'synthetic-profile'}]}
        @app.post('/api/sync')
        async def sync(): return JSONResponse({'phase':'loading'},status_code=202)
        @app.get('/healthz')
        async def health(): return {'status':'ok'}
        self.store=install_online(app,self.settings)
        self.client=TestClient(app,base_url=self.settings.origin,follow_redirects=False)

    def tearDown(self): self.client.close()

    def login(self,identifier=123,login='fixture-owner'):
        begin=self.client.get('/auth/login')
        query=parse_qs(urlparse(begin.headers['location']).query)
        first_cookie=self.client.cookies.get(COOKIE)
        http=SimpleNamespace(post=AsyncMock(return_value=httpx.Response(200,json={'access_token':'synthetic-github-token'})),get=AsyncMock(return_value=httpx.Response(200,json={'id':identifier,'login':login})))
        context=MagicMock()
        context.__aenter__=AsyncMock(return_value=http)
        context.__aexit__=AsyncMock(return_value=False)
        with patch('backend.online_auth.httpx.AsyncClient',return_value=context):
            callback=self.client.get('/auth/github/callback',params={'state':query['state'][0],'code':'synthetic-code'})
        return begin,query,first_cookie,callback,http

    def test_anonymous_api_and_root_are_protected(self):
        self.assertEqual(self.client.get('/api/employees').status_code,401)
        response=self.client.get('/')
        self.assertEqual(response.status_code,302)
        self.assertEqual(response.headers['location'],self.settings.origin+'/auth/login')
        self.assertEqual(self.client.get('/healthz').json(),{'status':'ok'})

    def test_verified_owner_pkce_and_cookie_rotation(self):
        begin,query,first_cookie,callback,http=self.login()
        self.assertEqual(query['code_challenge_method'],['S256'])
        self.assertEqual(len(query['code_challenge'][0]),43)
        self.assertEqual(query['scope'],['read:user'])
        self.assertEqual(query['redirect_uri'],[self.settings.callback_url])
        self.assertEqual(callback.status_code,302)
        current=self.client.cookies.get(COOKIE)
        self.assertNotEqual(current,first_cookie)
        cookie=callback.headers['set-cookie']
        self.assertIn('Secure',cookie)
        self.assertIn('HttpOnly',cookie)
        self.assertIn('SameSite=Lax',cookie)
        self.assertNotIn('synthetic-github-token',str(self.store.records))
        self.assertNotIn('fixture-owner',cookie)
        self.assertEqual(self.store.get(current)['identity']['id'],123)
        self.assertIn('code_verifier',http.post.call_args.kwargs['data'])
        response=self.client.get('/api/employees')
        self.assertEqual(response.status_code,200)
        self.assertIn('no-store',response.headers['cache-control'])

    def test_wrong_id_denied_even_with_owner_login(self):
        _,_,_,callback,_=self.login(identifier=456,login='fixture-owner')
        self.assertEqual(callback.status_code,403)
        self.assertEqual(self.client.get('/api/employees').status_code,401)

    def test_wrong_state_rejected_without_token_exchange(self):
        self.client.get('/auth/login')
        with patch('backend.online_auth.httpx.AsyncClient') as network:
            response=self.client.get('/auth/github/callback?state=wrong&code=synthetic-code')
            self.assertEqual(response.status_code,400)
            network.assert_not_called()

    def test_cross_origin_and_untrusted_host_are_denied(self):
        self.login()
        self.assertEqual(self.client.get('/api/employees',headers={'Origin':'https://attacker.example'}).status_code,403)
        self.assertEqual(self.client.get('/api/employees',headers={'Host':'attacker.example'}).status_code,403)
        self.assertEqual(self.client.post('/api/sync').status_code,403)
        self.assertEqual(self.client.post('/api/sync',headers={'Origin':self.settings.origin}).status_code,202)

    def test_logout_and_expired_session_revoke_access(self):
        self.login()
        identifier=self.client.cookies.get(COOKIE)
        self.store.records[identifier]['expires']=time.time()-1
        self.assertEqual(self.client.get('/api/employees').status_code,401)
        self.login()
        self.assertEqual(self.client.post('/auth/logout',headers={'Origin':self.settings.origin}).status_code,200)
        self.assertEqual(self.client.get('/api/employees').status_code,401)

    def test_missing_config_fails_closed(self):
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(RuntimeError): OnlineSettings.from_env()
        self.assertFalse(github_allowed({'id':456,'login':'fixture-owner'},self.settings))
        self.assertFalse(github_allowed({'id':'123'},self.settings))
        self.assertFalse(github_allowed({'id':True},self.settings))


if __name__=='__main__': unittest.main()
