"""Check archive and member hashes before using an archived engine."""

import hashlib
import json
import tarfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def frozen_source(version: str) -> Iterator[Path]:
    manifest = json.loads((ROOT / f"benchmarks/snapshots/{version}.json").read_text())
    archive_path = ROOT / manifest["snapshot"]
    if hashlib.sha256(archive_path.read_bytes()).hexdigest() != manifest["snapshot_sha256"]:
        raise ValueError(f"Snapshot digest mismatch: {version}")
    with TemporaryDirectory(prefix=f"pdp-frozen-{version}-") as source:
        with tarfile.open(archive_path) as archive:
            archive.extractall(source, filter="data")
        root = Path(source)
        for name, digest in manifest.get("files", {}).items():
            if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Snapshot member digest mismatch: {name}")
        for name, digest in manifest.get("archived_files", {}).items():
            if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Published evidence digest mismatch: {name}")
        yield root
