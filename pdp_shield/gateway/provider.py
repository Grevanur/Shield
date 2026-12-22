"""An immutable outbound boundary and an opt-in recording mock."""

from typing import Protocol


class Provider(Protocol):
    async def complete(self, payload: bytes) -> str: ...


class MockProvider:
    def __init__(self, *, record_payloads: bool = False) -> None:
        self._record_payloads = record_payloads
        self._payloads: list[bytes] = []
        self.invocations = 0

    @property
    def payloads(self) -> tuple[bytes, ...]:
        return tuple(self._payloads)

    async def complete(self, payload: bytes) -> str:
        self.invocations += 1
        if self._record_payloads:
            self._payloads.append(payload)
        return "Mock provider received the inspected request."
