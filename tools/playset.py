"""Read the active launcher playset and find the winning version of localization keys."""
import os
import pathlib
import re
import sqlite3

PDX = pathlib.Path(os.path.expanduser("~/.local/share/Paradox Interactive/Crusader Kings III"))
GAME = pathlib.Path(os.path.expanduser("~/.local/share/Steam/steamapps/common/Crusader Kings III/game"))
HEARSAY = pathlib.Path(__file__).resolve().parent.parent
LOC_LINE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"', re.M)


def enabled_mod_dirs() -> list[pathlib.Path]:
    """Enabled mods of the active playset, in load order (Hearsay itself excluded)."""
    db = PDX / "launcher-v2.sqlite"
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select m.dirPath from playsets p join playsets_mods pm on pm.playsetId = p.id "
            "join mods m on m.id = pm.modId where p.isActive = 1 and pm.enabled = 1 order by pm.position"
        ).fetchall()
    finally:
        con.close()
    dirs = [pathlib.Path(r[0]) for r in rows if r[0]]
    return [d for d in dirs if d.resolve() != HEARSAY]


def game_and_mod_dirs() -> list[pathlib.Path]:
    return [GAME] + enabled_mod_dirs()


def _loc_files(d: pathlib.Path):
    """English loc files of one mod: localization/english/** and localization/replace/english/**."""
    base = d / "localization"
    if not base.exists():
        return [], []
    files = sorted(f for f in base.rglob("*.yml") if "english" in f.relative_to(base).parts)
    replace = [f for f in files if "replace" in f.relative_to(base).parts]
    normal = [f for f in files if f not in replace]
    return normal, replace


def loc_index(dirs: list[pathlib.Path]) -> dict[str, tuple[str, pathlib.Path]]:
    """key -> (text, file) of the winning definition. replace/ beats normal. Normal files: later dir
    wins. Replace files: ordered by path inside the mod, then by dir; the last one wins (seen in game:
    MIV's interactive_replace_* beat a later mod's hearsay_mil_lines_*)."""
    normal, replace_files = {}, []
    for i, d in enumerate(dirs):
        n, r = _loc_files(d)
        for f in n:
            text = f.read_text(encoding="utf-8-sig", errors="replace")
            for key, value in LOC_LINE.findall(text):
                normal[key] = (value, f)
        replace_files += [(f.relative_to(d).as_posix(), i, f) for f in r]
    for _, _, f in sorted(replace_files):
        text = f.read_text(encoding="utf-8-sig", errors="replace")
        for key, value in LOC_LINE.findall(text):
            normal[key] = (value, f)
    return normal
