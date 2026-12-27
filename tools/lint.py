"""Static checks for the Hearsay mod. Prints OK or the problems found (exit 1)."""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BOM = "\ufeff"
CERT_WRITERS = ("hearsay_set_cert_at_least_effect", "hearsay_downgrade_known_effect")
MIL_WRITERS = ("hearsay_set_mil_at_least_effect", "hearsay_mil_inherit_effect", "hearsay_mil_baseline_migrate_effect")
REQUIRED_EFFECTS = CERT_WRITERS + MIL_WRITERS


def strip_comments_and_strings(text: str) -> str:
    out = []
    for line in text.splitlines():
        line = re.sub(r'"[^"]*"', '""', line)
        out.append(line.split("#", 1)[0])
    return "\n".join(out)


def top_level_blocks(text: str) -> dict[str, str]:
    """Map each top-level `name = { ... }` to its body (comments/strings stripped)."""
    clean = strip_comments_and_strings(text)
    blocks, depth, name, start = {}, 0, None, 0
    for m in re.finditer(r"([A-Za-z0-9_.:]+)\s*=\s*\{|\{|\}", clean):
        tok = m.group(0)
        if tok.endswith("{"):
            if depth == 0 and m.group(1):
                name, start = m.group(1), m.end()
            depth += 1
        else:
            depth -= 1
            if depth == 0 and name:
                blocks[name] = clean[start:m.start()]
                name = None
    return blocks


def script_files():
    for sub in ("common", "events"):
        yield from sorted((ROOT / sub).rglob("*.txt")) if (ROOT / sub).exists() else []


def loc_files():
    return sorted((ROOT / "localization").rglob("*.yml")) if (ROOT / "localization").exists() else []


def lint() -> list[str]:
    problems = []
    recorded = set(json.loads((ROOT / "tools/gui_bases.json").read_text())) if (ROOT / "tools/gui_bases.json").exists() else set()
    if (ROOT / "tools/gui_type_bases.json").exists():
        recorded.add("gui/!!!!!!!!!!!!!!!!_hearsay_types.gui")
    recorded |= {"gui/hearsay_intel_map.gui", "gui/scripted_widgets/hearsay_intel_map.txt"}  # ours alone
    for path in sorted((ROOT / "gui").rglob("*")) if (ROOT / "gui").exists() else []:
        rel = path.relative_to(ROOT).as_posix()
        if path.is_file() and rel not in recorded:
            problems.append(f"{rel}: gui/ may only hold generated copies listed in tools/gui_bases.json")

    effects, defined_events, used_events = {}, set(), set()
    our_on_actions, referenced_on_actions = set(), set()
    cert_writes = []
    mil_writes = []
    for path in script_files():
        rel = path.relative_to(ROOT)
        raw = path.read_text(encoding="utf-8")
        if not raw.startswith(BOM):
            problems.append(f"{rel}: missing UTF-8 BOM")
        elif raw.startswith(BOM + BOM):
            problems.append(f"{rel}: double UTF-8 BOM")
        clean = strip_comments_and_strings(raw)
        if clean.count("{") != clean.count("}"):
            problems.append(f"{rel}: unbalanced braces ({clean.count('{')} vs {clean.count('}')})")
            continue
        blocks = top_level_blocks(raw)
        if "scripted_effects" in rel.parts:
            effects.update(blocks)
        if "on_action" in rel.parts:
            our_on_actions.update(blocks)
            for body in blocks.values():
                for group in re.findall(r"on_actions\s*=\s*\{([^}]*)\}", body):
                    referenced_on_actions.update(group.split())
        for name, body in blocks.items():
            if re.search(r"name\s*=\s*hearsay_cert\b", body):
                cert_writes.append((str(rel), name))
            if re.search(r"name\s*=\s*hearsay_mil(?:_u)?\b", body):
                mil_writes.append((str(rel), name))
        defined_events.update(re.findall(r"^(hearsay\.\d+)\s*=\s*\{", clean, re.M))
        used_events.update(re.findall(r"\b(?:id\s*=\s*|trigger_event\s*=\s*)(hearsay\.\d+)", clean))

    for needed in REQUIRED_EFFECTS:
        if needed not in effects:
            problems.append(f"missing scripted effect {needed}")
    for rel, name in cert_writes:
        if name not in CERT_WRITERS:
            problems.append(f"{rel}: {name} writes hearsay_cert (only {', '.join(CERT_WRITERS)} may)")
    for rel, name in mil_writes:
        if name not in MIL_WRITERS:
            problems.append(f"{rel}: {name} writes hearsay_mil (only {', '.join(MIL_WRITERS)} may)")
    for ev in sorted(used_events - defined_events):
        problems.append(f"event {ev} is triggered but not defined")
    for oa in sorted(n for n in referenced_on_actions if n.startswith("hearsay_") and n not in our_on_actions):
        problems.append(f"on_action {oa} is referenced but not defined")

    seen = {}
    event_loc_refs = set()
    for path in sorted((ROOT / "events").rglob("*.txt")) if (ROOT / "events").exists() else []:
        clean = strip_comments_and_strings(path.read_text(encoding="utf-8"))
        event_loc_refs.update(re.findall(r"\b(?:title|desc|custom_tooltip)\s*=\s*(hearsay[\w.]*)", clean))
        event_loc_refs.update(re.findall(r"\bname\s*=\s*(hearsay\.[\w.]+)", clean))
    for path in loc_files():
        rel = path.relative_to(ROOT)
        raw = path.read_text(encoding="utf-8")
        if not raw.startswith(BOM + "l_english:"):
            problems.append(f"{rel}: must start with BOM + 'l_english:'")
        for key in re.findall(r"^ ([A-Za-z0-9_.]+):\d*\s*\"", raw, re.M):
            if key in seen and seen[key] != rel:
                problems.append(f"duplicate loc key {key} in {rel} and {seen[key]}")
            elif key in seen:
                problems.append(f"duplicate loc key {key} in {rel}")
            seen[key] = rel
    for ref in sorted(event_loc_refs - set(seen)):
        problems.append(f"loc key {ref} is used in events but not defined")
    return problems


if __name__ == "__main__":
    found = lint()
    for p in found:
        print(p)
    print("OK" if not found else f"{len(found)} problem(s)")
    sys.exit(1 if found else 0)
