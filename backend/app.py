"""Loopback-only live preview. Not suitable for unauthenticated public hosting."""
import asyncio
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from backend.sf_client import IntegrationError, SuccessFactorsClient, read_config
from backend.online_auth import COOKIE as ONLINE_COOKIE, OnlineSettings, authorize_online, install_online, github_allowed
from backend.codespace_preview import CodespaceSettings, authorize_codespace
from backend.event_receiver import EventReceiver

ROOT = Path(__file__).resolve().parent.parent
MODE = os.environ.get("EVENT_HUB_MODE", "local")
if MODE not in {"local", "production", "codespaces"}:
    raise RuntimeError("EVENT_HUB_MODE must be local, production, or codespaces.")
ONLINE = OnlineSettings.from_env() if MODE == "production" else None
CODESPACE = CodespaceSettings.from_env() if MODE == "codespaces" else None
COOKIE = "event_hub_private_session"
SESSION = secrets.token_urlsafe(32)
client = None
task = None
snapshot = []
state = {"phase": "idle", "loaded": 0, "total": None, "lastSync": None, "duration": None, "error": None}


def progress(loaded, total):
    state.update(loaded=loaded, total=total)


async def synchronize():
    global snapshot
    state.update(phase="loading", loaded=0, total=None, error=None)
    start = time.monotonic()
    try:
        rows, total = await client.employees(progress=progress)
        snapshot = rows  # Atomic replacement; partial or failed reads are never published as complete.
        state.update(phase="ready", loaded=len(rows), total=total if total is not None else len(rows),
                     lastSync=datetime.now(timezone.utc).isoformat(), duration=round(time.monotonic() - start, 2))
    except IntegrationError as error:
        state.update(phase="error", error=str(error))
    except (httpx.HTTPError, OSError):
        state.update(phase="error", error="The private API connection failed. Check network access and the local OAuth files.")
    except Exception:
        state.update(phase="error", error="Synchronization failed. No incomplete employee snapshot was published.")


@asynccontextmanager
async def lifespan(application):
    global client, task
    client = SuccessFactorsClient()
    if os.environ.get("SF_DISABLE_STARTUP_SYNC") != "1":
        task = asyncio.create_task(synchronize())
    yield
    if task and not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    await client.close()
    snapshot.clear()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
online_sessions = None
def event_reader_valid(request):
    if ONLINE:
        identity = online_sessions.get(request.cookies.get(ONLINE_COOKIE, "")).get("identity") if online_sessions else None
        return github_allowed(identity, ONLINE)
    return request.cookies.get(COOKIE) == SESSION
event_receiver = EventReceiver(reader_validator=event_reader_valid)
app.include_router(event_receiver.router)


@app.middleware("http")
async def private_preview_guard(request: Request, call_next):
    if ONLINE:
        return await authorize_online(request, call_next, ONLINE)
    if CODESPACE:
        return await authorize_codespace(request, call_next, CODESPACE, COOKIE, SESSION)
    # Reject DNS rebinding, cross-site browser requests, and remote network clients.
    if request.url.hostname not in {"localhost", "127.0.0.1"}:
        return JSONResponse({"error": "This preview accepts loopback hosts only."}, status_code=403)
    if request.client and request.client.host not in {"127.0.0.1", "::1", "testclient"}:
        return JSONResponse({"error": "This preview is private to this computer."}, status_code=403)
    origin = request.headers.get("origin")
    if origin and origin != f"{request.url.scheme}://{request.url.netloc}":
        return JSONResponse({"error": "Cross-origin access is disabled."}, status_code=403)
    # A normal top-level link may open the local app. It does not grant the
    # referring website API access: frames/fetches remain denied, the session
    # cookie is HttpOnly/SameSite=Strict, and the UI cannot be framed.
    homepage_navigation = (
        request.url.path == "/" and request.method == "GET"
        and request.headers.get("sec-fetch-mode") == "navigate"
        and request.headers.get("sec-fetch-dest") == "document"
    )
    if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"} and not homepage_navigation:
        return JSONResponse({"error": "Open the private preview directly in the browser address bar."}, status_code=403)
    if request.url.path.startswith("/api/") and request.cookies.get(COOKIE) != SESSION:
        return JSONResponse({"error": "Open the private preview homepage first."}, status_code=401)
    response = await call_next(request)
    response.headers.update({
        "Cache-Control": "no-store, private", "Pragma": "no-cache", "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
        "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
    })
    return response


@app.get("/")
async def homepage():
    response = FileResponse(ROOT / "index.html", media_type="text/html")
    if not ONLINE:
        response.set_cookie(COOKIE, SESSION, httponly=True, samesite="lax" if CODESPACE else "strict", secure=bool(CODESPACE), max_age=3600)
    return response


@app.get("/runtime-config.js")
async def runtime():
    hosting = "production" if ONLINE else "codespaces" if CODESPACE else "local"
    return Response("window.EVENT_HUB_RUNTIME = Object.freeze({ mode: 'live', readOnly: true, hosting: '" + hosting + "' });", media_type="text/javascript")


@app.get("/api/connection")
async def connection(request: Request):
    try:
        config = read_config()
        metadata = {"companyId": config["company_id"], "apiBaseUrl": config["base_url"], "apiUser": config["user_id"],
                    "oauthApplication": "SuccessFactors Event Hub", "authentication": "OAuth2 SAML Bearer Assertion"}
    except IntegrationError:
        metadata = {"companyId": "Not configured", "apiBaseUrl": "Not configured", "apiUser": "Not configured"}
    return {**metadata, **state, "mode": "live", "readOnly": True, "tokenValid": bool(client and client.token and time.monotonic() < client.token_expiry),
            "eventSubscription": "Not configured", "mdfWriteback": "Disabled", "hosting": "GitHub-authenticated HTTPS workspace" if ONLINE else "Private GitHub Codespaces preview (owner-only port)" if CODESPACE else "Private loopback-only Python preview",
            "viewer": request.session.get("identity") if ONLINE else None, "eventReceiver": event_receiver.status()}


@app.get("/api/employees")
async def employees():
    if state["phase"] == "error":
        return JSONResponse({"error": state["error"], "phase": "error"}, status_code=502)
    if state["phase"] != "ready":
        return JSONResponse({"phase": state["phase"], "loaded": state["loaded"], "total": state["total"]}, status_code=202)
    return {"employees": snapshot, "count": len(snapshot), "total": state["total"], "complete": True,
            "companyId": (client.config or {}).get("company_id"), "lastSync": state["lastSync"], "readOnly": True}


@app.post("/api/sync")
async def sync():
    global task
    if task and not task.done():
        return JSONResponse({"phase": "loading"}, status_code=202)
    # A tenant can revoke a cached token before its advertised expiry. Manual sync
    # starts a new OAuth session rather than repeatedly retrying the rejected token.
    client.token = None
    client.token_expiry = 0
    state.update(phase="loading", loaded=0, total=None, error=None)
    task = asyncio.create_task(synchronize())
    return JSONResponse({"phase": "loading"}, status_code=202)


@app.get("/healthz")
async def health():
    return {"status": "ok"}


if ONLINE:
    online_sessions = install_online(app, ONLINE)


@app.get("/{asset}")
async def asset_file(asset: str):
    assets = {"style.css": "text/css", "script.js": "text/javascript", "live-ui.js": "text/javascript", "how-it-works.js": "text/javascript", "briefing.html": "text/html", "briefing.pdf": "application/pdf"}
    if asset not in assets:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return FileResponse(ROOT / asset, media_type=assets[asset])


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT" if ONLINE else "SF_PREVIEW_PORT", "8000"))
    print("SuccessFactors Event Hub · GitHub-authenticated online mode" if ONLINE else f"Private Codespaces preview → {CODESPACE.origin}" if CODESPACE else f"Private SuccessFactors Event Hub → http://localhost:{port}")
    print("Read-only OData · Profile snapshots/tokens stay in memory · Minimized notifications use the private inbox · No payload logging.")
    uvicorn.run(app, host="0.0.0.0" if ONLINE or CODESPACE else "127.0.0.1", port=port, access_log=False, log_level="warning", forwarded_allow_ips=os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1"))
