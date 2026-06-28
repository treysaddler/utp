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

Exit code 0 = all good; 1 = at least one violation; 2 = usage/IO error.

Run:
    python scripts/check_release.py                 # diff vs auto base, no tag
    python scripts/check_release.py --tag v0.2.0    # also assert tag match
    python scripts/check_release.py --base v0.1.0    # explicit base ref
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from typing import Optional

from linkml_runtime.utils.schemaview import SchemaView

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCHEMA_DIR = os.path.join(ROOT, "schema")
CORE_SCHEMA = "utp_schema.yaml"  # the one whose MAJOR maps to the wire

SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")


# --------------------------------------------------------------------------- #
# SemVer helpers
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, order=True)
class SemVer:
    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, text: str) -> "SemVer":
        m = SEMVER_RE.match(text.strip())
        if not m:
            raise ValueError(f"not a SemVer string: {text!r}")
        return cls(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    def __str__(self) -> str:  # noqa: D401
        return f"{self.major}.{self.minor}.{self.patch}"

    @property
    def breaking_lever(self) -> str:
        """Which component must move for a breaking change (ADR-0006)."""
        return "minor" if self.major == 0 else "major"


# --------------------------------------------------------------------------- #
# git plumbing
# --------------------------------------------------------------------------- #
def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def _git_ok(*args: str) -> bool:
    return (
        subprocess.run(["git", *args], cwd=ROOT, capture_output=True).returncode == 0
    )


def previous_tag() -> Optional[str]:
    """Most recent vX.Y.Z tag reachable from HEAD's parent, if any."""
    try:
        tags = _git("tag", "--list", "v*", "--sort=-v:refname").splitlines()
    except subprocess.CalledProcessError:
        return None
    return tags[0] if tags else None


def resolve_base_ref(explicit: Optional[str]) -> Optional[str]:
    if explicit:
        if not _git_ok("rev-parse", "--verify", "--quiet", explicit + "^{commit}"):
            print(f"ERROR: base ref {explicit!r} does not resolve.", file=sys.stderr)
            sys.exit(2)
        return explicit
    tag = previous_tag()
    if tag:
        return tag
    for cand in ("origin/main", "main"):
        if _git_ok("rev-parse", "--verify", "--quiet", cand):
            return cand
    return None


def schema_files_at_ref(ref: str) -> list[str]:
    try:
        out = _git("ls-tree", "-r", "--name-only", ref, "--", "schema/")
    except subprocess.CalledProcessError:
        return []
    return [line for line in out.splitlines() if line.endswith(".yaml")]


def materialize_ref(ref: str, dest: str) -> dict[str, str]:
    """Write every schema/*.yaml from ``ref`` into ``dest`` (flat basenames).

    Returns {basename: abspath}. Keeping basenames lets LinkML ``imports:``
    resolve between modules inside the temp dir exactly as in-tree.
    """
    written: dict[str, str] = {}
    for path in schema_files_at_ref(ref):
        content = _git("show", f"{ref}:{path}")
        base = os.path.basename(path)
        out = os.path.join(dest, base)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(content)
        written[base] = out
    return written


# --------------------------------------------------------------------------- #
# schema snapshots
# --------------------------------------------------------------------------- #
@dataclass
class SlotShape:
    required: bool
    range: Optional[str]
    multivalued: bool


@dataclass
class SchemaSnapshot:
    version: Optional[str]
    classes: dict[str, dict[str, SlotShape]]  # class -> slot -> shape
    enums: dict[str, set[str]]  # enum -> permissible value keys


def snapshot(schema_path: str) -> SchemaSnapshot:
    sv = SchemaView(schema_path)
    classes: dict[str, dict[str, SlotShape]] = {}
    for cname in sv.all_classes(imports=False):
        shape: dict[str, SlotShape] = {}
        for slot in sv.class_induced_slots(cname):
            shape[slot.name] = SlotShape(
                required=bool(slot.required),
                range=slot.range,
                multivalued=bool(slot.multivalued),
            )
        classes[cname] = shape
    enums: dict[str, set[str]] = {}
    for ename in sv.all_enums(imports=False):
        e = sv.get_enum(ename)
        enums[ename] = set((e.permissible_values or {}).keys())
    version = sv.schema.version
    return SchemaSnapshot(version=version, classes=classes, enums=enums)


# --------------------------------------------------------------------------- #
# diff
# --------------------------------------------------------------------------- #
@dataclass
class Diff:
    breaking: list[str] = field(default_factory=list)
    additive: list[str] = field(default_factory=list)

    @property
    def has_breaking(self) -> bool:
        return bool(self.breaking)

    @property
    def has_any(self) -> bool:
        return bool(self.breaking or self.additive)


def diff_snapshots(base: SchemaSnapshot, head: SchemaSnapshot, module: str) -> Diff:
    d = Diff()
    p = f"[{module}]"

    # classes
    for cname in base.classes:
        if cname not in head.classes:
            d.breaking.append(f"{p} class removed/renamed: {cname}")
    for cname in head.classes:
        if cname not in base.classes:
            d.additive.append(f"{p} class added: {cname}")

    # slots within surviving classes
    for cname, base_slots in base.classes.items():
        head_slots = head.classes.get(cname)
        if head_slots is None:
            continue  # already reported as class removal
        for sname, bshape in base_slots.items():
            hshape = head_slots.get(sname)
            if hshape is None:
                d.breaking.append(f"{p} slot removed/renamed: {cname}.{sname}")
                continue
            if hshape.required and not bshape.required:
                d.breaking.append(
                    f"{p} slot made required: {cname}.{sname}"
                )
            if bshape.range != hshape.range:
                d.breaking.append(
                    f"{p} slot range changed: {cname}.{sname} "
                    f"{bshape.range} -> {hshape.range}"
                )
            if bshape.multivalued != hshape.multivalued:
                d.breaking.append(
                    f"{p} slot cardinality changed: {cname}.{sname} "
                    f"multivalued {bshape.multivalued} -> {hshape.multivalued}"
                )
        for sname in head_slots:
            if sname not in base_slots:
                d.additive.append(f"{p} slot added: {cname}.{sname}")

    # enums
    for ename, bvals in base.enums.items():
        hvals = head.enums.get(ename)
        if hvals is None:
            d.breaking.append(f"{p} enum removed/renamed: {ename}")
            continue
        removed = bvals - hvals
        for v in sorted(removed):
            d.breaking.append(f"{p} enum value removed (narrowed): {ename}.{v}")
        for v in sorted(hvals - bvals):
            d.additive.append(f"{p} enum value added: {ename}.{v}")
    for ename in head.enums:
        if ename not in base.enums:
            d.additive.append(f"{p} enum added: {ename}")

    return d


# --------------------------------------------------------------------------- #
# checks
# --------------------------------------------------------------------------- #
def required_bump_ok(base_v: SemVer, head_v: SemVer, breaking: bool) -> tuple[bool, str]:
    """Is head_v an adequate bump over base_v given whether a break happened?"""
    if head_v <= base_v:
        return False, (
            f"version did not increase ({base_v} -> {head_v}); "
            "every release must bump the version"
        )
    if not breaking:
        return True, f"version bump {base_v} -> {head_v} (additive/patch) OK"
    lever = base_v.breaking_lever
    if lever == "minor":
        moved = head_v.minor > base_v.minor or head_v.major > base_v.major
        need = "MINOR (pre-1.0 breaking lever)"
    else:
        moved = head_v.major > base_v.major
        need = "MAJOR"
    if moved:
        return True, f"breaking change with {need} bump {base_v} -> {head_v} OK"
    return False, (
        f"BREAKING change requires a {need} bump, but version went "
        f"{base_v} -> {head_v}"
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
    sys.exit(main())
