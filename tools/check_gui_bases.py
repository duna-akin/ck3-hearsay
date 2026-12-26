"""Report Hearsay GUI copies whose base file changed or is no longer the winning file.

Run after game or mod updates: python3 tools/check_gui_bases.py  (exit 1 = re-merge needed:
python3 tools/gen_mil.py gui, then review and commit).
"""
import hashlib
import json
import pathlib
import sys

import playset

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASES = ROOT / "tools" / "gui_bases.json"


def winner(rel: str) -> pathlib.Path | None:
    found = None
    for d in playset.game_and_mod_dirs():
        if (d / rel).exists():
            found = d / rel
    return found


def problems() -> list[str]:
    out = []
    for rel, info in json.loads(BASES.read_text()).items():
        base = pathlib.Path(info["base"])
        win = winner(rel)
        if win is None or win.resolve() != base.resolve():
            out.append(f"{rel}: winning base is now {win}, recorded {base}")
        elif hashlib.sha256(base.read_bytes()).hexdigest() != info["sha256"]:
            out.append(f"{rel}: base {base} changed since it was merged")
    return out


if __name__ == "__main__":
    import gen_traits

    found = problems() + gen_traits.type_problems()
    for p in found:
        print(p)
    print("OK" if not found else f"{len(found)} file(s) need re-merging")
    sys.exit(1 if found else 0)
