# Secure Render deployment

**Render is blocked by mandatory card verification.** The approved alternative is a private GitHub Codespaces preview; see [`CODESPACES.md`](CODESPACES.md). No card was added and no paid Render service was activated.

The live app and API share one HTTPS origin. GitHub Pages stays mock-only. Online mode requires GitHub OAuth and an explicit account-ID allowlist; missing security configuration prevents startup.

## Render

1. Verify the Render account and connect only `successfactors-event-hub`.
2. Create a Docker web service on the **Free** plan. Never choose a paid plan without approval.
3. Note its HTTPS origin, such as `https://your-service.onrender.com`.
4. Register a dedicated GitHub OAuth application. Set its homepage to that origin and its callback to `https://your-service.onrender.com/auth/github/callback`. Disable callback wildcard matching; device flow is unnecessary. Request only the `read:user` scope, never repository scopes.
5. Configure these variables in Render's protected environment settings:

| Variable | Value |
| --- | --- |
| `EVENT_HUB_MODE` | `production` |
| `APP_PUBLIC_URL` | Exact HTTPS origin, without a path or trailing slash |
| `APP_ALLOWED_GITHUB_IDS` | Explicit, comma-separated immutable GitHub account IDs. The approved owner's ID is `299462119`. |
| `GITHUB_OAUTH_CLIENT_ID` | New GitHub OAuth application's client ID |
| `GITHUB_OAUTH_CLIENT_SECRET` | Its client secret, stored only in Render |
| `SF_COMPANY_ID` | From the local SuccessFactors configuration |
| `SF_API_BASE_URL` | Verified SAP API origin, not the UI login host |
| `SF_USER_ID` | Bound SAP API user ID |
| `SF_CLIENT_ID` | Existing dedicated SuccessFactors OAuth client ID |
| `SF_PRIVATE_KEY_PEM` | Local signing private key, as a protected multiline value |
| `SF_CERTIFICATE_PEM` | Its matching public certificate |

The SAP configuration and key are in the ignored local `backend/.secrets/` directory. **Never commit or upload that directory, employee exports, or tokens to GitHub.** Transfer the key only into the approved Render service's protected secret settings.

`render.yaml` contains no credentials. `Dockerfile` copies an explicit source-file allowlist; `.dockerignore` excludes secrets, virtual environments, and private keys. Run one application process; sessions and employee snapshots are in memory. A restart or free-tier sleep requires a new sign-in and employee sync.

## Security behavior

- Verified GitHub identity is checked against immutable account IDs on every protected request.
- OAuth uses server-side state and PKCE. Browser cookies contain only random session IDs—not GitHub/SAP access tokens or employee data.
- Session cookies are Secure, HttpOnly, SameSite=Lax, and expire after 30 minutes. Successful sign-in rotates the session ID.
- Anonymous API calls and non-allowlisted accounts are denied. Cross-origin access and cross-origin writes are denied.
- Employee APIs are read-only. Only the sync operation can be requested; it performs upstream GET reads.
- All private responses use `Cache-Control: no-store`. Access logging is disabled to avoid logging OAuth codes or employee URLs.
- HTTPS is supplied by Render. `/healthz` returns only a generic health result, not employee counts or secrets.

## Verification

Run `npm test` for the public mock and `.venv/bin/python -m unittest tests.test_backend tests.test_online_auth -v` for credential-free backend/security tests. Live tests target the private local preview. Verify the hosted sign-in interactively, then check that anonymous API requests return 401 and only the approved account can load profiles.

This is a customer demo, not a production HR platform. Before broader rollout, use a dedicated read-only SAP technical user, managed sessions, audit controls, approved data retention, and organizational security review.
