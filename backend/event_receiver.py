"""Authenticated REST/JSON notification intake for a configured SF Integration Center activity.

No event is generated here. Acknowledgment follows durable, private storage. Transport
authentication is not represented as proof of a business event in the SF monitor.
"""
import asyncio
import base64
import hashlib
import json
import os
import secrets
import sqlite3
import stat
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

WEBHOOK_PATH = "/webhooks/successfactors"
SETTINGS_PATH = Path(__file__).parent / ".secrets/event-receiver.json"
MAX_BODY = 65536
DATABASE_VERSION = 202615


class ReceiverError(Exception):
    def __init__(self, message, status=400):
        self.status = status
        super().__init__(message)


def callback_problem(value):
    if not isinstance(value, str) or any(ord(char) < 32 for char in value):
        return "The approved callback URL must be a plain HTTPS URL."
    try: parsed = urlparse(value or "")
    except ValueError: return "The approved callback URL is invalid."
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        return "An approved HTTPS callback URL without credentials, query, or fragment is required."
    if parsed.hostname in {"localhost", "127.0.0.1", "::1"} or parsed.hostname.endswith((".github.io", ".app.github.dev", ".hr.cloud.sap", ".successfactors.com", ".successfactors.eu", ".sapsf.com")):
        return "Use the approved receiving service, not localhost, GitHub Pages/private Codespaces, or a SuccessFactors server."
    if parsed.path.startswith(("/login", "/odata/")):
        return "Use the receiving application's webhook URL, not the SuccessFactors login or OData URL."
    return None


@dataclass(frozen=True)
class ReceiverSettings:
    enabled: bool = False
    callback_url: str = ""
    company_id: str = ""
    username: str = field(default="", repr=False)
    password: str = field(default="", repr=False)
    database: Path = field(default_factory=lambda: Path(__file__).parent / ".secrets/event-inbox.sqlite3", repr=False)
    retention_hours: int = 168
    max_records: int = 10000

    @classmethod
    def load(cls):
        try:
            values = json.loads(SETTINGS_PATH.read_text()) if SETTINGS_PATH.exists() else {}
        except (OSError, ValueError):
            values = {}
        if not isinstance(values, dict): values = {}
        mapping = {"callback_url":"SF_EVENT_CALLBACK_URL", "company_id":"SF_EVENT_COMPANY_ID",
                   "username":"SF_EVENT_USERNAME", "password":"SF_EVENT_PASSWORD", "database":"SF_EVENT_DATABASE"}
        for key, variable in mapping.items():
            if os.environ.get(variable): values[key] = os.environ[variable]
        enabled = os.environ.get("SF_EVENT_RECEIVER_ENABLED", str(values.get("enabled", False))).lower() in {"1", "true"}
        return cls(enabled=enabled, callback_url=str(values.get("callback_url", "")), company_id=str(values.get("company_id", "")),
                   username=str(values.get("username", "")), password=str(values.get("password", "")),
                   database=Path(values.get("database", Path(__file__).parent / ".secrets/event-inbox.sqlite3")))

    @property
    def problems(self):
        errors = []
        problem = callback_problem(self.callback_url)
        if problem: errors.append(problem)
        if not self.company_id: errors.append("The sender's company ID must be configured.")
        if not self.username or ":" in self.username or len(self.username)>128 or any(ord(char)<32 for char in self.username) or not 32<=len(self.password)<=1024:
            errors.append("Dedicated receiver Basic credentials are required; use a password of at least 32 characters, not the SF admin password.")
        return errors

    @property
    def configured(self):
        return self.enabled and not self.problems

    def public_status(self):
        return {"prepared": True, "enabled": self.enabled, "configured": self.configured,
                "status": "Receiver configured; publisher verification pending" if self.configured else "Awaiting approved endpoint and credentials",
                "callbackUrl": self.callback_url or None, "authentication": "Basic (dedicated receiver credentials)",
                "supportedEvent": "Job Transfer", "transport": "Integration Center REST/JSON",
                "subscriptionConfirmed": False, "sourceVerification": "Corroborate delivery with the SF event monitor",
                "retentionHours": self.retention_hours, "issues": self.problems}


def authenticated(header, settings):
    if not settings.configured or not header or len(header)>8192: return False
    try:
        scheme, value = header.split(" ", 1)
        if scheme.lower() != "basic": return False
        username, password = base64.b64decode(value, validate=True).decode("utf-8").split(":", 1)
    except (ValueError, UnicodeError): return False
    # Compare fixed-size digests without returning/logging either credential.
    return secrets.compare_digest(hashlib.sha256(username.encode()).digest(), hashlib.sha256(settings.username.encode()).digest()) and secrets.compare_digest(hashlib.sha256(password.encode()).digest(), hashlib.sha256(settings.password.encode()).digest())


def clean_string(value, name, maximum=128, required=False):
    if value is None and not required: return None
    if not isinstance(value, str) or len(value) > maximum or (required and not value.strip()) or any(ord(char) < 32 for char in value):
        raise ReceiverError(f"Invalid {name}.")
    return value.strip() or None


def normalize_notification(payload, settings):
    if not isinstance(payload, dict): raise ReceiverError("A JSON object is required.")
    kind = payload.get("messageKind", "business-notification")
    if kind not in {"business-notification", "connectivity-test"}: raise ReceiverError("Unknown messageKind.")
    event_type = clean_string(payload.get("eventType"), "eventType", required=kind != "connectivity-test")
    if kind != "connectivity-test" and event_type.replace(" ", "").lower() != "jobtransfer":
        raise ReceiverError("Only the configured Job Transfer event is supported.")
    if payload.get("employeeId") and payload.get("userId") and payload["employeeId"] != payload["userId"]:
        raise ReceiverError("Conflicting employee identifiers.")
    employee_id = clean_string(payload.get("employeeId", payload.get("userId")), "employeeId", required=kind != "connectivity-test")
    company = clean_string(payload.get("companyId"), "companyId")
    if company and company != settings.company_id: raise ReceiverError("The notification's company does not match this receiver.", 403)
    return {"eventType": "Receiver Connectivity Test" if kind == "connectivity-test" else "Job Transfer",
            "messageKind": kind, "employeeId": employee_id, "companyId": settings.company_id,
            "sourceEventId": clean_string(payload.get("sourceEventId"), "sourceEventId", 256),
            "sourceChangedAt": clean_string(payload.get("sourceChangedAt"), "sourceChangedAt"),
            "effectiveDate": clean_string(payload.get("effectiveDate"), "effectiveDate"),
            "departmentCode": clean_string(payload.get("departmentCode"), "departmentCode"),
            "locationCode": clean_string(payload.get("locationCode"), "locationCode"),
            "status": "Received — authenticated", "authenticationVerified": True,
            "businessOriginVerified": False, "source": "Configured Integration Center channel"}


class EventInbox:
    def __init__(self, settings):
        self.settings = settings

    def connect(self):
        path = self.settings.database
        if not path.parent.exists(): path.parent.mkdir(parents=True, mode=0o700)
        if stat.S_IMODE(path.parent.stat().st_mode) & 0o077:
            raise ReceiverError("The event database requires a private directory (0700).", 503)
        new = False
        if not path.exists():
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor); new = True
        if stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise ReceiverError("The event database must be private (0600).", 503)
        connection = sqlite3.connect(path, timeout=5)
        connection.row_factory = sqlite3.Row
        if new:
            try:
                connection.execute("CREATE TABLE notifications (delivery_id TEXT PRIMARY KEY, dedup_key TEXT UNIQUE, payload_hash TEXT NOT NULL, received_at TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL)")
                connection.execute(f"PRAGMA user_version={DATABASE_VERSION}")
                connection.commit()
            except sqlite3.Error:
                connection.close()
                raise
        else:
            try: version = connection.execute("PRAGMA user_version").fetchone()[0]
            except sqlite3.Error:
                connection.close()
                raise ReceiverError("An unfamiliar or invalid database exists at the configured path; it will not be changed.", 503) from None
            if version != DATABASE_VERSION:
                connection.close()
                raise ReceiverError("An unfamiliar database exists at the configured path; it will not be changed.", 503)
        return connection

    @staticmethod
    def stamp(date): return date.isoformat(timespec="milliseconds")

    def prune(self, connection):
        cutoff = self.stamp(datetime.now(timezone.utc) - timedelta(hours=self.settings.retention_hours))
        connection.execute("DELETE FROM notifications WHERE received_at < ?", (cutoff,))

    def append(self, payload, idempotency_key=None):
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        payload_hash = hashlib.sha256(canonical.encode()).hexdigest()
        key = clean_string(idempotency_key, "Idempotency-Key", 256) if idempotency_key else payload["sourceEventId"]
        dedup = hashlib.sha256((self.settings.company_id + "\0" + key).encode()).hexdigest() if key else None
        connection = self.connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            self.prune(connection)
            if dedup:
                previous = connection.execute("SELECT * FROM notifications WHERE dedup_key=?", (dedup,)).fetchone()
                if previous:
                    if previous["payload_hash"] != payload_hash: raise ReceiverError("Conflicting notification for an existing idempotency key.", 409)
                    connection.commit(); return self.record(previous), True
            if connection.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] >= self.settings.max_records:
                raise ReceiverError("The private inbox is full; delivery has not been acknowledged.", 503)
            received = self.stamp(datetime.now(timezone.utc))
            identifier = "EH-" + uuid.uuid4().hex
            connection.execute("INSERT INTO notifications VALUES (?,?,?,?,?,?)", (identifier, dedup, payload_hash, received, payload["messageKind"], canonical))
            connection.commit()  # No 2xx acknowledgment before durable commit.
            return {**payload, "deliveryId": identifier, "receivedAt": received}, False
        finally: connection.close()

    @staticmethod
    def record(row): return {**json.loads(row["payload"]), "deliveryId": row["delivery_id"], "receivedAt": row["received_at"]}

    def read(self, limit=50, include_tests=False):
        connection = self.connect()
        try:
            self.prune(connection)
            condition = "" if include_tests else "WHERE kind='business-notification'"
            rows = connection.execute(f"SELECT * FROM notifications {condition} ORDER BY received_at DESC, rowid DESC LIMIT ?", (limit,)).fetchall()
            count = connection.execute(f"SELECT COUNT(*) FROM notifications {condition}").fetchone()[0]
            connection.commit()
            return [self.record(row) for row in rows], count
        finally: connection.close()


class EventReceiver:
    def __init__(self, settings_loader=ReceiverSettings.load, reader_validator=lambda request: False):
        self.settings_loader = settings_loader
        self.reader_validator = reader_validator
        self.listeners = set()
        self.router = APIRouter()
        self.router.add_api_route(WEBHOOK_PATH, self.receive, methods=["POST"])
        self.router.add_api_route("/api/event-notifications", self.notifications, methods=["GET"])
        self.router.add_api_route("/api/event-notifications/stream", self.stream, methods=["GET"])

    def status(self): return self.settings_loader().public_status()

    async def receive(self, request: Request):
        settings = self.settings_loader()
        headers = {"Cache-Control": "no-store"}
        if not settings.configured: return JSONResponse({"error": "Receiver disabled or awaiting approved configuration."}, status_code=503, headers=headers)
        if request.url.scheme != "https" and request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
            return JSONResponse({"error": "HTTPS is required. Configure trusted TLS proxy headers on the approved host."}, status_code=400, headers=headers)
        if request.headers.get("origin"): return JSONResponse({"error": "This endpoint accepts authenticated server delivery, not browser publication."}, status_code=403, headers=headers)
        if not authenticated(request.headers.get("authorization"), settings):
            return JSONResponse({"error": "Receiver authentication required."}, status_code=401, headers={**headers, "WWW-Authenticate": 'Basic realm="SF event receiver"'})
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            return JSONResponse({"error": "Configure Integration Center REST/JSON delivery; SOAP/XML is not accepted by this adapter."}, status_code=415, headers=headers)
        try:
            async def body():
                chunks = bytearray()
                async for chunk in request.stream():
                    chunks.extend(chunk)
                    if len(chunks) > MAX_BODY: raise ReceiverError("Notification body exceeds the size limit.", 413)
                return bytes(chunks)
            raw = await asyncio.wait_for(body(), timeout=10)
            payload = json.loads(raw)
            normalized = normalize_notification(payload, settings)
            record, duplicate = EventInbox(settings).append(normalized, request.headers.get("idempotency-key"))
        except ReceiverError as error: return JSONResponse({"error": str(error)}, status_code=error.status, headers=headers)
        except (ValueError, UnicodeError, RecursionError): return JSONResponse({"error": "Invalid JSON notification."}, status_code=400, headers=headers)
        except asyncio.TimeoutError: return JSONResponse({"error": "Notification upload timed out."}, status_code=408, headers=headers)
        except (sqlite3.Error, OSError): return JSONResponse({"error": "The private inbox could not commit delivery; retry is required."}, status_code=503, headers=headers)
        if not duplicate:
            for queue in tuple(self.listeners):
                if queue.full(): queue.get_nowait()
                queue.put_nowait(record["deliveryId"])
        return JSONResponse({"accepted": True, "duplicate": duplicate, "deliveryId": record["deliveryId"],
                             "businessOriginVerified": False, "readOnly": True}, status_code=200, headers=headers)

    async def notifications(self, request: Request):
        if not self.reader_validator(request): return JSONResponse({"error": "Private reader authentication required."}, status_code=401)
        settings = self.settings_loader()
        if not settings.configured: return {"receiver": settings.public_status(), "notifications": [], "count": 0, "readOnly": True}
        try:
            records, count = EventInbox(settings).read(include_tests=request.query_params.get("includeTests") == "1")
        except (ReceiverError, sqlite3.Error, OSError):
            return JSONResponse({"error": "Private event inbox unavailable."}, status_code=503)
        return {"receiver": settings.public_status(), "notifications": records, "count": count, "readOnly": True}

    async def stream(self, request: Request):
        if not self.reader_validator(request): return JSONResponse({"error": "Private reader authentication required."}, status_code=401)
        if not self.settings_loader().configured: return JSONResponse({"error": "Receiver is not configured."}, status_code=409)
        async def updates():
            queue = asyncio.Queue(maxsize=50)
            self.listeners.add(queue)
            try:
                yield "event: ready\ndata: {}\n\n"
                while not await request.is_disconnected():
                    if not self.reader_validator(request): break
                    try:
                        identifier = await asyncio.wait_for(queue.get(), timeout=15)
                        if not self.reader_validator(request): break
                        yield "event: notification\ndata: " + json.dumps({"deliveryId": identifier}) + "\n\n"
                    except asyncio.TimeoutError:
                        if not self.reader_validator(request): break
                        yield ": keepalive\n\n"
            finally: self.listeners.discard(queue)
        return StreamingResponse(updates(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
