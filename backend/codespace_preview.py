"""Only for a verified PRIVATE GitHub Codespaces forwarded port, never public hosting."""
import os
import re
from dataclasses import dataclass

from fastapi.responses import JSONResponse


@dataclass(frozen=True)
class CodespaceSettings:
    origin: str

    @classmethod
    def from_env(cls):
        if os.environ.get("CODESPACES") != "true" or os.environ.get("EVENT_HUB_PRIVATE_PORT") != "confirmed":
            raise RuntimeError("Codespaces preview requires a real Codespace and explicit confirmation that port 8000 is PRIVATE.")
        name = os.environ.get("CODESPACE_NAME", "")
        domain = os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
        if not re.fullmatch(r"[a-z0-9-]{1,100}", name) or domain not in {"app.github.dev", "preview.app.github.dev"}:
            raise RuntimeError("Unexpected Codespaces forwarding configuration.")
        return cls(f"https://{name}-8000.{domain}")


async def authorize_codespace(request, call_next, settings, cookie, session):
    # GitHub's PRIVATE forwarding proxy is the authentication boundary: owner only.
    # The confirmation flag must be set only after checking the port visibility in the IDE.
    expected = settings.origin.split("//", 1)[1]
    if request.headers.get("host", "").lower() not in {expected, "localhost:8000", "127.0.0.1:8000"}:
        return JSONResponse({"error": "Unrecognized private Codespaces host."}, status_code=403)
    origin = request.headers.get("origin")
    if origin and origin != settings.origin:
        return JSONResponse({"error": "Cross-origin access is disabled."}, status_code=403)
    navigation = request.url.path == "/" and request.method == "GET" and request.headers.get("sec-fetch-mode") == "navigate"
    if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"} and not navigation:
        return JSONResponse({"error": "Cross-site data access is disabled."}, status_code=403)
    if request.url.path.startswith("/api/") and request.cookies.get(cookie) != session:
        return JSONResponse({"error": "Open the private preview homepage first."}, status_code=401)
    response = await call_next(request)
    response.headers.update({"Cache-Control": "no-store, private", "Pragma": "no-cache", "Referrer-Policy": "no-referrer",
                             "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                             "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"})
    return response
