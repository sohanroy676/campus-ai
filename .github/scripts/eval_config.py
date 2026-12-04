"""Read the run settings from .github/eval/current.json and print them as GitHub outputs.

Usage: eval_config.py <config.json>
Prints lines key=value for: scenarios, seeds, pattern, methods, replicas, expect, matrix.
Standard library only: it runs before the project is installed.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from eval_matrix import build

KEYS = {"scenarios", "seeds", "pattern", "methods", "replicas", "expect"}
SAFE = re.compile(r"^[A-Za-z0-9_./*{},=-]*$")


def load(path: Path) -> dict[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != KEYS:
        raise ValueError(f"{path} must be an object with exactly the keys {sorted(KEYS)}")
    values = {k: str(v) for k, v in data.items()}
    for key, value in values.items():
        if not SAFE.match(value):
            raise ValueError(f"{key} has characters that are not allowed: {value!r}")
    scenarios = values["scenarios"]
    if scenarios.startswith("/") or ".." in scenarios or not scenarios:
        raise ValueError("scenarios must be a directory inside the repository")
    if values["expect"] and not values["expect"].isdigit():
        raise ValueError("expect must be empty or a number")
    return values


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        values = load(Path(argv[1]))
        matrix = build(values["seeds"], values["pattern"], values["replicas"])
    except (OSError, ValueError) as error:
        print(f"eval_config: {error}", file=sys.stderr)
        return 2
    for key, value in values.items():
        print(f"{key}={value}")
    print("matrix=" + json.dumps(matrix, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
