"""List proposed publication files and report credential-shaped locations without values."""

import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
SIGNALS = {
    "private_key": rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----",
    "github_credential": rb"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{30,})\b",
    "cloud_credential": rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "payment_credential": rb"\bsk_(?:test|live)_[A-Za-z0-9_]{16,}\b",
    "openai_credential": rb"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{24,}\b",
    "jwt_like": rb"\beyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b",
    "macos_home": rb"/Users/[a-zA-Z0-9_.-]+/",
    "embedded_url_credentials": rb"https?://[^\s/:@]+:[^\s/@]+@",
}


def git_files(*, staged=False):
    flags = ["--cached"] if staged else ["--cached", "--others", "--exclude-standard"]
    raw = subprocess.check_output(
        ["git", "ls-files", *flags, "-z"], cwd=ROOT,
    )
    return sorted({Path(name.decode()) for name in raw.split(b"\0") if name})


def archive_members(path, contents):
    if path.name.endswith(".tar.gz"):
        with tarfile.open(fileobj=io.BytesIO(contents)) as archive:
            for member in archive:
                validate_member(member.name)
                if not (member.isdir() or member.isfile()):
                    raise ValueError(f"Unsupported archive member type in {path.name}")
                if member.isfile():
                    stream = archive.extractfile(member)
                    if stream is not None:
                        with stream:
                            yield member.name, stream.read()
    elif path.suffix in {".whl", ".zip"}:
        with zipfile.ZipFile(io.BytesIO(contents)) as archive:
            for member in archive.infolist():
                validate_member(member.filename)
                if (member.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError(f"Unexpected archive symlink in {path.name}")
                if not member.is_dir():
                    yield member.filename, archive.read(member)


def validate_member(name):
    member = PurePosixPath(name)
    if member.is_absolute() or ".." in member.parts or "\\" in name:
        raise ValueError("Unsafe publication archive member path")


def scan(path, contents, hits, counts):
    counts["files_and_members"] += 1
    if contents.startswith(b"SQLite format 3\0"):
        hits.setdefault("sqlite_database", []).append(path)
    elif contents.startswith((b"7\x7f\x06\x82", b"7\x7f\x06\x83",
                              b"\xd9\xd5\x05\xf9\x20\xa1\x63\xd7")):
        hits.setdefault("sqlite_sidecar", []).append(path)
    try:
        contents.decode("utf-8")
    except UnicodeDecodeError:
        return
    counts["text_files_and_members"] += 1
    for name, pattern in SIGNALS.items():
        locations = [str(n) for n, line in enumerate(contents.splitlines(), 1)
                     if re.search(pattern, line)]
        if locations:
            hits.setdefault(name, []).append({"path": path, "lines": len(locations)})


def candidate_blob(path, *, staged=False):
    if staged:
        return subprocess.check_output(["git", "cat-file", "blob", f":{path}"], cwd=ROOT)
    return (ROOT / path).read_bytes()


def review_gate(hits, blobs, exceptions):
    unexpected = {}
    for name, entries in hits.items():
        pending = []
        for entry in entries:
            path = entry if isinstance(entry, str) else entry["path"]
            payload = blobs.get(path)
            allowed = (
                name in {"github_credential", "payment_credential"} and payload is not None
                and hashlib.sha256(payload).hexdigest() == exceptions.get(path)
            )
            if not allowed:
                pending.append(entry)
        if pending:
            unexpected[name] = pending
    return unexpected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extra-archive", action="append", default=[], type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--staged", action="store_true", help="Read Git index blobs")
    parser.add_argument("--verify-manifest", action="store_true")
    parser.add_argument("--gate", action="store_true", help="Reject unexpected scan signals")
    args = parser.parse_args()
    files = git_files(staged=args.staged)
    if args.staged and args.manifest:
        parser.error("The staged manifest must be supplied in the index")
    manifest = "\n".join(f.as_posix() for f in files) + "\n"
    if args.manifest:
        args.manifest.write_text(manifest, encoding="utf-8")
    if args.verify_manifest:
        recorded = candidate_blob(Path("PUBLICATION_MANIFEST.txt"), staged=args.staged)
        if recorded.decode("utf-8") != manifest:
            parser.error("The exact candidate does not match PUBLICATION_MANIFEST.txt")
    counts, hits = Counter(), {}
    blobs = {}
    stage_modes = {}
    if args.staged:
        index = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=ROOT)
        stage_modes = {row.split(b"\t", 1)[1].decode(): row.split()[0]
                       for row in index.split(b"\0") if row}
    for relative in files:
        if (stage_modes.get(relative.as_posix()) == b"120000" if args.staged
                else (ROOT / relative).is_symlink()):
            hits.setdefault("symlink", []).append(relative.as_posix())
            continue
        content = candidate_blob(relative, staged=args.staged)
        blobs[relative.as_posix()] = content
        scan(relative.as_posix(), content, hits, counts)
    archives = [(Path(path), content) for path, content in blobs.items()
                if path.endswith((".tar.gz", ".zip", ".whl"))]
    archives.extend((p, p.read_bytes()) for p in args.extra_archive)
    for archive, content in archives:
        for name, data in archive_members(archive, content):
            counts["archive_members"] += 1
            scan(f"{archive.name}:{name}", data, hits, counts)
    exceptions = json.loads(candidate_blob(
        Path("tools/publication-fixtures.json"), staged=args.staged,
    ))
    unexpected = review_gate(hits, blobs, exceptions)
    print(json.dumps({
        "candidate_files": len(files), "counts": dict(counts),
        "signals": hits, "unexpected_signals": unexpected,
    }, indent=2, sort_keys=True))
    return 1 if args.gate and unexpected else 0


if __name__ == "__main__":
    raise SystemExit(main())
