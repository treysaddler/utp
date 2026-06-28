#!/usr/bin/env python3
"""Changelog-honesty check for UTP.

Implements the ADR-0006 follow-up: "Add a CHANGELOG.md (Keep a Changelog
format), curated per release." The changelog is *curated* by humans, but kept
*honest* by the same machine that gates releases — this script reuses the LinkML
diff engine from ``utp_schema_diff`` so the breaking-vs-additive judgment can
never disagree with ``check_release.py``.

Two modes:

  RELEASE (a tag like ``v0.2.0`` is in play, via ``--tag`` or $GITHUB_REF_NAME):
    1. CHANGELOG.md must contain a ``## [X.Y.Z]`` section for the tag version.
    2. If the schema diff against the base ref finds ANY breaking change, that
       version's section must contain a line beginning with the literal marker
       ``**BREAKING:**``. A breaking release with no documented break fails CI.

  ADVISORY (no tag — PR / branch push):
    - Confirms an ``## [Unreleased]`` section exists to collect in-flight notes.
    - If the diff finds a breaking change, warns (non-fatal) that the eventual
      release section will need a ``**BREAKING:**`` marker. This surfaces the
      requirement at PR time without blocking work-in-progress.

Exit code 0 = OK; 1 = violation; 2 = usage/IO error.

Run:
    python scripts/check_changelog.py                # advisory (no tag)
    python scripts/check_changelog.py --tag v0.2.0   # enforce release section
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utp_schema_diff import (  # noqa: E402
    CORE_SCHEMA,
    ROOT,
    SCHEMA_DIR,
    SEMVER_RE,
    SemVer,
    diff_snapshots,
    materialize_ref,
    resolve_base_ref,
    snapshot,
)

CHANGELOG = os.path.join(ROOT, "CHANGELOG.md")
BREAKING_MARKER = "**BREAKING:**"
# A version heading: "## [0.2.0] - 2026-07-01" (date optional for robustness).
SECTION_RE = re.compile(r"^##\s*\[(?P<ver>\d+\.\d+\.\d+)\]", re.MULTILINE)


def read_changelog() -> str:
    if not os.path.exists(CHANGELOG):
        print(f"ERROR: {CHANGELOG} does not exist.", file=sys.stderr)
        sys.exit(2)
    with open(CHANGELOG, encoding="utf-8") as fh:
        return fh.read()


def section_body(text: str, version: str) -> str | None:
    """Return the markdown body of the ``## [version]`` section, or None.

    The body runs from that heading up to (but not including) the next
    ``## [`` heading or the link-reference footer at EOF.
    """
    matches = list(SECTION_RE.finditer(text))
    for i, m in enumerate(matches):
        if m.group("ver") == version:
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            return text[start:end]
    return None


def has_unreleased(text: str) -> bool:
    return re.search(r"^##\s*\[Unreleased\]", text, re.MULTILINE) is not None


def detect_breaking(base_ref: str | None) -> tuple[bool, list[str]]:
    """Return (any_breaking, lines) from diffing every module vs base_ref."""
    if base_ref is None:
        return False, ["no base ref; cannot diff (first release?)"]
    lines: list[str] = []
    any_breaking = False
    with tempfile.TemporaryDirectory() as tmp:
        base_files = materialize_ref(base_ref, tmp)
        if CORE_SCHEMA not in base_files:
            return False, [f"base ref {base_ref} has no {CORE_SCHEMA}; skipping"]
        head_files = {f for f in os.listdir(SCHEMA_DIR) if f.endswith(".yaml")}
        for base_name in sorted(base_files):
            if base_name not in head_files:
                any_breaking = True
                lines.append(f"[{base_name}] module removed (BREAKING)")
                continue
            d = diff_snapshots(
                snapshot(base_files[base_name]),
                snapshot(os.path.join(SCHEMA_DIR, base_name)),
                base_name,
            )
            for line in d.breaking:
                any_breaking = True
                lines.append(line)
    return any_breaking, lines


def main() -> int:
    ap = argparse.ArgumentParser(description="UTP changelog-honesty check.")
    ap.add_argument("--tag", default=os.environ.get("GITHUB_REF_NAME"),
                    help="Release tag to check (default: $GITHUB_REF_NAME).")
    ap.add_argument("--base", default=None,
                    help="Base git ref to diff against (default: previous tag "
                         "or origin/main).")
    args = ap.parse_args()

    tag = args.tag if (args.tag and SEMVER_RE.match(args.tag)) else None

    text = read_changelog()
    violations: list[str] = []
    notes: list[str] = []

    base_ref = resolve_base_ref(args.base)
    any_breaking, diff_lines = detect_breaking(base_ref)

    print("=== UTP changelog check ===")
    if base_ref:
        print(f"diffing against base ref: {base_ref}")
    for line in diff_lines:
        print(f"  {'BREAKING ' if any_breaking else ''}{line}")

    if tag:
        version = str(SemVer.parse(tag))
        print(f"release mode: tag {tag} -> version {version}")
        body = section_body(text, version)
        if body is None:
            violations.append(
                f"CHANGELOG.md has no '## [{version}]' section for tag {tag}. "
                "Add a versioned entry before tagging the release."
            )
        else:
            notes.append(f"found changelog section for {version}")
            if any_breaking and BREAKING_MARKER not in body:
                violations.append(
                    f"schema diff detected a BREAKING change, but the "
                    f"'## [{version}]' changelog section has no "
                    f"'{BREAKING_MARKER}' line. Document what broke and the "
                    "migration path (ADR-0006)."
                )
            elif any_breaking:
                notes.append(
                    f"breaking change is documented with {BREAKING_MARKER} OK"
                )
            else:
                notes.append("no breaking change detected; no marker required")
    else:
        # Advisory mode: don't block work-in-progress, just surface state.
        if has_unreleased(text):
            notes.append("[Unreleased] section present OK")
        else:
            violations.append(
                "CHANGELOG.md has no '## [Unreleased]' section to collect "
                "in-flight notes. Add one."
            )
        if any_breaking:
            notes.append(
                "NOTE: a breaking change is in this diff — the eventual release "
                f"section will need a {BREAKING_MARKER} line (enforced on tag)."
            )

    print()
    for n in notes:
        print(f"  ok   {n}")
    if violations:
        print()
        print("CHANGELOG CHECK FAILED:")
        for v in violations:
            print(f"  ✗ {v}")
        return 1
    print()
    print("Changelog check: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
