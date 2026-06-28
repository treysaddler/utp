#!/usr/bin/env python3
"""Generate the Quarto schema-reference page from the LinkML schemas.

This keeps documentation honest: the reference is derived from the schema
source, not hand-maintained. Run via `make docs-reference` (or directly) before
rendering the Quarto site.
"""
import os

from linkml_runtime.utils.schemaview import SchemaView

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMAS = [
    ("Core", os.path.join(ROOT, "schema", "utp_schema.yaml")),
    ("Governance module", os.path.join(ROOT, "schema", "utp_governance.yaml")),
]
OUT = os.path.join(ROOT, "docs", "quarto", "schema-reference.qmd")


def render_class(sv: SchemaView, cls_name: str) -> list[str]:
    cls = sv.get_class(cls_name)
    lines = [f"### {cls_name}", ""]
    if cls.description:
        lines += [cls.description.strip(), ""]
    if cls.is_a:
        lines += [f"*Inherits from:* `{cls.is_a}`", ""]
    slots = sv.class_induced_slots(cls_name)
    if slots:
        lines += ["| Slot | Range | Card. | Required | Description |",
                  "|------|-------|-------|----------|-------------|"]
        for s in slots:
            card = "multi" if s.multivalued else "single"
            req = "yes" if s.required else "—"
            desc = (s.description or "").replace("\n", " ").strip()
            lines.append(f"| `{s.name}` | `{s.range}` | {card} | {req} | {desc} |")
        lines.append("")
    return lines


def render_enum(sv: SchemaView, enum_name: str) -> list[str]:
    e = sv.get_enum(enum_name)
    vals = ", ".join(f"`{v}`" for v in e.permissible_values)
    lines = [f"### {enum_name}", ""]
    if e.description:
        lines += [e.description.strip(), ""]
    lines += [f"**Values:** {vals}", ""]
    return lines


def main() -> None:
    out = ["---", 'title: "Schema Reference"', "---", "",
           "::: callout-note",
           "This page is generated from the LinkML schemas by "
           "`scripts/gen_schema_reference.py`. Do not edit by hand.",
           ":::", ""]

    seen_classes: set[str] = set()
    seen_enums: set[str] = set()

    for label, path in SCHEMAS:
        sv = SchemaView(path)
        # Only document definitions declared in THIS schema file (not imports),
        # so each class/enum appears once under its owning module.
        local_classes = [c for c in sv.all_classes(imports=False)
                         if c not in seen_classes]
        local_enums = [e for e in sv.all_enums(imports=False)
                       if e not in seen_enums]
        if not local_classes and not local_enums:
            continue
        out += [f"## {label}", ""]
        if local_classes:
            out += ["#### Classes", ""]
            for c in local_classes:
                out += render_class(sv, c)
                seen_classes.add(c)
        if local_enums:
            out += ["#### Enumerations", ""]
            for e in local_enums:
                out += render_enum(sv, e)
                seen_enums.add(e)

    with open(OUT, "w") as fh:
        fh.write("\n".join(out))
    print(f"Wrote {OUT} ({len(seen_classes)} classes, {len(seen_enums)} enums)")


if __name__ == "__main__":
    main()
