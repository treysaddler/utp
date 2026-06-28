#!/usr/bin/env python3
"""Release consistency + breaking-change check for UTP.

Enforces the versioning rules from ADR-0006. Two independent jobs:

  1. TAG CONSISTENCY. If a release tag is in play (argument, or GITHUB_REF_NAME
     like ``v0.2.0``), the tag's MAJOR.MINOR.PATCH must match the core schema's
     ``version:``. Per ADR-0006 the core schema MAJOR is what maps to the wire
     ``protocol_version`` MAJOR, so a mismatch here means the wire and the repo
     disagree about compatibility — a release-blocking error.

  2. BREAKING-CHANGE DETECTION. Diff each ``schema/*.yaml`` against a base git
     ref (previous tag, or ``origin/main``, or an explicit ``--base``). Removing
     or renaming a class/slot, making an optional slot required, or narrowing an
     enum (removing a permissible value) is a BREAKING change and requires a
     version bump on the "breaking lever":
        - pre-1.0 (MAJOR == 0): the MINOR component   (0.1.x -> 0.2.0)
        - 1.0+         (MAJOR >= 1): the MAJOR component   (1.x.y -> 2.0.0)
     Additive changes (new optional slot/class/enum value/module) require at
     least a MINOR bump pre-1.0 is satisfied by any increase; we only *fail*
     when a breaking change is shipped without the required lever moving.

The snapshot/diff engine lives in ``utp_schema_diff`` and is shared with
``check_changelog.py`` so the breaking-vs-additive classification cannot drift
between the two checks.

Exit code 0 = all good; 1 = at least one violation; 2 = usage/IO error.

Run:
    python scripts/check_release.py                 # diff vs auto base, no tag
    python scripts/check_release.py --tag v0.2.0    # also assert tag match
    python scripts/check_release.py --base v0.1.0    # explicit base ref
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile

from utp_schema_diff import (
    CORE_SCHEMA,
    SCHEMA_DIR,
    SEMVER_RE,
    SemVer,
    diff_snapshots,
    materialize_ref,
    required_bump_ok,
    resolve_base_ref,
    snapshot,
)


def main() -> int:
    ap = argparse.ArgumentParser(description="UTP release consistency check.")
    ap.add_argument("--tag", default=os.environ.get("GITHUB_REF_NAME"),
                    help="Release tag to check (default: $GITHUB_REF_NAME).")
    ap.add_argument("--base", default=None,
                    help="Base git ref to diff against (default: previous tag "
                         "or origin/main).")
    args = ap.parse_args()

    # Only treat the env var as a tag if it looks like one (it can be a branch).
    tag = args.tag if (args.tag and SEMVER_RE.match(args.tag)) else None

    violations: list[str] = []
    notes: list[str] = []

    # --- current (HEAD/working-tree) snapshots ---
    core_path = os.path.join(SCHEMA_DIR, CORE_SCHEMA)
    head_core = snapshot(core_path)
    if not head_core.version:
        violations.append(f"{CORE_SCHEMA} has no version: field")
    print("=== UTP release check ===")
    print(f"core schema version: {head_core.version}")

    # --- (1) tag consistency ---
    if tag:
        try:
            tag_v = SemVer.parse(tag)
            schema_v = SemVer.parse(head_core.version or "")
        except ValueError as e:
            violations.append(f"tag/version parse error: {e}")
        else:
            if (tag_v.major, tag_v.minor, tag_v.patch) != (
                schema_v.major, schema_v.minor, schema_v.patch
            ):
                violations.append(
                    f"tag {tag} disagrees with {CORE_SCHEMA} version "
                    f"{head_core.version} (ADR-0006: core MAJOR maps to the wire "
                    f"protocol_version MAJOR)"
                )
            else:
                notes.append(f"tag {tag} matches core schema version OK")
    else:
        notes.append("no release tag in play; skipping tag-consistency check")

    # --- (2) breaking-change detection vs base ref ---
    base_ref = resolve_base_ref(args.base)
    if base_ref is None:
        notes.append("no base ref (first release?); skipping diff")
    else:
        print(f"diffing against base ref: {base_ref}")
        with tempfile.TemporaryDirectory() as tmp:
            base_files = materialize_ref(base_ref, tmp)
            if CORE_SCHEMA not in base_files:
                notes.append(
                    f"base ref {base_ref} has no {CORE_SCHEMA}; skipping diff"
                )
            else:
                # diff every module present in BOTH refs (plus report new modules)
                head_files = {
                    f for f in os.listdir(SCHEMA_DIR) if f.endswith(".yaml")
                }
                for base_name in sorted(base_files):
                    if base_name not in head_files:
                        violations.append(
                            f"[{base_name}] module removed (BREAKING): file gone"
                        )
                        continue
                    base_snap = snapshot(base_files[base_name])
                    head_snap = snapshot(os.path.join(SCHEMA_DIR, base_name))
                    d = diff_snapshots(base_snap, head_snap, base_name)

                    for line in d.breaking:
                        print(f"  BREAKING {line}")
                    for line in d.additive:
                        print(f"  additive {line}")
                    if not d.has_any:
                        print(f"  [{base_name}] no structural change")

                    # version-bump adequacy for this module
                    try:
                        bv = SemVer.parse(base_snap.version or "")
                        hv = SemVer.parse(head_snap.version or "")
                    except ValueError as e:
                        violations.append(f"[{base_name}] version parse: {e}")
                        continue
                    if d.has_any or bv != hv:
                        ok, msg = required_bump_ok(bv, hv, d.has_breaking)
                        (notes if ok else violations).append(f"[{base_name}] {msg}")
                    else:
                        notes.append(f"[{base_name}] no change, version steady OK")

                # brand-new modules in head
                for name in sorted(head_files - set(base_files)):
                    notes.append(f"[{name}] new module added (additive)")

    # --- report ---
    print()
    for n in notes:
        print(f"  ok   {n}")
    if violations:
        print()
        print("RELEASE CHECK FAILED:")
        for v in violations:
            print(f"  ✗ {v}")
        return 1
    print()
    print("Release check: PASS")
    return 0


if __name__ == "__main__":
    # Make sibling modules importable when run as a script from anywhere.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main())
