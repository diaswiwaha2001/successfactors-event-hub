"""Operator setup only. Requires an approved callback; never prints receiver passwords."""
import argparse
import json
import os
import secrets
from pathlib import Path

from backend.event_receiver import callback_problem

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--callback-url", required=True)
    parser.add_argument("--company-id", required=True)
    args = parser.parse_args()
    problem = callback_problem(args.callback_url)
    if problem: raise SystemExit(problem)
    folder = Path(__file__).parent / ".secrets"
    folder.mkdir(mode=0o700, exist_ok=True)
    target = folder / "event-receiver.json"
    if target.exists(): raise SystemExit("Existing event receiver configuration will not be overwritten.")
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        json.dump({"enabled": True, "callback_url": args.callback_url, "company_id": args.company_id,
                   "username": "sf-event-publisher", "password": secrets.token_urlsafe(32)}, stream, indent=2)
    print("Protected receiver configuration generated (0600). No password printed.")
    print("Deploy this configuration only on the approved receiving service. It does not create an SF subscription or make localhost reachable.")
