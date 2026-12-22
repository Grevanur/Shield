"""Reserve scratch destinations without writing into research evidence."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
FROZEN = ("datasets", "results", "snapshots")


def checked_output(path: Path) -> Path:
    destination = path.resolve()
    for folder in FROZEN:
        protected = ROOT / folder
        # Apply both the checkout names and their resolved targets.
        if any(
            candidate.is_relative_to(root)
            for candidate in (path.absolute(), destination)
            for root in (protected, protected.resolve())
        ):
            raise ValueError("Benchmark output must be outside frozen evidence directories")
    if path.is_symlink() or destination.exists():
        raise FileExistsError(f"Benchmark output already exists: {path}")
    return destination


def new_run_dir(path: Path) -> Path:
    destination = checked_output(path)
    destination.mkdir(parents=True, exist_ok=False)
    return destination
