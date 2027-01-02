"""Build what goes on Steam, without the tools: Hearsay itself, and its patch for the Immersive Historical Collection (IHC).

Usage: python3 tools/release.py <folder>             writes <folder>/hearsay and <folder>/hearsay_ihc
       python3 tools/release.py --hearsay <target>  writes Hearsay alone to <target>, whatever the playset

Hearsay is made from the game alone. The repository holds the version for the author's playset, which is IHC, so the patch is
what differs between the two. Takes the last commit, generates and checks everything in a temporary folder, and replaces the
targets only if all is well.
"""
import filecmp
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import playset

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHIPPED = ("common", "events", "gfx", "gui", "localization", "descriptor.mod", "thumbnail.png")
GENERATED = ("gui", "localization/replace")  # nothing written by hand in there: leaves no copy of a mod behind
# Those that use what others wrote come last.
GENERATORS = ("gen_loc", "gen_layers", "gen_sort", "gen_intel_map", "gen_wealth", "gen_mil", "gen_traits")

IHC = "3828582426"  # IHC - Mega Compatch, the last mod of the collection


def run(work: pathlib.Path, script: str, plain: str = "1") -> None:
    env = {**os.environ, "HEARSAY_PLAIN": plain, "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, script], cwd=work, env=env, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"{script} failed:\n{done.stdout[-3000:]}{done.stderr[-3000:]}")


def check_target(target: pathlib.Path) -> None:
    """The target is replaced as a whole, so it may hold nothing that a release does not."""
    if target.exists() and (other := sorted(p.name for p in target.iterdir() if p.name not in SHIPPED)):
        raise SystemExit(f"{target} is not a release folder, it holds {', '.join(other)}")


def patch_descriptor(descriptor: str) -> str:
    needs = 'dependencies={\n\t"Hearsay"\n\t"IHC - Mega Compatch"\n}\n'
    return descriptor.replace('name="Hearsay"', 'name="Hearsay - IHC Patch"').rstrip("\n") + "\n" + needs


def write_patch(mine: pathlib.Path, plain: pathlib.Path, mods: list[pathlib.Path], patch: pathlib.Path) -> None:
    """Fill the patch with the files of mine that differ from the plain version, so that both together are mine."""
    def files(root: pathlib.Path) -> set[pathlib.Path]:
        return {p.relative_to(root) for name in SHIPPED for p in (root / name).rglob("*") if p.is_file()}

    source = {rel: mine / rel for rel in files(mine)
              if not (plain / rel).is_file() or not filecmp.cmp(mine / rel, plain / rel, shallow=False)}
    for rel in files(plain) - files(mine):  # Hearsay needs no copy of it here, so give back the one of the last mod
        source.update({rel: mod / rel for mod in mods if (mod / rel).is_file()})
    for rel, path in source.items():
        (patch / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, patch / rel)


def install(source: pathlib.Path, target: pathlib.Path) -> None:
    """Replace the target with what ships of the source."""
    if target.exists():
        shutil.rmtree(target)
    target.mkdir()
    for name in SHIPPED:
        if (source / name).exists():
            (source / name).rename(target / name)


def make_plain(work: pathlib.Path) -> None:
    """Turn a clone of the repository into the version made from the game alone, and check it."""
    for rel in GENERATED:
        shutil.rmtree(work / rel)
    for name in GENERATORS:
        run(work, f"tools/{name}.py")
    checks = ["tools/lint.py", "tools/check_gui_bases.py",
              *(p.relative_to(work).as_posix() for p in sorted((work / "tools/tests").glob("test_*.py")))]
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda script: run(work, script), checks))


def build_hearsay(target: pathlib.Path) -> None:
    check_target(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = pathlib.Path(tmp) / "hearsay"
        subprocess.run(["git", "clone", "-q", str(ROOT), str(work)], check=True)
        make_plain(work)
        install(work, target)


def build(folder: pathlib.Path) -> None:
    targets = {name: folder / name for name in ("hearsay", "hearsay_ihc")}
    for target in targets.values():
        check_target(target)
    mods = playset.enabled_mod_dirs()
    if IHC not in [mod.name for mod in mods]:
        raise SystemExit("The active playset is not the Immersive Historical Collection, which the patch is made from")
    run(ROOT, "tools/check_gui_bases.py", plain="")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        work, mine, patch = (pathlib.Path(tmp) / name for name in ("hearsay", "mine", "hearsay_ihc"))
        subprocess.run(["git", "clone", "-q", str(ROOT), str(work)], check=True)
        shutil.copytree(work, mine)
        make_plain(work)
        write_patch(mine, work, mods, patch)
        (patch / "descriptor.mod").write_text(patch_descriptor((work / "descriptor.mod").read_text()))
        shutil.copyfile(work / "tools/ihc_thumbnail.png", patch / "thumbnail.png")
        install(work, targets["hearsay"])
        install(patch, targets["hearsay_ihc"])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--hearsay":
        build_hearsay(pathlib.Path(sys.argv[2]).resolve())
    elif len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        build(pathlib.Path(sys.argv[1]).resolve())
    else:
        raise SystemExit(__doc__)
    print(f"Release built in {sys.argv[-1]}")
