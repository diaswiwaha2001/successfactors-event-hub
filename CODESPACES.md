# Private GitHub Codespaces preview

This is a temporary, owner-only preview, not production hosting. Use only available included compute/storage allowance. Stop if GitHub requests billing, and stop the Codespace when finished.

1. Create a **2-core** Codespace from `main` using the provided devcontainer.
2. Open **Ports**, forward **8000**, and confirm **Visibility: Private (only you)**. Never select Public or Organization visibility.
3. Upload the separately prepared private `sf-config.json` into `backend/.secrets/` using the VS Code web file explorer. The file contains the OAuth configuration and signing key. **Never upload it to the repository or commit it.** This folder is gitignored and Docker-excluded.
4. In the private terminal, run:

```sh
chmod 700 backend/.secrets
chmod 600 backend/.secrets/sf-config.json
EVENT_HUB_PRIVATE_PORT=confirmed .venv/bin/python -m backend.app
```

5. Open the forwarded 8000 address. GitHub's private-port proxy authenticates the Codespace owner. The app additionally restricts hosts, rejects cross-origin data reads, uses secure HTTP-only session cookies, and provides no employee write endpoints.

Startup requires the managed Codespaces environment and explicit confirmation of private forwarding. This flag is an operator attestation, **not** an independent authentication service: security relies on the verified GitHub PRIVATE forwarding proxy. Changing the port to Public would remove that protection. Do not expose this mode through any other public host or tunnel; use the separately authenticated production mode for real deployments.

Employee records and OAuth tokens stay in memory. No employee data is written into source files or logs. Close the preview and stop the Codespace before its free allowance is exhausted. A stopped Codespace must be restarted by its owner before the preview can be used again.
