"""Credential-free unit tests. Uses synthetic profiles and in-memory HTTP transports only."""
import asyncio
import base64
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from urllib.parse import parse_qs

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from lxml import etree
from signxml import XMLVerifier

from backend.sf_client import IntegrationError, SAML, SuccessFactorsClient, normalize_employee, safe_next_url, saml_assertion


class OAuthTests(unittest.TestCase):
    def test_assertion_signature_and_binding(self):
        with tempfile.TemporaryDirectory() as folder:
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Synthetic test certificate")])
            now = datetime.now(timezone.utc)
            cert = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(12345).not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(days=1)).sign(key,hashes.SHA256())
            key_file = Path(folder)/"key.pem"
            cert_file = Path(folder)/"cert.pem"
            key_file.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
            cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            config = {"client_id":"test-client", "user_id":"fixture-user", "base_url":"https://api.test.example", "key_file":str(key_file), "certificate_file":str(cert_file)}
            xml = base64.b64decode(saml_assertion(config))
            verified = XMLVerifier().verify(xml,x509_cert=cert_file.read_bytes()).signed_xml
            ns = {"s":SAML}
            self.assertEqual(verified.findtext("s:Issuer",namespaces=ns),"www.successfactors.com")
            self.assertEqual(verified.findtext("s:Subject/s:NameID",namespaces=ns),"fixture-user")
            self.assertEqual(verified.findtext("s:AttributeStatement/s:Attribute[@Name='api_key']/s:AttributeValue",namespaces=ns),"test-client")
            self.assertEqual(verified.find("s:Subject/s:SubjectConfirmation/s:SubjectConfirmationData",ns).get("Recipient"),"https://api.test.example/oauth/token")

    def test_unsafe_next_links_are_rejected(self):
        for url in ["http://api.test.example/odata/v2/User", "https://evil.example/odata/v2/User", "https://api.test.example/admin", "https://user:password@api.test.example/odata/v2/User"]:
            with self.assertRaises(IntegrationError): safe_next_url("https://api.test.example",url)

    def test_mapping_does_not_include_sensitive_or_mdf_fields(self):
        employee=normalize_employee({"userId":"fixture-1","firstName":"Test","lastName":"Profile","status":"t","manager":None,"salary":"not-requested","nationalId":"not-requested"})
        self.assertEqual(employee["name"],"Test Profile")
        self.assertEqual(employee["employmentStatus"],"Active")
        for field in ["salary","nationalId","extension"]: self.assertNotIn(field,employee)


class PaginationTests(unittest.IsolatedAsyncioTestCase):
    async def test_manual_sync_discards_cached_token_before_starting(self):
        from backend import app as application
        cached_client=SimpleNamespace(token="synthetic-stale-token",token_expiry=9999999999)
        state={"phase":"error","loaded":5,"total":10,"error":"Previous read rejected"}
        started=asyncio.Event()
        async def wait_for_test():
            await started.wait()
        with patch.object(application,"client",cached_client),patch.object(application,"task",None),patch.object(application,"state",state),patch.object(application,"synchronize",wait_for_test):
            response=await application.sync()
            self.assertEqual(response.status_code,202)
            self.assertIsNone(cached_client.token)
            self.assertEqual(cached_client.token_expiry,0)
            self.assertEqual(state["phase"],"loading")
            self.assertEqual(state["loaded"],0)
            self.assertIsNone(state["error"])
            application.task.cancel()
            with self.assertRaises(asyncio.CancelledError): await application.task

    async def test_all_pages_without_server_next(self):
        requests=[]
        def transport(request):
            requests.append(request)
            if request.url.path=="/oauth/token":
                return httpx.Response(200,json={"access_token":"synthetic-token","expires_in":3600})
            offset=int(request.url.params.get("$skip","0"))
            rows=[{"userId":f"fixture-{i}","firstName":"Synthetic","lastName":str(i),"status":"t"} for i in range(offset,min(offset+200,203))]
            return httpx.Response(200,json={"d":{"results":rows,"__count":"203"}})
        config={"base_url":"https://api.test.example","client_id":"fixture-client","company_id":"fixture-company","user_id":"fixture-user"}
        client=SuccessFactorsClient(transport=httpx.MockTransport(transport))
        try:
            with patch('backend.sf_client.read_config',return_value=config),patch('backend.sf_client.saml_assertion',return_value='synthetic-assertion'):
                rows,total=await client.employees()
            self.assertEqual(len(rows),203)
            self.assertEqual(total,203)
            self.assertEqual(len([r for r in requests if r.method=="GET"]),2)
            self.assertEqual(len([r for r in requests if r.method=="POST"]),1)
            self.assertTrue(all(r.url.path=="/oauth/token" for r in requests if r.method=="POST"))
        finally: await client.close()

    async def test_incomplete_count_is_rejected(self):
        def transport(request):
            if request.url.path=="/oauth/token": return httpx.Response(200,json={"access_token":"synthetic-token"})
            return httpx.Response(200,json={"d":{"results":[],"__count":"2"}})
        client=SuccessFactorsClient(transport=httpx.MockTransport(transport))
        config={"base_url":"https://api.test.example","client_id":"fixture-client","company_id":"fixture-company","user_id":"fixture-user"}
        try:
            with patch('backend.sf_client.read_config',return_value=config),patch('backend.sf_client.saml_assertion',return_value='synthetic-assertion'):
                with self.assertRaises(IntegrationError): await client.employees()
        finally: await client.close()


if __name__=="__main__": unittest.main()
