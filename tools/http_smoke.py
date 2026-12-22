"""Exercise the installed gateway or checkout dashboard on a connected HTTP socket."""

import argparse
import asyncio
import json
import socket
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from uvicorn.config import Config
from uvicorn.protocols.http.h11_impl import H11Protocol
from uvicorn.server import ServerState

from pdp_shield.gateway.app import create_app
from pdp_shield.gateway.config import Settings
from pdp_shield.gateway.provider import MockProvider

TOKEN = "local-http-smoke-fixture"


async def request(config, state, lifespan, path, *, payload=None, auth=True):
    loop = asyncio.get_running_loop()
    client, server = socket.socketpair()
    client.setblocking(False)
    transport, _ = await loop.create_connection(
        lambda: H11Protocol(config, state, lifespan.state), sock=server,
    )
    try:
        body = json.dumps(payload).encode() if payload is not None else b""
        verb = "POST" if payload is not None else "GET"
        headers = [f"{verb} {path} HTTP/1.1", "Host: localhost", "Connection: close"]
        if auth:
            headers.append(f"Authorization: Bearer {TOKEN}")
        if payload is not None:
            headers.extend(["Content-Type: application/json", f"Content-Length: {len(body)}"])
        await loop.sock_sendall(client, ("\r\n".join(headers) + "\r\n\r\n").encode() + body)
        chunks = []
        while chunk := await asyncio.wait_for(loop.sock_recv(client, 65536), timeout=3):
            chunks.append(chunk)
        head, response = b"".join(chunks).split(b"\r\n\r\n", 1)
        return int(head.split()[1]), response
    finally:
        client.close()
        transport.close()


async def check(factory, settings, dashboard):
    provider = MockProvider(record_payloads=True)
    config = Config(factory(settings, provider=provider), access_log=False, proxy_headers=False)
    config.load()
    state = ServerState()
    lifespan = config.lifespan_class(config)
    await lifespan.startup()
    assert not lifespan.should_exit

    async def send(path, **kwargs):
        return await request(config, state, lifespan, path, **kwargs)

    try:
        assert (await send("/ready"))[0] == 200
        assert (await send("/docs"))[0] == 404
        assert (await send("/redoc"))[0] == 404
        assert json.loads((await send("/openapi.json"))[1])["info"]["version"] == "1.1.0rc4"
        if dashboard:
            assert (await send("/dashboard", auth=False))[0] == 200
            for asset in ("app.js", "offsets.mjs", "style.css", "shield.png"):
                assert (await send(f"/dashboard/assets/{asset}", auth=False))[0] == 200
            assert (await send("/v1/dashboard/evaluation", auth=False))[0] == 401
            assert len(json.loads((await send("/v1/dashboard/evaluation"))[1])["shared_v4"]) == 2

        text = "Email: mock-smoke@example.invalid"
        status, body = await send("/v1/sanitize", payload={"text": text})
        assert status == 200 and json.loads(body)["text"] == "Email: [EMAIL_1]"
        chat = "/v1/chat/completions"

        def message(value):
            return {
                "model": "pdp-shield-mock", "messages": [{"role": "user", "content": value}],
            }

        assert (await send(chat, payload=message(text)))[0] == 200
        assert provider.invocations == 1 and b"[EMAIL_1]" in provider.payloads[0]
        assert (await send(chat, payload=message("SSN: 234-56-7891")))[0] == 403
        assert provider.invocations == 1
        if dashboard:
            status, body = await send("/v1/dashboard/audit")
            assert status == 200 and b"mock-smoke@example.invalid" not in body
            assert b"234-56-7891" not in body
    finally:
        await lifespan.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dashboard", action="store_true")
    args = parser.parse_args()
    if args.dashboard:
        from pdp_shield.dashboard.app import create_dashboard_app

        factory = create_dashboard_app
        policies = Path("policies")
    else:
        from importlib.util import find_spec

        assert find_spec("pdp_shield.dashboard") is None
        factory = create_app
        policies = Path(sys.prefix) / "share/pdp-shield/policies"
    with TemporaryDirectory() as directory:
        config = Settings(
            token=TOKEN, audit_path=Path(directory) / "audit.sqlite", policy_directory=policies,
        )
        asyncio.run(check(factory, config, args.dashboard))
    print("HTTP/1.1 connected-socket smoke passed")


if __name__ == "__main__":
    main()
