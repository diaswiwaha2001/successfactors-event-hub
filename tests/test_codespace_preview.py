import os
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from backend.codespace_preview import CodespaceSettings, authorize_codespace


class CodespacePreviewTests(unittest.TestCase):
    def test_requires_managed_environment_and_private_port_confirmation(self):
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(RuntimeError): CodespaceSettings.from_env()
        with patch.dict(os.environ,{'CODESPACES':'true','CODESPACE_NAME':'fixture-space'},clear=True):
            with self.assertRaises(RuntimeError): CodespaceSettings.from_env()
        with patch.dict(os.environ,{'CODESPACES':'true','CODESPACE_NAME':'fixture-space','EVENT_HUB_PRIVATE_PORT':'confirmed'},clear=True):
            self.assertEqual(CodespaceSettings.from_env().origin,'https://fixture-space-8000.app.github.dev')

    def test_guards_host_origin_and_app_session(self):
        settings=CodespaceSettings('https://fixture-space-8000.app.github.dev')
        app=FastAPI()
        @app.middleware('http')
        async def gate(request,call_next):
            return await authorize_codespace(request,call_next,settings,'fixture-cookie','fixture-session')
        @app.get('/api/employees')
        async def employees(): return {'employees':[]}
        with TestClient(app,base_url=settings.origin) as client:
            self.assertEqual(client.get('/api/employees').status_code,401)
            client.cookies.set('fixture-cookie','fixture-session')
            self.assertEqual(client.get('/api/employees').status_code,200)
            self.assertEqual(client.get('/api/employees',headers={'Origin':'https://attacker.example'}).status_code,403)
            self.assertEqual(client.get('/api/employees',headers={'Host':'attacker.example'}).status_code,403)
            self.assertEqual(client.get('/api/employees',headers={'Sec-Fetch-Site':'cross-site'}).status_code,403)


if __name__=='__main__': unittest.main()
