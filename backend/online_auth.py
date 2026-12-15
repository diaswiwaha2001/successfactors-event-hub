"""GitHub OAuth + PKCE, an explicit account-ID allowlist, and server-side sessions.

Only opaque session IDs reach the browser. GitHub tokens and SAP credentials never do.
"""
import base64
import hashlib
import os
import secrets
import time
from dataclasses import dataclass
from http.cookies import SimpleCookie
from urllib.parse import urlencode, urlparse

import httpx
import ssl
import truststore
from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.datastructures import MutableHeaders

COOKIE = "__Host-event_hub_session"


@dataclass(frozen=True)
class OnlineSettings:
    origin: str
    client_id: str
    client_secret: str
    allowed_ids: frozenset[str]
    session_seconds: int = 1800

    @classmethod
    def from_env(cls):
        origin = os.environ.get("APP_PUBLIC_URL", "").rstrip("/")
        parsed = urlparse(origin)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment:
            raise RuntimeError("Online deployment requires APP_PUBLIC_URL to be an HTTPS origin.")
        client_id = os.environ.get("GITHUB_OAUTH_CLIENT_ID", "")
        client_secret = os.environ.get("GITHUB_OAUTH_CLIENT_SECRET", "")
        allowed_ids = frozenset(value.strip() for value in os.environ.get("APP_ALLOWED_GITHUB_IDS", "").split(",") if value.strip())
        if not client_id or not client_secret or not allowed_ids or any(not value.isdigit() for value in allowed_ids):
            raise RuntimeError("Online deployment requires GitHub OAuth credentials and an explicit numeric account-ID allowlist.")
        return cls(origin, client_id, client_secret, allowed_ids)

    @property
    def callback_url(self):
        return self.origin + "/auth/github/callback"


class ServerSessions:
    """Bounded, process-local storage. A restart requires users to sign in again."""
    def __init__(self, seconds=1800):
        self.seconds = seconds
        self.records = {}

    def get(self, identifier):
        record = self.records.get(identifier)
        if record and record["expires"] > time.time():
            return dict(record["data"])
        if identifier:
            self.records.pop(identifier, None)
        return {}

    def put(self, identifier, data, rotate=False):
        now = time.time()
        if rotate or identifier not in self.records:
            if identifier:
                self.records.pop(identifier, None)
            identifier = secrets.token_urlsafe(32)
            expires = now + self.seconds
        else:
            expires = self.records[identifier]["expires"]
        self.records = {key: record for key, record in self.records.items() if record["expires"] > now}
        if len(self.records) >= 10000:
            raise RuntimeError("Session capacity reached.")
        self.records[identifier] = {"data": dict(data), "expires": expires}
        return identifier


class ServerSessionMiddleware:
    def __init__(self, app, store):
        self.app, self.store = app, store

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        cookies = SimpleCookie()
        try:
            cookies.load(headers.get(b"cookie", b"").decode())
        except Exception:
            cookies = SimpleCookie()
        identifier = cookies[COOKIE].value if COOKIE in cookies else ""
        session = self.store.get(identifier)
        scope["session"] = session

        async def send_session(message):
            if message["type"] == "http.response.start":
                cookie = SimpleCookie()
                if session:
                    rotate = bool(session.pop("_rotate", False))
                    token = self.store.put(identifier, session, rotate=rotate)
                    cookie[COOKIE] = token
                    cookie[COOKIE]["max-age"] = self.store.seconds
                elif identifier:
                    self.store.records.pop(identifier, None)
                    cookie[COOKIE] = ""
                    cookie[COOKIE]["max-age"] = 0
                if cookie:
                    cookie[COOKIE]["path"] = "/"
                    cookie[COOKIE]["secure"] = True
                    cookie[COOKIE]["httponly"] = True
                    cookie[COOKIE]["samesite"] = "Lax"
                    MutableHeaders(scope=message).append("set-cookie", cookie[COOKIE].OutputString())
            await send(message)
        await self.app(scope, receive, send_session)


def github_allowed(identity, settings):
    identifier = identity.get("id") if isinstance(identity, dict) else None
    return isinstance(identifier, int) and not isinstance(identifier, bool) and str(identifier) in settings.allowed_ids


def install_online(app, settings):
    store = ServerSessions(settings.session_seconds)
    # Add after the application guard so session handling wraps it.
    app.add_middleware(ServerSessionMiddleware, store=store)

    @app.get("/auth/login")
    async def login(request: Request):
        request.session.clear()
        verifier = secrets.token_urlsafe(48)
        state = secrets.token_urlsafe(32)
        request.session["oauth"] = {"state": state, "verifier": verifier, "created": time.time()}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        query = urlencode({"client_id": settings.client_id, "redirect_uri": settings.callback_url,
                           "scope": "read:user", "state": state, "code_challenge": challenge,
                           "code_challenge_method": "S256", "allow_signup": "false"})
        return RedirectResponse("https://github.com/login/oauth/authorize?" + query, status_code=302)

    @app.get("/auth/github/callback")
    async def callback(request: Request):
        pending = request.session.pop("oauth", None)
        supplied = request.query_params.get("state", "")
        code = request.query_params.get("code", "")
        if not pending or not supplied or not secrets.compare_digest(supplied, pending["state"]) or time.time() - pending["created"] > 600 or not code or len(code) > 1000:
            request.session.clear()
            return HTMLResponse("<h1>Sign-in could not be verified</h1><a href='/auth/login'>Start a new sign-in</a>", status_code=400)
        try:
            async with httpx.AsyncClient(verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), timeout=30, follow_redirects=False) as http:
                response = await http.post("https://github.com/login/oauth/access_token", headers={"Accept": "application/json"}, data={
                    "client_id": settings.client_id, "client_secret": settings.client_secret, "code": code,
                    "redirect_uri": settings.callback_url, "code_verifier": pending["verifier"],
                })
                if response.status_code != 200:
                    raise ValueError("Token exchange failed")
                token = response.json().get("access_token")
                if not isinstance(token, str) or not token:
                    raise ValueError("Token missing")
                profile = await http.get("https://api.github.com/user", headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"})
                if profile.status_code != 200:
                    raise ValueError("Identity lookup failed")
                identity = profile.json()
                # Discard GitHub tokens; only verified, allowlisted identity is retained.
                token = None
        except (httpx.HTTPError, ValueError, TypeError):
            request.session.clear()
            return HTMLResponse("<h1>Sign-in failed</h1><a href='/auth/login'>Try again</a>", status_code=401)
        if not github_allowed(identity, settings):
            request.session.clear()
            return HTMLResponse("<h1>Access denied</h1><p>This account is not approved to view the live workspace.</p>", status_code=403)
        request.session.clear()
        request.session.update(identity={"id": identity["id"], "login": str(identity.get("login", ""))}, _rotate=True)
        return RedirectResponse(settings.origin + "/", status_code=302)

    @app.post("/auth/logout")
    async def logout(request: Request):
        request.session.clear()
        return JSONResponse({"signedOut": True})

    @app.get("/signed-out")
    async def signed_out():
        return HTMLResponse("<h1>Signed out</h1><p>Your live workspace session has ended.</p><a href='/auth/login'>Sign in with GitHub</a>")
    return store


async def authorize_online(request, call_next, settings):
    path = request.url.path
    if path != "/healthz" and request.headers.get("host", "").lower().removesuffix(":443") != urlparse(settings.origin).netloc.lower().removesuffix(":443"):
        return JSONResponse({"error": "Unrecognized application host."}, status_code=403)
    origin = request.headers.get("origin")
    if origin and origin != settings.origin:
        return JSONResponse({"error": "Cross-origin access is disabled."}, status_code=403)
    server_webhook = path == "/webhooks/successfactors" and request.method == "POST" and not origin
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin != settings.origin and not server_webhook:
        return JSONResponse({"error": "Same-origin requests are required."}, status_code=403)
    public = {"/healthz", "/auth/login", "/auth/github/callback", "/signed-out", "/style.css", "/script.js", "/live-ui.js", "/runtime-config.js", "/how-it-works.js", "/briefing.html", "/briefing.pdf", "/webhooks/successfactors"}
    identity = request.session.get("identity")
    if path not in public and not github_allowed(identity, settings):
        if path.startswith("/api/") or request.method not in {"GET", "HEAD"}:
            return JSONResponse({"error": "GitHub sign-in is required.", "login": "/auth/login"}, status_code=401)
        return RedirectResponse(settings.origin + "/auth/login", status_code=302)
    response = await call_next(request)
    response.headers.update({"Cache-Control": "no-store, private", "Pragma": "no-cache", "Referrer-Policy": "no-referrer",
                             "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                             "Strict-Transport-Security": "max-age=31536000",
                             "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"})
    return response
