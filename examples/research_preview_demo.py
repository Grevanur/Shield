"""Demonstrate five synthetic requests against the real ASGI app and mock."""

import json
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from pdp_shield import Detector
from pdp_shield.gateway.app import create_app
from pdp_shield.gateway.config import Settings
from pdp_shield.gateway.provider import MockProvider

FAULT = "Synthetic detector-failure check"


class DemonstrationDetector(Detector):
    def scan(self, text, **kwargs):
        if text == FAULT:
            raise RuntimeError("Synthetic fault")
        return super().scan(text, **kwargs)


def main():
    policy_directory = Path(__file__).resolve().parents[1] / "policies"
    cases = (
        ("Clean request", "Summarize these synthetic meeting notes.", 200, None),
        ("Email replaced", "Email: demo@example.invalid", 200, "[EMAIL_1]"),
        ("Card redacted", "Card: 4242 4242 4242 4242", 200, "[REDACTED]"),
        ("SSN blocked", "Synthetic training SSN: 234-56-7891", 403, None),
        ("Detector failure blocked", FAULT, 503, None),
    )
    provider = MockProvider(record_payloads=True)
    token = token_urlsafe(24)
    with TemporaryDirectory(prefix="pdp-demo-") as directory:
        settings = Settings(token=token, policy_directory=policy_directory,
                            audit_path=Path(directory) / "audit.sqlite3")
        app = create_app(settings, detector=DemonstrationDetector(), provider=provider)
        with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
            for label, content, expected_status, replacement in cases:
                before = provider.invocations
                reply = client.post("/v1/chat/completions", json={
                    "model": "pdp-shield-mock",
                    "messages": [{"role": "user", "content": content}],
                })
                calls = provider.invocations - before
                assert reply.status_code == expected_status
                assert calls == (1 if expected_status == 200 else 0)
                if calls:
                    outbound = json.loads(provider.payloads[-1])["messages"][0]["content"]
                    if replacement:
                        assert replacement in outbound and outbound != content
                    else:
                        assert outbound == content
                print(f"{label} | HTTP {reply.status_code} | mock invocations {calls}")


if __name__ == "__main__":
    main()
