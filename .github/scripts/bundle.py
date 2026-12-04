"""Print a results directory into the job log as base64 tar.gz blocks, and read them back.

Artifacts are the main copy; the log copy lets results be read through the job-logs API alone.
  bundle.py print <dir> <label>      write BUNDLE-BEGIN/B64/BUNDLE-END lines to stdout
  bundle.py read <log> <out-dir>     extract each bundle in a job log into <out-dir>/<label>
Standard library only.
"""

import base64
import hashlib
import io
import re
import sys
import tarfile
from pathlib import Path

CHUNK = 4000
LABEL = re.compile(r"^[A-Za-z0-9._-]+$")


def print_bundle(directory: Path, label: str) -> int:
    if not LABEL.match(label):
        print(f"bundle: bad label {label!r}", file=sys.stderr)
        return 2
    if not directory.is_dir():
        print(f"bundle: {directory} does not exist; nothing to print", file=sys.stderr)
        return 0
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        tar.add(directory, arcname=label)
    data = buffer.getvalue()
    text = base64.b64encode(data).decode("ascii")
    print(f"BUNDLE-BEGIN {label} {len(text)} sha256={hashlib.sha256(data).hexdigest()}")
    for i in range(0, len(text), CHUNK):
        print("B64 " + text[i : i + CHUNK])
    print(f"BUNDLE-END {label}", flush=True)
    return 0


def read_bundles(log: Path, out: Path) -> int:
    """Extract bundles; job logs prefix each line with a timestamp, which is skipped."""
    label, digest, parts, found = "", "", [], 0
    for raw in log.read_text(encoding="utf-8", errors="replace").splitlines():
        line = re.sub(r"^\S*Z ", "", raw)  # "2026-12-04T13:00:00.0000000Z " prefix
        if line.startswith("BUNDLE-BEGIN "):
            fields = line.split()
            label, digest, parts = fields[1], fields[3].removeprefix("sha256="), []
        elif line.startswith("B64 ") and label:
            parts.append(line[4:].strip())
        elif line.startswith("BUNDLE-END ") and label:
            data = base64.b64decode("".join(parts))
            if hashlib.sha256(data).hexdigest() != digest:
                print(f"bundle: {label} is damaged (checksum differs)", file=sys.stderr)
                return 1
            if not LABEL.match(label):
                print(f"bundle: bad label {label!r}", file=sys.stderr)
                return 1
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
                tar.extractall(out, filter="data")
            print(f"{label}: {len(data)} bytes -> {out / label}")
            found += 1
            label = ""
    if not found:
        print(f"bundle: no bundle in {log}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 4 and argv[1] == "print":
        return print_bundle(Path(argv[2]), argv[3])
    if len(argv) == 4 and argv[1] == "read":
        return read_bundles(Path(argv[2]), Path(argv[3]))
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
