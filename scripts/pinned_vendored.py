#!/usr/bin/env python3
"""Print every vendored file whose bytes still equal its pin, one repository path per line.

Rejected: a ruff/pyright `extend-exclude` and a verify.d path skip for `.estate-auditor/` --
a path exclusion keeps waving a vendored file through after somebody edits it here, which
turns it into unreviewed crew code. This grades the copy by its bytes: a file is exempt only
while its sha256 equals the one `.estate-guards-pin.json` records for the pinned upstream
commit, and `tests/test_estate_guards_pin.py` refuses any drift. Edit one byte and the file is
graded like any other file on the branch.

Used by scripts/verify.d/12-mature-platform.sh and 15-code-standard.sh, so the two gates
cannot disagree about what counts as vendored. An unreadable or malformed pin exits 2 and
prints nothing, so the gates exempt nothing (fail closed).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

PIN = ".estate-guards-pin.json"


def pinned(root: Path, pin_name: str = PIN) -> list[str]:
    pin_path = root / pin_name
    if not pin_path.is_file():
        return []
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    out = []
    for rel, digest in sorted((pin.get("sha256") or {}).items()):
        path = root / rel
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            out.append(rel)
    return out


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    try:
        paths = pinned(root)
    except (OSError, ValueError, AttributeError) as exc:
        print(f"pinned_vendored: {PIN} unreadable ({exc}); exempting nothing", file=sys.stderr)
        return 2  # FM:crew.vendored-pin-unreadable
    for rel in paths:
        print(rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
