#!/usr/bin/env python3
"""Package a Windows release of Deja Vu: Reimagined: dist/DejaVu-Reimagined-VERSION/ and two zips.

usage: python remaster/tools/package_release.py VERSION

It builds the program itself, with this PC's folders (and so the user's name) kept out of it, and stops if
any are left. The folder holds the program, dejavu.ini (the mouse and 16:9 on), the player's README (remaster/release/README.txt), the licences, recomplauncher.json at the
top (RecompLauncher reads it from there: how to start the game with the player's ROM, where the saves
are) and art/ (the paintings and layers from art/hd, without the fit_*.png checks, and art/ui).
DejaVu-Reimagined-VERSION-Windows.zip is all of it; ...-program-only.zip leaves out art/, for updating
an install that has it. No game data goes in: the program asks for the player's own ROM.
"""
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def build():
    """cargo build --release with the build folders' paths replaced. RUSTFLAGS takes the place of the flags in
    remaster/.cargo/config.toml, so the static C runtime is asked for here too."""
    home = Path.home()
    cargo = Path(os.environ.get("CARGO_HOME", home / ".cargo"))
    flags = ["-Ctarget-feature=+crt-static", f"--remap-path-prefix={home}=home", f"--remap-path-prefix={cargo}=cargo",
             f"--remap-path-prefix={REPO}=deja-vu", "-Clink-arg=/PDBALTPATH:%_PDB%"]
    # The C++ libraries (glslang) put their files' paths in assert messages: cl reads more options from CL.
    # Cargo doesn't see that it changed, so the library is built again.
    env = dict(os.environ, CARGO_ENCODED_RUSTFLAGS="\x1f".join(flags), CL=f"/d1trimfile:{cargo}\\")
    subprocess.run(["cargo", "clean", "--release", "-p", "glslang-sys"], cwd=REPO / "remaster", env=env, check=True)
    subprocess.run(["cargo", "build", "--release"], cwd=REPO / "remaster", env=env, check=True)


def check_private(exe):
    data, user = exe.read_bytes(), Path.home().name
    for text in (data, data.replace(b"\0", b"")):  # as it is, and UTF-16 as plain text
        found = re.search(rb"[Uu]sers[\\/]+" + re.escape(user.encode()) + rb"[\x20-\x7e]*", text)
        if found:
            sys.exit(f"package_release: the program holds a path from this PC: {found[0][:120]!r}")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__.splitlines()[2])
    version = sys.argv[1]
    exe = REPO / "remaster" / "target" / "release" / "dejavu-remaster.exe"
    build()
    check_private(exe)
    name = f"DejaVu-Reimagined-{version}"
    out = REPO / "dist" / name
    if out.exists():
        shutil.rmtree(out)
    (out / "licenses").mkdir(parents=True)
    shutil.copy2(exe, out / "DejaVu-Reimagined.exe")
    ini = (REPO / "dejavu.ini").read_text(encoding="utf-8")
    ini = ini.replace("MouseAndTouch = 0", "MouseAndTouch = 1").replace("Widescreen = off", "Widescreen = 16:9")
    (out / "dejavu.ini").write_text(ini, encoding="utf-8")
    readme = (REPO / "remaster" / "release" / "README.txt").read_text(encoding="utf-8")
    (out / "README.txt").write_text(readme.replace("{version}", version), encoding="utf-8")
    shutil.copy2(REPO / "LICENSE", out / "LICENSE.txt")
    shutil.copy2(REPO / "recomplauncher.json", out / "recomplauncher.json")
    shutil.copy2(REPO / "remaster" / "fonts" / "OFL.txt", out / "licenses" / "CourierPrime-OFL.txt")
    shutil.copy2(REPO / "remaster" / "release" / "THIRD-PARTY.txt", out / "licenses" / "THIRD-PARTY.txt")
    for part in ("hd", "ui"):
        src, dst = REPO / "art" / part, out / "art" / part
        dst.mkdir(parents=True)
        for f in src.iterdir():
            if f.is_file() and not f.name.startswith("fit_") and f.suffix.lower() in (".png", ".txt"):
                shutil.copy2(f, dst / f.name)
    for leftover in ("dejavu_assets.dat", "saves"):  # never ship game data or a save
        p = out / leftover
        if p.is_file():
            p.unlink()
        elif p.is_dir():
            shutil.rmtree(p)
    for zip_name, with_art in ((f"{name}-Windows.zip", True), (f"{name}-Windows-program-only.zip", False)):
        path = REPO / "dist" / zip_name
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(out.rglob("*")):
                rel = f.relative_to(out)
                if f.is_file() and (with_art or rel.parts[0] != "art"):
                    z.write(f, Path(name) / rel)
        print(f"{path.name}: {path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
