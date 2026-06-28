#!/usr/bin/env python3
"""Shared LinkML schema snapshot + diff engine for UTP release tooling.

This module is the *single source of truth* for "what changed between two
versions of the schema, and is it breaking?" per ADR-0006. Both
``check_release.py`` (release/tag consistency) and ``check_changelog.py``
(changelog honesty) import from here, so the breaking-vs-additive
classification can never drift between the two checks.

Nothing here prints or exits; callers own reporting and exit codes.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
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
