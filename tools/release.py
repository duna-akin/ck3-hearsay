"""Build Hearsay for players: from the game alone, without the mods of the author's playset and without the tools.

Usage: python3 tools/release.py <empty or earlier release folder>

Takes the last commit, generates and checks everything in a temporary folder, and replaces the target only if all is well.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHIPPED = ("common", "events", "gfx", "gui", "localization", "descriptor.mod", "thumbnail.png")
GENERATED = ("gui", "localization/replace")  # nothing written by hand in there: leaves no copy of a mod behind
# Those that use what others wrote come last.
GENERATORS = ("gen_loc", "gen_layers", "gen_sort", "gen_intel_map", "gen_wealth", "gen_mil", "gen_traits")


def run(work: pathlib.Path, script: str) -> None:
    env = {**os.environ, "HEARSAY_PLAIN": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, script], cwd=work, env=env, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"{script} failed:\n{done.stdout[-3000:]}{done.stderr[-3000:]}")


def check_target(target: pathlib.Path) -> None:
    """The target is replaced as a whole, so it may hold nothing that a release does not."""
    if target.exists() and (other := sorted(p.name for p in target.iterdir() if p.name not in SHIPPED)):
        raise SystemExit(f"{target} is not a release folder, it holds {', '.join(other)}")


def build(target: pathlib.Path) -> None:
    check_target(target)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = pathlib.Path(tmp) / "hearsay"
        subprocess.run(["git", "clone", "-q", str(ROOT), str(work)], check=True)
        for rel in GENERATED:
            shutil.rmtree(work / rel)
        for name in GENERATORS:
            run(work, f"tools/{name}.py")
        checks = ["tools/lint.py", "tools/check_gui_bases.py",
                  *(p.relative_to(work).as_posix() for p in sorted((work / "tools/tests").glob("test_*.py")))]
        with ThreadPoolExecutor() as pool:
            list(pool.map(lambda script: run(work, script), checks))
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        for name in SHIPPED:
            if (work / name).exists():
                (work / name).rename(target / name)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    build(pathlib.Path(sys.argv[1]).resolve())
    print(f"Release built in {sys.argv[1]}")
