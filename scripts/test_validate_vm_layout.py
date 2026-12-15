"""Unit tests for scripts/validate_vm_layout.py (decision 48)."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import validate_vm_layout as vvl  # noqa: E402


@pytest.fixture
def vm(tmp_path: Path) -> Path:
    vm_dir = tmp_path / "vm"
    for rel in (
        "root/etc/systemd/system/factory-agent@.service",
        "root/etc/sysusers.d/factory.conf",
        "root/etc/nix/nix.conf",
    ):
        (vm_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (vm_dir / rel).write_text("x\n")
    dropins = vm_dir / "root/etc/systemd/system/factory-agent@.service.d"
    dropins.mkdir()
    (dropins / vvl.PLACEHOLDER).write_text("")
    (vm_dir / "provision.d").mkdir()
    for step in vvl.PROVISION_STEPS:
        (vm_dir / "provision.d" / step).write_text("#!/usr/bin/env bash\n")
    (vm_dir / "provision.d/30-os-layer.sh").write_text("apt-get install -y polkitd\n")
    (vm_dir / "packages.txt").write_text("# why\npolkitd\n")
    return vm_dir


def test_repo_layout_passes() -> None:
    assert vvl.validate(vvl.DEFAULT_VM_DIR, vvl.DEFAULT_DEVCONTAINER) == []


_DEVCONTAINER = """{
    // comment
    "features": {
        "ghcr.io/devcontainers/features/nix:1": {
            "version": "%s",
            "multiUser": false
        },
        "ghcr.io/devcontainers/features/sshd:1": { "version": "latest" }
    }
}
"""


@pytest.mark.parametrize(("feature_version", "ok"), [("2.36.0", True), ("latest", False), ("2.35.1", False)])
def test_devcontainer_nix_matches_pin(vm: Path, feature_version: str, ok: bool) -> None:
    (vm / "nix.version").write_text("2.36.0\n")
    devcontainer = vm.parent / "devcontainer.json"
    devcontainer.write_text(_DEVCONTAINER % feature_version)
    errors = vvl.validate(vm, devcontainer)
    assert (errors == []) if ok else (len(errors) == 1 and "differs from factory/vm/nix.version" in errors[0])


def test_devcontainer_nix_without_version_fails(vm: Path) -> None:
    (vm / "nix.version").write_text("2.36.0\n")
    devcontainer = vm.parent / "devcontainer.json"
    devcontainer.write_text('{"features": {"ghcr.io/devcontainers/features/nix:1": {}, "x": {"version": "2.36.0"}}}')
    errors = vvl.validate(vm, devcontainer)
    assert len(errors) == 1 and "no version option" in errors[0]


def test_minimal_layout_passes(vm: Path) -> None:
    assert vvl.validate(vm) == []


@pytest.mark.parametrize(
    "rel",
    [
        "root/etc/profile.d/x.sh",
        "root/usr/local/bin/tool",
        "root/etc/systemd/system/multi-user.target.wants/x.conf",
        "root/etc/nix/registry.json",
        "root/etc/tmpfiles.d/factory",
        "root/etc/factory/project.env",
        "root/etc/nftables.d/egress.conf",
    ],
)
def test_misplaced_file_fails(vm: Path, rel: str) -> None:
    (vm / rel).parent.mkdir(parents=True, exist_ok=True)
    (vm / rel).write_text("x\n")
    errors = vvl.validate(vm)
    assert len(errors) == 1 and rel in errors[0]


def test_dropin_and_reserved_paths_pass(vm: Path) -> None:
    os.remove(vm / "root/etc/systemd/system/factory-agent@.service.d" / vvl.PLACEHOLDER)
    (vm / "root/etc/systemd/system/factory-agent@.service.d/50-limits.conf").write_text("x\n")
    (vm / "root/etc/nftables.d").mkdir()
    (vm / "root/etc/nftables.d/egress.nft").write_text("x\n")
    assert vvl.validate(vm) == []


def test_executable_fails(vm: Path) -> None:
    os.chmod(vm / "root/etc/nix/nix.conf", 0o755)
    assert any("executable" in e for e in vvl.validate(vm))


def test_symlink_fails(vm: Path) -> None:
    os.symlink("nix.conf", vm / "root/etc/sysusers.d/link.conf")
    assert any("symlink" in e for e in vvl.validate(vm))


def test_placeholder_beside_files_fails(vm: Path) -> None:
    (vm / "root/etc/systemd/system/factory-agent@.service.d/50-limits.conf").write_text("x\n")
    assert any("placeholder" in e for e in vvl.validate(vm))


def test_extra_and_missing_steps_fail(vm: Path) -> None:
    (vm / "provision.d/60-extra.sh").write_text("")
    os.remove(vm / "provision.d/50-spec-kit.sh")
    errors = vvl.validate(vm)
    assert any("60-extra.sh" in e for e in errors) and any("50-spec-kit.sh: missing" in e for e in errors)


@pytest.mark.parametrize("line", ["polkitd # inline", "", "  nftables", "apt-get install curl", "Foo"])
def test_bad_packages_line_fails(vm: Path, line: str) -> None:
    (vm / "packages.txt").write_text(f"# why\n{line}\n")
    assert any("packages.txt:2" in e for e in vvl.validate(vm))


def test_package_install_outside_packages_step_fails(vm: Path) -> None:
    (vm / "provision.d/30-repo.sh").write_text("DEBIAN_FRONTEND=noninteractive apt-get install -y -q curl\n")
    assert any("30-repo.sh:1" in e for e in vvl.validate(vm))


def test_missing_root_fails(vm: Path) -> None:
    shutil.rmtree(vm / "root")
    assert any("root is missing" in e for e in vvl.validate(vm))


def test_install_section_only_in_plain_units(vm: Path) -> None:
    units = vm / "root/etc/systemd/system"
    (units / "factory-dns.service").write_text("[Service]\nExecStart=/bin/true\n\n[Install]\nWantedBy=multi-user.target\n")
    assert vvl.validate(vm) == []
    (units / "factory-agent@.service").write_text("[Install]\nWantedBy=multi-user.target\n")
    os.remove(units / "factory-agent@.service.d" / vvl.PLACEHOLDER)
    (units / "factory-agent@.service.d/egress.conf").write_text("[Install]\nWantedBy=multi-user.target\n")
    errors = vvl.validate(vm)
    assert len(errors) == 2
    assert any("template" in e for e in errors) and any("drop-in" in e for e in errors)


def test_allow_list_format(vm: Path) -> None:
    allow = vm / "root" / vvl.EGRESS_ALLOW
    allow.parent.mkdir(parents=True)
    allow.write_text("# Copilot\ngithub.com\n\napi.github.com\n")
    assert vvl.validate(vm) == []
    allow.write_text("# Copilot\nhttps://github.com\n*.githubcopilot.com\nGitHub.com\n")
    assert len([e for e in vvl.validate(vm) if "egress-allow.txt" in e]) == 3
