# SuccessFactors Event Hub

A responsive, high-fidelity SAP Horizon / Fiori-inspired **interactive demonstration**, with 50 fictional employees and 200 deterministic sample events.

## Open the application

Open `index.html` directly, or use the dependency-free Node.js preview server:

```sh
npm run dev
```

Visit **http://localhost:3000**. Use `PORT=8080 npm run dev` for another port.

## GitHub Pages

The app is a static site and can be published directly from the repository's **main** branch, **/ (root)** folder in **Settings → Pages**. No build step is needed. `.nojekyll` disables Jekyll processing.

## Screens

| Screen | Features |
| --- | --- |
| Dashboard | Four calculated KPIs, time-series chart, event-type distribution, recent events, activity feed, and integration health |
| Event Monitoring | Search, status tabs, type/time filters, pagination, error details, workflow tracing, JSON payload export, and CSV export |
| Employee Extension | 50 employee profiles, custom MDF object fields, editable business fields, integration status, and event timeline |
| Integration Console | Illustrative OAuth destination, event subscription switches, API health checks, and BTP service status |
| Architecture | Six-stage integration illustration, user journey, and dashboard wireframes |
| Getting Started | Landing page, capability cards, and guided demo entry points |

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

**Implemented:** HTML, CSS, inline SVG charts/icons, JavaScript, in-memory demo data, and an optional Node.js static preview server. Changes persist only until the page reloads. Google Fonts are optional; local system-font fallbacks are included.

**Illustrated production architecture, not implemented:** SAPUI5 / Fiori Elements with SAP Horizon, Node.js / SAP CAP on SAP BTP, Intelligent Services event subscriptions, SAP Event Mesh, Destination service, OAuth2 SAML bearer authentication, SuccessFactors OData v2, MDF upserts, and XSUAA role collections.

No SAP systems are contacted, no real credentials are stored, and all API responses are simulated. Demo role restrictions are client-side UI behavior, not a security boundary. A production deployment must enforce authorization server-side, validate payloads, manage secrets securely, implement retry/idempotency policies, and verify event availability in the target SuccessFactors tenant.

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
