"""Isolated sequential timing of detection, library enforcement, and the ASGI gateway."""

import math
from collections.abc import Callable
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from pdp_shield import Detector
from pdp_shield.gateway.provider import MockProvider
from pdp_shield.policy import Destination, load_policy
from pdp_shield.sanitization import enforce

from .enforcement import client_for

LENGTHS = (100, 500, 1000, 5000, 10000)


def time_calls(operation: Callable, *, warmup: int, repetitions: int, batches: int):
    if warmup < 0 or repetitions < 1 or batches < 1:
        raise ValueError("Invalid timing configuration")
    for _ in range(warmup):
        operation()
    samples = []
    for _ in range(batches):
        for _ in range(repetitions):
            start = perf_counter_ns()
            operation()
            samples.append((perf_counter_ns() - start) / 1_000_000)
    samples.sort()
    average = mean(samples)
    return {
        "warmup": warmup, "observations": len(samples), "batches": batches,
        "mean_ms": average, "p50_ms": samples[math.ceil(0.50 * len(samples)) - 1],
        "p95_ms": samples[math.ceil(0.95 * len(samples)) - 1],
        "p99_ms": samples[math.ceil(0.99 * len(samples)) - 1],
        "requests_per_second": 1000 / average,
    }


def _prompt(length):
    fixed = "Test email: demo@example.invalid. "
    if length < len(fixed):
        raise ValueError("Requested timing input is too short")
    padding = ("Synthesize the synthetic support notes. " * length)[:length - len(fixed)]
    return fixed + padding


def run_performance(lengths=LENGTHS, *, warmup=12, repetitions=30, batches=3):
    detector = Detector()
    root = Path(__file__).resolve().parents[2]
    policy = load_policy(root / "policies/us-financial-services.yaml")
    rows = []
    with TemporaryDirectory(prefix="privacybench-timing-") as directory:
        with client_for(Path(directory) / "audit.sqlite", detector, MockProvider()) as client:
            for length in lengths:
                prompt = _prompt(length)
                content = [prompt[i:i + 8000] for i in range(0, length, 8000)]
                body = {"model": "pdp-shield-mock", "messages": [
                    {"role": "user", "content": text} for text in content
                ]}

                def detector_only():
                    return detector.analyze(prompt)

                def sanitize():
                    return enforce(
                        prompt, detector=detector, policy=policy,
                        destination=Destination.EXTERNAL_LLM,
                    )

                def gateway():
                    reply = client.post("/v1/chat/completions", json=body)
                    reply.raise_for_status()

                assert detector_only()
                assert sanitize().action == "replace"
                gateway()
                for stage, operation in (
                    ("detector", detector_only), ("sanitization", sanitize),
                    ("gateway_asgi", gateway),
                ):
                    rows.append({"characters": length, "stage": stage, "messages": len(content)
                                 if stage == "gateway_asgi" else 1,
                                 **time_calls(operation, warmup=warmup, repetitions=repetitions,
                                              batches=batches)})
    return rows
