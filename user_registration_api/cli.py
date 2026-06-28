"""Command-line client for the User Registration API.

A thin convenience wrapper over the HTTP API, for manual testing and demos.

Examples:
    ura-cli user alice@example.com          # register (the password is fixed)
    ura-cli code alice@example.com 1234      # activate with the 4-digit code
    ura-cli resend alice@example.com         # email a fresh code (if it expired)

Environment:
    URA_CLI_BASE_URL   base URL of the API   (default http://localhost:8000)
    URA_CLI_PASSWORD   the fixed password    (default s3cret-pw)
"""

from __future__ import annotations

import argparse
import os
import sys

import httpx2

__all__ = ["main"]

_BASE_URL = os.environ.get("URA_CLI_BASE_URL", "http://localhost:8000")
_PASSWORD = os.environ.get("URA_CLI_PASSWORD", "s3cret-pw")  # demo client default; override at runtime


def _post(path: str, *, payload: dict[str, str] | None = None, auth: tuple[str, str] | None = None) -> int:
    response = httpx2.post(f"{_BASE_URL}{path}", json=payload, auth=auth)
    sys.stdout.write(f"{response.status_code}\n{response.text}\n")
    return 0 if response.is_success else 1


def _register(email: str) -> int:
    return _post("/api/v1/users", payload={"email": email, "password": _PASSWORD})


def _activate(email: str, code: str) -> int:
    return _post("/api/v1/users/activation", payload={"code": code}, auth=(email, _PASSWORD))


def _resend(email: str) -> int:
    return _post("/api/v1/users/activation-code", auth=(email, _PASSWORD))


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and dispatch to the matching API call."""
    parser = argparse.ArgumentParser(prog="ura-cli", description="Client for the User Registration API.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    user_parser = subparsers.add_parser("user", help="Register a user (the password is fixed).")
    user_parser.add_argument("email")

    code_parser = subparsers.add_parser("code", help="Activate an account with a 4-digit code.")
    code_parser.add_argument("email")
    code_parser.add_argument("code")

    resend_parser = subparsers.add_parser("resend", help="Email a fresh activation code (if it expired).")
    resend_parser.add_argument("email")

    args = parser.parse_args(argv)
    if args.command == "user":
        return _register(args.email)
    if args.command == "resend":
        return _resend(args.email)
    return _activate(args.email, args.code)


if __name__ == "__main__":
    sys.exit(main())
