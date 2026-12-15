# SuccessFactors Event Hub

A responsive SAP Horizon / Fiori-inspired application with two separate modes:

- **Public demo:** 50 fictional employees, 200 sample events, and simulated integration workflows.
- **Private live preview:** a loopback-only Python backend reads real SuccessFactors employee profiles through a dedicated OAuth2 SAML bearer client. Real data is never bundled into GitHub Pages.

## Explain the demo to your FLL

Open **How It Works** in the application sidebar, or open `briefing.html` directly. The briefing includes an executive overview, a three-minute demonstration script, an illustrative event flow, the as-built versus target architecture, and an honest delivery-status table. It clearly separates mock event/MDF behavior from the verified read-only employee connection.

`briefing.html` is self-contained and can be shared offline. It contains no personal employee records or credentials. Use **Print / Save PDF** for a meeting handout, **Download HTML** to share the file, or **Copy talk track** for speaker notes.

`briefing.pdf` is a static handout for an approved PDF viewer when corporate policy blocks HTML/JavaScript or external sites. It contains the same presentation-safe content and makes no network requests. Do not disable security controls to access either format.

Regenerate after changing presentation content or styling:

```sh
npm run build:briefing
npm run build:pdf -- --overwrite
```

`--overwrite` replaces the generated PDF handout. Keep any annotated or user-edited PDF copies separately before rebuilding.

## Open the application

Open `index.html` directly, or use the dependency-free Node.js preview server:

```sh
npm run dev
```

Visit **http://localhost:3000**. Use `PORT=8080 npm run dev` for another port.

## Private live SuccessFactors connection

### Real event receiver: prepared, awaiting the approved endpoint

See [`EVENT_RECEIVER.md`](EVENT_RECEIVER.md). The authenticated REST/JSON receiver, durable private inbox, and live notification view are implemented. They are disabled by default. The real tenant's **Job Transfer** event was confirmed, but no Event Hub subscription or genuine transfer delivery has been claimed yet.

The remaining input is the **company-approved HTTPS callback URL, its authentication method, and access to configure/deploy the receiver and inspect delivery logs**. The user will perform the approved test transfer only after receiver/publisher verification. Existing SF Benefits flows and employee records remain unchanged.

Notification metadata is stored only in the private, gitignored SQLite inbox with seven-day retention; employee-profile snapshots remain in memory. Unit fixtures never enter the live inbox. Transport authentication is shown separately from corroboration with the SF event monitor. Real employee/MDF writeback is still disabled.

If the local OAuth configuration is already complete:

```sh
npm run live
```

Open **http://localhost:8000** directly in the browser address bar. The server reads all API-visible active and inactive `User` profile records, paginates them, verifies the final count, and holds the snapshot only in memory. Use **Sync Employees** for a fresh read; each manual sync renews the OAuth token. Events and MDF writeback are intentionally not configured in live mode, and no employee write endpoint exists.

The public mock now includes **Open real SF data (Local)**. It opens this same private workspace in a separate window on the computer running the backend. Normal top-level homepage navigation is supported; cross-origin API reads, frames, and foreign writes remain denied. This is not remote cloud access and does not copy real employee data into GitHub Pages.

### First-time setup

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python backend/setup_oauth.py \
  --company YOUR_COMPANY_ID \
  --base-url https://YOUR_SAP_API_SERVER \
  --user YOUR_API_USER_ID
```

1. Use the tenant's **API server**, not its UI login hostname. Consult SAP's API-server mapping for your tenant/data center.
2. Register a dedicated OAuth client in SuccessFactors. Supply an application origin, bind the client to the intended API user, and upload the generated **public certificate only**. The certificate field expects the Base64 certificate body without PEM headers.
3. Add the registered client ID to the generated local `backend/.secrets/sf-config.json`. The private key stays in `backend/.secrets/private-key.pem`.
4. Run `npm run live` and open the local preview directly.

`.venv/`, `backend/.secrets/`, private keys, and local environment files are ignored. Never upload them to GitHub. No administrator password is stored. For production, use a dedicated read-only API user and replace this loopback preview with an authenticated HTTPS deployment and protected secret storage.

The private server rejects cross-origin data access, arbitrary file reads, and employee writes. **Do not expose it using a public tunnel.** GitHub Pages remains the fictional-data demo unless a separately secured backend and real user authentication are deployed.

## GitHub Pages

The app is a static site and can be published directly from the repository's **main** branch, **/ (root)** folder in **Settings → Pages**. No build step is needed. `.nojekyll` disables Jekyll processing.

## Secure online live deployment

The selected delivery is **GitHub Pages for the public mock and shareable briefing**, plus **the local Python server for real employee data**. No additional cloud host is required for this scope. Previous hosting attempts were stopped at billing or connectivity constraints; the real-data cloud workspace is not deployed.

See [`DEPLOYMENT.md`](DEPLOYMENT.md) for the Render Free Docker deployment. The online app requires GitHub OAuth, PKCE, and an explicit immutable account-ID allowlist. Only approved accounts can access live employee data. Credentials belong in protected Render environment settings, never GitHub source. `render.yaml` contains no secrets and `Dockerfile` excludes local signing keys.

An authenticated Python host would be needed if real-data access is later required online. The public GitHub Pages site remains a separate mock demo; it does not receive employee exports or SAP credentials. The Codespaces and Render files are retained as future deployment references, not claims of completed live hosting.

## Screens

| Screen | Features |
| --- | --- |
| Dashboard | Four calculated KPIs, time-series chart, event-type distribution, recent events, activity feed, and integration health |
| Event Monitoring | Search, status tabs, type/time filters, pagination, error details, workflow tracing, JSON payload export, and CSV export |
| Employee Extension | 50 employee profiles, custom MDF object fields, editable business fields, integration status, and event timeline |
| Integration Console | Illustrative OAuth destination, event subscription switches, API health checks, and BTP service status |
| Architecture | Six-stage integration illustration, user journey, and dashboard wireframes |
| Getting Started | Landing page, capability cards, and guided demo entry points |
| How It Works | FLL executive briefing, three-minute talk track, illustrative workflow, as-built/target architecture, print/PDF, and standalone HTML download |

The Fiori-inspired shell includes search, notifications, a user menu, and demo Administrator / Integration Operator / Viewer roles. Desktop, tablet, and mobile layouts are supported.

## Suggested customer demonstration

1. Select **Simulate Event** on the Dashboard.
2. Choose an employee action and employee, and enter a business context.
3. Select **Publish Demo Event**. The event appears immediately as Processing.
4. After approximately three seconds, the workflow completes and the KPIs update.
5. Open the employee’s extension: the assigned project and sync timestamp reflect the event.
6. Open a failed event in Event Monitoring and select **Retry Demo Event**.
7. Explore the architecture, user journey, and responsive wireframes.
8. Use the user menu to preview read-only Viewer permissions.

## Technical scope

**Implemented:** HTML, CSS, inline SVG charts/icons, JavaScript, an optional Node.js static demo server, and a private Python/FastAPI backend with signed SAML assertions, server-side OAuth tokens, paginated OData employee reads, and in-memory live profile snapshots. An authenticated REST/JSON receiver, private durable notification inbox, and SSE update notices are prepared but require the approved endpoint and real SF publisher configuration. Google Fonts are optional; local system-font fallbacks are included.

**Illustrated production architecture, not implemented:** SAPUI5 / Fiori Elements, SAP CAP on SAP BTP, Intelligent Services event subscriptions, SAP Event Mesh, BTP Destination service, MDF upserts, and XSUAA role collections. Live mode currently uses direct Python OAuth/OData reads without SAP BTP.

The **public demo** makes no SAP API calls and uses simulated responses. The **private live preview** contacts the configured SAP tenant and reads only the selected core profile fields; payroll, bank, national-ID, and medical fields are not requested. Keys are protected locally; tokens and full employee-profile snapshots are not logged or written to disk. Minimized authenticated event metadata is retained only in the private, gitignored inbox. Demo role restrictions are not production authorization.

## Browser tests

```sh
npm install
npx playwright install chromium
npm test
```

The smoke test covers event simulation and writeback, failed-event retry, filtering, pagination, subscriptions, role permissions, all six screens, and layouts at 1440 / 1024 / 768 / 390 px. Set `CHROME_PATH` to an existing Chrome executable to avoid installing a test browser. Optional `SCREENSHOT_DIR` saves desktop, tablet, and mobile dashboard captures.

To run Playwright in your installed **Microsoft Edge**, start the preview server, then run:

```sh
APP_URL=http://localhost:3000 BROWSER_CHANNEL=msedge npm test
```

Using the HTTP preview avoids browser-specific restrictions on local `file:` pages.

For credential-free Python unit tests and read-only live Edge tests:

```sh
.venv/bin/python -m unittest tests.test_backend -v
BROWSER_CHANNEL=msedge npm run test:live
```

Live tests refresh the employee snapshot, verify the count and UI, and check private-key access, cross-origin restrictions, and rejection of employee writes. They do not save employee payloads or screenshots. Run `test:live` only against the private Python preview, not the public mock demo.
