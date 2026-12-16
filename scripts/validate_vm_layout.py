#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Check the layout of factory/vm against decision 48 (the OS layer as a file tree).

- every file in factory/vm/root/ is under an allow-listed path, is a regular file, is not executable
  and is not a symlink;
- factory/vm/provision.d/ holds exactly the fixed list of steps;
- packages.txt holds only package names and comments, and no other file under factory/vm installs
  distribution packages;
- only non-template unit files have an [Install] section (provision enables those units, since the tree
  holds no symlinks);
- the egress allow list holds only domain names, comments and blank lines;
- the devcontainer's Nix feature pins the version in factory/vm/nix.version (queued question 7, I-2).
"""
from __future__ import annotations

import argparse
import os
import re
import stat
import sys
from pathlib import Path

# Adding a new kind of thing to the VM means editing these lists in the same pull request (decision 48).
_UNIT = r"[A-Za-z0-9:_.@-]+\.(service|socket|timer|path|slice|target|mount)"
ROOT_ALLOWED: tuple[tuple[str, str, str], ...] = (
    # (directory under root/, file name, what it holds), both full-match regexes
    (r"etc/systemd/system", _UNIT, "systemd units"),
    (rf"etc/systemd/system/{_UNIT}\.d", r"[^/]+\.conf", "systemd drop-ins"),
    (r"etc/sysusers\.d", r"[^/]+\.conf", "system users"),
    (r"etc/tmpfiles\.d", r"[^/]+\.conf", "directories"),
    (r"etc/polkit-1/rules\.d", r"[^/]+\.rules", "polkit rules"),
    (r"etc/nix", r"nix\.conf", "Nix daemon settings"),
    (r"etc/sysctl\.d", r"[^/]+\.conf", "kernel settings"),
    (r"etc/factory", r"[^/]+", "factory-owned config files"),
    (r"etc/nftables\.d", r"[^/]+\.nft", "firewall rules"),
)
# Written on the VM by another script, so the tree must not own them.
ROOT_RESERVED = frozenset({"etc/factory/project.env"})  # vm/bootstrap
# 20-repo.sh comes before 30-os-layer.sh because units run scripts from the checkout in /opt/factory.
PROVISION_STEPS = ("10-nix.sh", "20-repo.sh", "30-os-layer.sh", "40-devshell.sh", "50-spec-kit.sh")
# The only step that may install distribution packages, from packages.txt.
PACKAGE_STEP = "provision.d/30-os-layer.sh"
# One domain per line (a domain covers its subdomains), read by factory/vm/factory-dns-config.
EGRESS_ALLOW = "etc/factory/egress-allow.txt"

PLACEHOLDER = ".gitkeep"  # keeps an empty directory in git; not installed (lib.sh TREE_PLACEHOLDER)
SAFE_NAME = re.compile(r"[A-Za-z0-9@._+:-]+")
PACKAGE_NAME = re.compile(r"[a-z0-9][a-z0-9+.-]+")
DOMAIN = re.compile(r"([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")  # lib.sh DOMAIN_RE
INSTALL_SECTION = re.compile(r"^\[Install\]", re.MULTILINE)
PACKAGE_INSTALL = re.compile(r"\b(apt-get|apt|aptitude|snap)\s+(\S+\s+)*install\b|\bdpkg\s+(-i|--install)\b")

# The version option of this devcontainer feature, read without a JSONC parser (the file has comments).
NIX_FEATURE_VERSION = re.compile(r'"ghcr\.io/devcontainers/features/nix:[^"]*"\s*:\s*\{[^}]*?"version"\s*:\s*"([^"]*)"')

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VM_DIR = REPO_ROOT / "factory" / "vm"
DEFAULT_DEVCONTAINER = REPO_ROOT / ".devcontainer" / "devcontainer.json"


def _allowed_dir(rel_dir: str) -> bool:
    return any(re.fullmatch(d, rel_dir) for d, _, _ in ROOT_ALLOWED)


def _allowed_file(rel_dir: str, name: str) -> bool:
    return any(re.fullmatch(d, rel_dir) and re.fullmatch(f, name) for d, f, _ in ROOT_ALLOWED)


def check_root(vm_dir: Path) -> list[str]:
    root = vm_dir / "root"
    errors: list[str] = []
    if not root.is_dir():
        return [f"{root} is missing"]
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        for name in sorted(dirnames + filenames):
            path = here / name
            rel = path.relative_to(root).as_posix()
            where = f"factory/vm/root/{rel}"
            if not SAFE_NAME.fullmatch(name):
                errors.append(f"{where}: name may only use letters, digits and @._+:-")
            st = path.lstat()
            if stat.S_ISLNK(st.st_mode):
                errors.append(f"{where}: is a symlink; the tree holds only regular files")
                continue
            if stat.S_ISDIR(st.st_mode):
                continue
            if not stat.S_ISREG(st.st_mode):
                errors.append(f"{where}: not a regular file")
                continue
            if st.st_mode & 0o111:
                errors.append(f"{where}: is executable; the tree holds no scripts (installed 0644)")
            rel_dir = path.parent.relative_to(root).as_posix()
            if name == PLACEHOLDER:
                if st.st_size:
                    errors.append(f"{where}: placeholder must be empty")
                if len(os.listdir(path.parent)) > 1:
                    errors.append(f"{where}: placeholder in a directory that is not otherwise empty")
                if not _allowed_dir(rel_dir):
                    errors.append(f"{where}: directory is not on the allow list")
                continue
            if rel in ROOT_RESERVED:
                errors.append(f"{where}: written on the VM by another script; not part of the tree")
            elif not _allowed_file(rel_dir, name):
                errors.append(f"{where}: not on the allow list in scripts/validate_vm_layout.py")
    return errors


def check_steps(vm_dir: Path) -> list[str]:
    steps_dir = vm_dir / "provision.d"
    if not steps_dir.is_dir():
        return [f"{steps_dir} is missing"]
    found = {p.name for p in steps_dir.iterdir()}
    errors = [f"factory/vm/provision.d/{n}: not in the fixed step list" for n in sorted(found - set(PROVISION_STEPS))]
    errors += [f"factory/vm/provision.d/{n}: missing" for n in PROVISION_STEPS if n not in found]
    return errors


def check_packages(vm_dir: Path) -> list[str]:
    path = vm_dir / "packages.txt"
    if not path.is_file():
        return ["factory/vm/packages.txt is missing"]
    errors: list[str] = []
    for n, line in enumerate(path.read_text().splitlines(), start=1):
        if not (line.startswith("#") or PACKAGE_NAME.fullmatch(line)):
            errors.append(f"factory/vm/packages.txt:{n}: not a package name or a comment: {line!r}")
    for path in sorted(vm_dir.rglob("*")):
        rel = path.relative_to(vm_dir).as_posix()
        if rel == PACKAGE_STEP or rel.startswith("root/") or not path.is_file() or path.is_symlink():
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), start=1):
            if PACKAGE_INSTALL.search(line.split("#", 1)[0]):
                errors.append(f"factory/vm/{rel}:{n}: installs packages; list them in packages.txt instead")
    return errors


def check_units(vm_dir: Path) -> list[str]:
    units = vm_dir / "root" / "etc" / "systemd" / "system"
    errors: list[str] = []
    for path in sorted(units.rglob("*")) if units.is_dir() else []:
        if not path.is_file() or path.is_symlink() or not INSTALL_SECTION.search(path.read_text()):
            continue
        rel = path.relative_to(vm_dir).as_posix()
        if path.parent != units:
            errors.append(f"factory/vm/{rel}: [Install] in a drop-in is ignored by systemctl enable")
        elif "@." in path.name:
            errors.append(f"factory/vm/{rel}: a template's [Install] section is not enabled by provision")
    return errors


def check_allow_list(vm_dir: Path) -> list[str]:
    path = vm_dir / "root" / EGRESS_ALLOW
    if not path.is_file():
        return []
    errors: list[str] = []
    for n, line in enumerate(path.read_text().splitlines(), start=1):
        if line and not (line.startswith("#") or DOMAIN.fullmatch(line)):
            errors.append(f"factory/vm/root/{EGRESS_ALLOW}:{n}: not a domain name, a comment or blank: {line!r}")
    return errors


def check_devcontainer_nix(vm_dir: Path, devcontainer: Path) -> list[str]:
    # Queued question 7 / I-2: the Codespace builds with the same Nix as the VMs.
    pin_file = vm_dir / "nix.version"
    if not pin_file.is_file():
        return ["factory/vm/nix.version is missing"]
    if not devcontainer.is_file():
        return [f"{devcontainer.name} is missing"]
    pinned = pin_file.read_text().strip()
    found = NIX_FEATURE_VERSION.search(devcontainer.read_text())
    if not found:
        return [f"{devcontainer.name}: no version option on the Nix feature; set it to {pinned} (factory/vm/nix.version)"]
    if found.group(1) != pinned:
        return [f"{devcontainer.name}: Nix feature version {found.group(1)!r} differs from factory/vm/nix.version {pinned!r}"]
    return []


def validate(vm_dir: Path, devcontainer: Path | None = None) -> list[str]:
    errors = (check_root(vm_dir) + check_steps(vm_dir) + check_packages(vm_dir) + check_units(vm_dir)
              + check_allow_list(vm_dir))
    if devcontainer is not None:
        errors += check_devcontainer_nix(vm_dir, devcontainer)
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--vm-dir", type=Path, default=DEFAULT_VM_DIR, help="default: factory/vm")
    parser.add_argument("--devcontainer", type=Path, default=DEFAULT_DEVCONTAINER,
                        help="default: .devcontainer/devcontainer.json")
    args = parser.parse_args(argv)
    errors = validate(args.vm_dir, args.devcontainer)
    for error in errors:
        print(f"FAIL {error}")
    if errors:
        print(f"validate_vm_layout: {len(errors)} problem(s); see decision 48 and the lists at the top of this script")
        return 1
    print("validate_vm_layout: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
