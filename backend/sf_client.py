"""SuccessFactors OAuth2 SAML bearer client; employee API traffic is GET-only."""
import asyncio
import base64
import json
import os
import ssl
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
import truststore
from lxml import etree
from signxml import XMLSigner, methods

SAML = "urn:oasis:names:tc:SAML:2.0:assertion"
CONFIG_PATH = Path(os.environ.get("SF_CONFIG_FILE", Path(__file__).parent / ".secrets/sf-config.json"))


class IntegrationError(Exception):
    """Safe error text; does not contain tokens, assertions, or employee payloads."""


def read_config():
    env = {"company_id": os.environ.get("SF_COMPANY_ID"), "base_url": os.environ.get("SF_API_BASE_URL"),
           "user_id": os.environ.get("SF_USER_ID"), "client_id": os.environ.get("SF_CLIENT_ID"),
           "private_key_pem": os.environ.get("SF_PRIVATE_KEY_PEM"), "certificate_pem": os.environ.get("SF_CERTIFICATE_PEM")}
    try:
        config = json.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.exists() else {}
    except (FileNotFoundError, ValueError):
        raise IntegrationError("OAuth configuration is missing. Complete the local certificate/client setup.") from None
    config.update({key: value for key, value in env.items() if value})
    required = ["company_id", "base_url", "user_id", "client_id"]
    if any(not config.get(key) for key in required):
        raise IntegrationError("OAuth client registration is incomplete. Configure the registered client ID locally.")
    if not (config.get("private_key_pem") or config.get("key_file")) or not (config.get("certificate_pem") or config.get("certificate_file")):
        raise IntegrationError("The OAuth signing key and public certificate must be configured server-side.")
    parsed = urlparse(config["base_url"])
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ["", "/"]:
        raise IntegrationError("The SuccessFactors base URL must be an HTTPS origin without credentials or a path.")
    config["base_url"] = config["base_url"].rstrip("/")
    return config


def saml_assertion(config):
    now = datetime.now(timezone.utc)
    stamp = lambda date: date.strftime("%Y-%m-%dT%H:%M:%SZ")
    element = lambda parent, name, **attributes: etree.SubElement(parent, f"{{{SAML}}}{name}", **attributes)
    assertion_id = "_" + uuid.uuid4().hex
    assertion = etree.Element(f"{{{SAML}}}Assertion", nsmap={"saml2": SAML},
                              ID=assertion_id, Version="2.0", IssueInstant=stamp(now))
    element(assertion, "Issuer").text = "www.successfactors.com"
    subject = element(assertion, "Subject")
    element(subject, "NameID", Format="urn:oasis:names:tc:SAML:1.1:nameid-format:unspecified").text = config["user_id"]
    confirmation = element(subject, "SubjectConfirmation", Method="urn:oasis:names:tc:SAML:2.0:cm:bearer")
    element(confirmation, "SubjectConfirmationData", NotOnOrAfter=stamp(now + timedelta(minutes=5)),
            Recipient=config["base_url"] + "/oauth/token")
    conditions = element(assertion, "Conditions", NotBefore=stamp(now - timedelta(minutes=2)),
                         NotOnOrAfter=stamp(now + timedelta(minutes=5)))
    element(element(conditions, "AudienceRestriction"), "Audience").text = "www.successfactors.com"
    authentication = element(assertion, "AuthnStatement", AuthnInstant=stamp(now), SessionIndex=uuid.uuid4().hex)
    context = element(authentication, "AuthnContext")
    element(context, "AuthnContextClassRef").text = "urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport"
    attributes = element(assertion, "AttributeStatement")
    for name, value in {"api_key": config["client_id"], "use_username": "false", "external_user": "false"}.items():
        element(element(attributes, "Attribute", Name=name), "AttributeValue").text = value
    try:
        key = config["private_key_pem"].replace("\\n", "\n").encode() if config.get("private_key_pem") else Path(config["key_file"]).read_bytes()
        certificate = config["certificate_pem"].replace("\\n", "\n").encode() if config.get("certificate_pem") else Path(config["certificate_file"]).read_bytes()
    except OSError:
        raise IntegrationError("The local OAuth key or certificate file is unavailable.") from None
    signed = XMLSigner(method=methods.enveloped, signature_algorithm="rsa-sha256", digest_algorithm="sha256",
                       c14n_algorithm="http://www.w3.org/2001/10/xml-exc-c14n#").sign(
        assertion, key=key, cert=certificate, reference_uri=assertion_id
    )
    return base64.b64encode(etree.tostring(signed)).decode("ascii")


def safe_next_url(base_url, next_link):
    result = urljoin(base_url + "/odata/v2/", next_link)
    base = urlparse(base_url)
    target = urlparse(result)
    if target.scheme != "https" or target.netloc != base.netloc or not target.path.startswith("/odata/v2/") or target.username or target.password or target.fragment:
        raise IntegrationError("SuccessFactors returned an unsafe pagination URL; synchronization stopped.")
    return result


def normalize_employee(row):
    manager = row.get("manager") or {}
    if not isinstance(manager, dict):
        manager = {}
    name = " ".join(str(row.get(key) or "").strip() for key in ["firstName", "lastName"]).strip()
    employee_id = str(row.get("userId") or "")
    if not employee_id:
        raise IntegrationError("An employee response is missing its user ID.")
    return {
        "id": employee_id,
        "name": name or employee_id,
        "initials": "".join(word[0] for word in (name or employee_id).split()[:2]).upper(),
        "department": str(row.get("department") or "Not provided"),
        "division": str(row.get("division") or "Not provided"),
        "title": str(row.get("jobTitle") or "Not provided"),
        "location": str(row.get("location") or "Not provided"),
        "email": str(row.get("email") or "Not provided"),
        "manager": " ".join(str(manager.get(key) or "").strip() for key in ["firstName", "lastName"]).strip() or str(manager.get("userId") or "Not provided"),
        "employmentStatus": "Active" if row.get("status") == "t" else "Inactive" if row.get("status") == "f" else str(row.get("status") or "Unknown"),
        "source": "SuccessFactors OData v2",
    }


class SuccessFactorsClient:
    def __init__(self, transport=None):
        self.config = None
        self.token = None
        self.token_expiry = 0
        self.lock = asyncio.Lock()
        self.http = httpx.AsyncClient(verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT),
                                     timeout=45, follow_redirects=False, transport=transport)

    async def close(self):
        await self.http.aclose()

    async def access_token(self):
        async with self.lock:
            if self.token and time.monotonic() < self.token_expiry:
                return self.token
            self.config = read_config()
            response = await self.http.post(self.config["base_url"] + "/oauth/token", data={
                "client_id": self.config["client_id"], "company_id": self.config["company_id"],
                "grant_type": "urn:ietf:params:oauth:grant-type:saml2-bearer",
                "assertion": saml_assertion(self.config),
            })
            if response.status_code != 200:
                raise IntegrationError(f"OAuth token request rejected (HTTP {response.status_code}). Verify client registration, certificate, user binding, and API host.")
            try:
                payload = response.json()
                self.token = payload["access_token"]
                lifetime = int(payload.get("expires_in", 300))
            except (ValueError, KeyError, TypeError):
                raise IntegrationError("The OAuth server returned an invalid token response.") from None
            self.token_expiry = time.monotonic() + max(1, lifetime - 60)
            return self.token

    async def get(self, url, params=None):
        token = await self.access_token()
        url = safe_next_url(self.config["base_url"], url)
        response = await self.http.get(url, params=params, headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
        if response.status_code == 401:
            self.token_expiry = 0
            # One token refresh only; no authentication retry loop.
            token = await self.access_token()
            response = await self.http.get(url, params=params, headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
        if response.status_code != 200:
            raise IntegrationError(f"SuccessFactors OData read rejected (HTTP {response.status_code}). Check API user permissions and requested fields.")
        try:
            return response.json()
        except ValueError:
            raise IntegrationError("The API returned a non-JSON response. Verify the OData API hostname.") from None

    async def employees(self, progress=None):
        await self.access_token()
        url = self.config["base_url"] + "/odata/v2/User"
        query = {
            "$format": "json", "$top": "200", "$inlinecount": "allpages", "$orderby": "userId asc",
            "$filter": "status eq 't' or status eq 'f'",
            "$select": "userId,firstName,lastName,email,department,division,location,jobTitle,status,manager/userId,manager/firstName,manager/lastName",
            "$expand": "manager",
        }
        params = {**query, "$skip": "0"}
        result = {}
        seen_pages = set()
        total = None
        offset = 0
        limit = int(os.environ.get("SF_MAX_EMPLOYEES", "100000"))
        while url:
            page_identifier = str(httpx.URL(url, params=params)) if params else url
            if page_identifier in seen_pages or len(seen_pages) >= 1000:
                raise IntegrationError("Pagination did not terminate. The incomplete result will not be presented as a full sync.")
            seen_pages.add(page_identifier)
            payload = await self.get(url, params=params)
            data = payload.get("d")
            if not isinstance(data, dict) or not isinstance(data.get("results"), list):
                raise IntegrationError("Unexpected OData employee response format.")
            if data.get("__count") is not None:
                try:
                    total = int(data["__count"])
                except (ValueError, TypeError):
                    raise IntegrationError("Invalid employee count in the OData response.") from None
            for row in data["results"]:
                employee = normalize_employee(row)
                result[employee["id"]] = employee
            offset += len(data["results"])
            if len(result) > limit:
                raise IntegrationError("The employee safety limit was exceeded. Increase SF_MAX_EMPLOYEES explicitly before syncing this tenant.")
            if progress:
                progress(len(result), total)
            next_link = data.get("__next")
            if next_link:
                url = safe_next_url(self.config["base_url"], next_link)
                params = None
            elif data["results"] and ((total is not None and offset < total) or (total is None and len(data["results"]) == 200)):
                # $top caps an OData result; it is not a guarantee of a server-side __next link.
                # Explicit skip pagination fetches the remaining records when __next is absent.
                url = self.config["base_url"] + "/odata/v2/User"
                params = {**query, "$skip": str(offset)}
            else:
                url = None
        if total is not None and len(result) != total:
            raise IntegrationError("The employee count changed or records were missing during pagination. Retry to obtain a consistent snapshot.")
        return list(result.values()), total
