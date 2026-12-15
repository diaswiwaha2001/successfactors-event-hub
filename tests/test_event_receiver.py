"""Only isolated synthetic notifications. Never sends to SAP or the live inbox."""
import base64
import json
import sqlite3
import stat
import tempfile
import unittest
import asyncio
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI
from starlette.requests import Request
from fastapi.testclient import TestClient

from backend.event_receiver import EventInbox, EventReceiver, ReceiverError, ReceiverSettings, callback_problem, normalize_notification


class EventReceiverTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.settings=ReceiverSettings(enabled=True,callback_url='https://approved.example.test/webhooks/successfactors',company_id='FIXTURE',username='fixture-publisher',password='synthetic-fixture-password-'+'x'*32,database=Path(self.directory.name)/'inbox.sqlite3')
        self.receiver=EventReceiver(settings_loader=lambda:self.settings,reader_validator=lambda request:True)  # Test-only reader.
        app=FastAPI();app.include_router(self.receiver.router)
        self.client=TestClient(app,base_url='http://localhost:8000')
        value=base64.b64encode((self.settings.username+':'+self.settings.password).encode()).decode()
        self.headers={'Authorization':'Basic '+value}
        self.payload={'eventType':'Job Transfer','employeeId':'fixture-employee','companyId':'FIXTURE','effectiveDate':'2026-12-15','sourceChangedAt':'2026-12-15T10:00:00Z'}

    def tearDown(self):
        self.client.close();self.directory.cleanup()

    def send(self,payload=None,headers=None):
        return self.client.post('/webhooks/successfactors',json=self.payload if payload is None else payload,headers=self.headers if headers is None else headers)

    def test_acknowledgment_is_durable_and_does_not_claim_business_origin(self):
        response=self.send()
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.json()['accepted'])
        self.assertFalse(response.json()['businessOriginVerified'])
        self.assertTrue(response.json()['deliveryId'].startswith('EH-'))
        records,count=EventInbox(self.settings).read()
        self.assertEqual(count,1)
        self.assertEqual(records[0]['employeeId'],'fixture-employee')
        self.assertIsNone(records[0]['sourceEventId'])
        self.assertEqual(stat.S_IMODE(self.settings.database.stat().st_mode),0o600)

    def test_new_receiver_instance_retains_committed_notification(self):
        self.send()
        replacement=EventReceiver(settings_loader=lambda:self.settings,reader_validator=lambda request:True)  # Test-only reader.
        app=FastAPI();app.include_router(replacement.router)
        with TestClient(app) as client:
            result=client.get('/api/event-notifications').json()
        self.assertEqual(result['count'],1)
        self.assertFalse(result['receiver']['subscriptionConfirmed'])

    def test_disabled_receiver_does_not_create_a_database(self):
        self.settings=ReceiverSettings(database=self.settings.database)
        self.assertEqual(self.send().status_code,503)
        self.assertFalse(self.settings.database.exists())

    def test_authentication_is_required_before_body_processing(self):
        self.assertEqual(self.send(headers={}).status_code,401)
        self.assertEqual(self.send(headers={'Authorization':'Basic invalid'}).status_code,401)
        wrong=base64.b64encode(b'fixture-publisher:wrong').decode()
        self.assertEqual(self.send(headers={'Authorization':'Basic '+wrong}).status_code,401)
        self.assertFalse(self.settings.database.exists())

    def test_basic_scheme_is_case_insensitive(self):
        self.assertEqual(self.send(headers={'Authorization':self.headers['Authorization'].replace('Basic ','basic ')}).status_code,200)

    def test_browser_publication_and_cleartext_external_delivery_are_denied(self):
        self.assertEqual(self.send(headers={**self.headers,'Origin':'https://approved.example.test'}).status_code,403)
        response=self.client.post('http://approved.example.test/webhooks/successfactors',json=self.payload,headers=self.headers)
        self.assertEqual(response.status_code,400)
        self.assertFalse(self.settings.database.exists())

    def test_json_contract_and_company_are_validated(self):
        for payload in [[],{'eventType':'Promotion','employeeId':'fixture-employee'},{'eventType':'Job Transfer'},{**self.payload,'userId':'different'},{**self.payload,'employeeId':'bad\nidentifier'}]:
            self.assertEqual(self.send(payload).status_code,400)
        self.assertEqual(self.send({**self.payload,'companyId':'OTHER'}).status_code,403)
        self.assertFalse(self.settings.database.exists())

    def test_soap_and_oversized_payload_are_not_acknowledged(self):
        soap=self.client.post('/webhooks/successfactors',content='<Envelope/>',headers={**self.headers,'Content-Type':'text/xml'})
        self.assertEqual(soap.status_code,415)
        body=json.dumps({**self.payload,'discarded':'x'*70000})
        result=self.client.post('/webhooks/successfactors',content=body,headers={**self.headers,'Content-Type':'application/json'})
        self.assertEqual(result.status_code,413)
        self.assertFalse(self.settings.database.exists())

    def test_sensitive_unmapped_fields_are_not_retained(self):
        self.send({**self.payload,'salary':'synthetic-sensitive','bankAccount':'synthetic-sensitive','medical':'synthetic-sensitive','email':'synthetic-sensitive'})
        records,_=EventInbox(self.settings).read()
        self.assertNotIn('synthetic-sensitive',json.dumps(records))
        for field in ['salary','bankAccount','medical','email']:self.assertNotIn(field,records[0])

    def test_idempotency_key_reuses_delivery_and_rejects_conflict(self):
        first=self.send(headers={**self.headers,'Idempotency-Key':'fixture-key'})
        second=self.send(headers={**self.headers,'Idempotency-Key':'fixture-key'})
        self.assertTrue(second.json()['duplicate'])
        self.assertEqual(first.json()['deliveryId'],second.json()['deliveryId'])
        conflict=self.send({**self.payload,'departmentCode':'different'},headers={**self.headers,'Idempotency-Key':'fixture-key'})
        self.assertEqual(conflict.status_code,409)
        self.assertEqual(EventInbox(self.settings).read()[1],1)

    def test_source_event_identity_deduplicates_but_identical_unknown_events_do_not(self):
        first=self.send({**self.payload,'sourceEventId':'source-fixture'})
        second=self.send({**self.payload,'sourceEventId':'source-fixture'})
        self.assertEqual(first.json()['deliveryId'],second.json()['deliveryId'])
        self.send();self.send()
        self.assertEqual(EventInbox(self.settings).read()[1],3)

    def test_connectivity_test_is_excluded_from_business_view(self):
        result=self.send({'messageKind':'connectivity-test'})
        self.assertEqual(result.status_code,200)
        default=self.client.get('/api/event-notifications').json()
        self.assertEqual(default['count'],0)
        tests=self.client.get('/api/event-notifications?includeTests=1').json()
        self.assertEqual(tests['count'],1)
        self.assertEqual(tests['notifications'][0]['eventType'],'Receiver Connectivity Test')

    def test_full_inbox_does_not_acknowledge_new_delivery(self):
        self.settings=ReceiverSettings(enabled=True,callback_url=self.settings.callback_url,company_id='FIXTURE',username=self.settings.username,password=self.settings.password,database=self.settings.database,max_records=1)
        self.assertEqual(self.send().status_code,200)
        self.assertEqual(self.send().status_code,503)

    def test_retention_prunes_old_records(self):
        self.send()
        old=(datetime.now(timezone.utc)-timedelta(days=8)).isoformat(timespec='milliseconds')
        with closing(sqlite3.connect(self.settings.database)) as connection:
            connection.execute('UPDATE notifications SET received_at=?',(old,))
            connection.commit()
        self.assertEqual(EventInbox(self.settings).read()[1],0)

    def test_unfamiliar_database_is_not_modified(self):
        self.settings.database.touch(mode=0o600)
        with closing(sqlite3.connect(self.settings.database)) as connection:
            connection.execute('CREATE TABLE preserve_me(value TEXT)')
            connection.commit()
        self.assertEqual(self.send().status_code,503)
        with closing(sqlite3.connect(self.settings.database)) as connection:
            tables=connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        self.assertEqual(tables,[('preserve_me',)])

    def test_status_never_returns_receiver_credentials(self):
        serialized=json.dumps(self.receiver.status())
        self.assertNotIn(self.settings.password,serialized)
        self.assertNotIn(self.settings.username,serialized)

    def test_standalone_router_denies_readers_by_default(self):
        receiver=EventReceiver(settings_loader=lambda:self.settings)
        app=FastAPI();app.include_router(receiver.router)
        with TestClient(app) as client:
            self.assertEqual(client.get('/api/event-notifications').status_code,401)
            self.assertEqual(client.get('/api/event-notifications/stream').status_code,401)

    def test_static_local_and_sf_urls_are_not_receiver_configuration(self):
        for url in ['http://approved.example.test/webhooks/successfactors','https://localhost:8000/webhooks/successfactors','https://owner.github.io/app','https://space-8000.app.github.dev','https://hcm-example.hr.cloud.sap/login','https://approved.example.test/path?token=secret','https://user:password@approved.example.test/path']:
            self.assertIsNotNone(callback_problem(url))
        self.assertIsNone(callback_problem(self.settings.callback_url))


class EventStreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_expired_reader_receives_no_delivery_and_listener_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            settings=ReceiverSettings(enabled=True,callback_url='https://approved.example.test/webhooks/successfactors',company_id='FIXTURE',username='fixture-user',password='x'*48,database=Path(directory)/'unused.sqlite3')
            active={'valid':True}
            receiver=EventReceiver(settings_loader=lambda:settings,reader_validator=lambda request:active['valid'])
            async def incoming():return {'type':'http.request','body':b'','more_body':False}
            request=Request({'type':'http','method':'GET','path':'/api/event-notifications/stream','headers':[],'query_string':b''},receive=incoming)
            response=await receiver.stream(request)
            iterator=response.body_iterator
            self.assertIn('event: ready',await anext(iterator))
            next(iter(receiver.listeners)).put_nowait('EH-synthetic-notice')
            active['valid']=False
            with self.assertRaises(StopAsyncIteration):await anext(iterator)
            self.assertEqual(len(receiver.listeners),0)
            self.assertFalse(settings.database.exists())


if __name__=='__main__':unittest.main()
