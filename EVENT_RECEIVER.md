# Real Job Transfer delivery — prepared, not connected yet

The tenant's **Job Transfer** event was confirmed in Intelligent Services Center. Its existing Benefits flow was inspected and left unchanged. The app now contains authenticated REST/JSON intake and a private, durable notification inbox. **No real event has been claimed or manufactured.** The approved HTTPS callback URL and its deployment/authentication access are still missing.

## Supported, documented delivery path

SAP's sample documents **Integration Center → Intelligent Services trigger → REST destination → JSON format**, then adding that integration as a custom **Integration** activity to the ISC event flow. This avoids guessing the SOAP contract of the separate Event Connector mechanism.

Reference: https://github.com/SAP-archive/btp-sf-extension-adv-event-mesh/blob/main/documentation/setup-events-successfactors/README.md

For this project, use the confirmed **Job Transfer** event, not a fabricated browser action or an OData polling delta. Confirm the available `EmpJob` associations and event-context fields in this tenant before saving the integration.

## Minimal JSON contract

| Field | Mapping |
| --- | --- |
| `eventType` | Constant `Job Transfer` |
| `employeeId` | `EmpJob.userId` (or use `userId`) |
| `companyId` | Configured SF company ID |
| `effectiveDate` | `EmpJob.startDate`, when available |
| `sourceChangedAt` | `EmpJob.lastModifiedDateTime`, when available |
| `departmentCode`, `locationCode` | Optional job-information codes |
| `sourceEventId` | Actual SF event-context ID only if available—never invent one |

The receiver discards additional fields instead of retaining payroll, bank, medical, or full-profile data. It generates a separate **Event Hub delivery ID**, never labels that ID as an SF event ID, and marks business origin **not yet corroborated** until an operator checks SF Event Monitoring.

## Operator configuration

Do this only after the receiving endpoint is approved:

```sh
.venv/bin/python -m backend.configure_event_receiver \
  --callback-url https://YOUR_APPROVED_SERVICE/webhooks/successfactors \
  --company-id YOUR_COMPANY_ID
```

The dedicated Basic username/password are stored in ignored `backend/.secrets/event-receiver.json` (0600), not printed or committed. The receiver is disabled by default. On the receiving host, configure `SF_EVENT_RECEIVER_ENABLED=true`, `SF_EVENT_CALLBACK_URL`, `SF_EVENT_COMPANY_ID`, `SF_EVENT_USERNAME`, and `SF_EVENT_PASSWORD` in protected service settings. **Do not reuse the SF administrator password.**

The approved service must expose `POST /webhooks/successfactors` over authenticated HTTPS. GitHub Pages cannot receive POST delivery, and SuccessFactors cannot reach this computer's localhost. A private Codespaces port protected by GitHub user sign-in also cannot receive SF server delivery. The configured URL does not automatically make the service reachable or create an SF subscription.

The notification view reads the inbox of its own Python backend. Deploying the full authenticated app on the approved host provides a same-origin reader/view. If the approved gateway only receives messages elsewhere, an authenticated reader/relay connection to that gateway must also be configured; a callback URL alone does not connect the local UI to a remote inbox. Event monitoring is independent of employee-profile synchronization, so receiver-only operation can still show notifications while profile access is unavailable.

The receiver router denies readers by default. Embed it only in an authenticated application and provide the private-session/approved-user reader validator. Producer Basic credentials authorize delivery only; they do not authorize reading the inbox or SSE stream.

If TLS terminates at a reverse proxy, configure `FORWARDED_ALLOW_IPS` with the actual trusted proxy addresses so the application sees the verified HTTPS scheme. Do not trust arbitrary forwarded headers. Cleartext delivery on a non-loopback host is rejected.

## Durability, privacy, and idempotency

- Basic authentication is checked before reading the body. Browser-originated publication is rejected.
- Only bounded JSON is supported; XML/SOAP is rejected with a clear adapter message.
- HTTP 200 is returned only after a private SQLite transaction commits the minimized notification.
- The database defaults to ignored `backend/.secrets/event-inbox.sqlite3`, in a 0700 directory with a 0600 file. Unfamiliar or insecure databases are refused rather than overwritten.
- Default retention is seven days with a 10,000-record bound. If storage fails or capacity is exceeded, delivery is not acknowledged.
- Idempotency uses a supplied `Idempotency-Key` or genuine `sourceEventId`. Identical payloads without a source identity are **not** silently deduplicated; they could be distinct real events.
- Profile snapshots still stay in memory. Event metadata is intentionally retained in the private durable inbox; it must never be exported into public source or logs.
- UI readers retain normal private-session or approved-user authentication. SSE sends only update notices; the UI retrieves authorized records separately.

## Controlled acceptance test

1. Deploy and authenticate the approved receiver; verify the API contract with the integration owner.
2. Configure a **separate** Job Transfer integration/flow so the existing Benefits subscriber is preserved.
3. Set the activity timing to **When event is published** and confirm the actual publisher/effective-date behavior.
4. Only after the receiver and subscription are ready, the user performs an approved transfer for a designated **test employee** in SF.
5. Verify the real published event in SF Event Monitoring, its authenticated HTTP delivery, the durable inbox record, and the private Event Hub view.
6. Corroborate employee ID, event type, and timestamps. Do not count transport tests as real employee events.

`messageKind: connectivity-test` is explicitly labeled and excluded from the business-notification view. All unit fixtures use isolated temporary databases, never the application's live inbox. There is no receiver simulator in the live UI and no employee/MDF writeback endpoint.
