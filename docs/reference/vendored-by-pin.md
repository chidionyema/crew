# A vendored file is graded by its pin, not by its path

Owner: qa-agent
Date: 2026-11-30
Ticket: chidionyema/crew#1026

## What it says

Crew vendors three files from the private estate-guards repository into `.estate-auditor/`,
byte for byte at one pinned commit. It does this because crew's public CI cannot check that
repository out. `.estate-guards-pin.json` records the sha256 of each copy, and
`tests/test_estate_guards_pin.py` fails if any copy drifts from its pin.

`scripts/verify.d/12-mature-platform.sh` and `scripts/verify.d/15-code-standard.sh` do not grade
a vendored copy as code crew wrote **while its bytes equal the pin**. Both gates ask one helper,
`scripts/pinned_vendored.py`, which prints every pinned path whose sha256 still matches. Each gate
prints a line for every file it skips:

    vendored, byte-identical to its pin, not graded here: .estate-auditor/vendor-lock-guard.py

Edit one byte of a vendored copy and it is no longer byte-identical. Both gates then grade it like
any other file on the branch, and the pin test goes red as well.

## Why not a path exclusion

A ruff or pyright `extend-exclude`, or a `case .estate-auditor/*) continue` in the gates, would
keep waving a file through after somebody edits it here. That turns upstream code into
unreviewed crew code with no gate ever reading it. Grading by bytes closes that hole: the
exemption holds exactly as long as the upstream review it relies on still applies.

## Failure modes

If the pin cannot be read or parsed, the helper exits 2 and prints nothing, so the gates exempt
nothing and grade every vendored copy (`FM:crew.vendored-pin-unreadable`). This and every other
exit in the two gates is registered in `catalog/failure-modes.json` with its resolution. The
falsifier that names each id is `tests/test_vendored_pinned_exemption.py`.

## Measured

Before this change, crew-qa was red on every pull request. On lane
`lane/vendor-estate-guards-20261114`, 12-mature-platform refused two vendored files for a missing
`Rejected:` header, and 15-code-standard found 9 ruff findings in them (crew-qa run 43604571450).
After it, crew-qa run 46435948854 on the same lane printed `PASS=14  FAIL=0  CANNOT RUN=6   of 20`
and `562 passed, 5 skipped`.
