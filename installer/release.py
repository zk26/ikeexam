# -*- coding: utf-8 -*-
"""Bump the package version and build both Windows installers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "installer"
VERSION_RE = re.compile(r"(__version__\s*=\s*['\"])(\d+\.\d+\.\d+)(['\"])")
ISS_VERSION_RE = re.compile(r'(#define\s+MyAppVersion\s+")(\d+\.\d+\.\d+)(")')
ASSETS = (
    ("iKeExam考试中心", INSTALLER / "ikeexam-setup.exe"),
    ("iKeExam", INSTALLER / "ikeexam-teacher-setup.exe"),
)


def parse_version(value):
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", value)
    if not match:
        raise ValueError(f"Invalid version: {value}")
    return tuple(int(part) for part in match.groups())


def next_version(current, part):
    major, minor, patch = parse_version(current)
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def replace_version(path, pattern, version):
    text = path.read_text(encoding="utf-8")
    updated, count = pattern.subn(lambda match: f"{match.group(1)}{version}{match.group(3)}", text)
    if count != 1:
        raise RuntimeError(f"Expected one version definition in {path}, found {count}")
    path.write_text(updated, encoding="utf-8", newline="\n")


def find_iscc():
    candidates = []
    if os.environ.get("ISCC_PATH"):
        candidates.append(Path(os.environ["ISCC_PATH"]))
    found = shutil.which("ISCC.exe")
    if found:
        candidates.append(Path(found))
    for base in (
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6",
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6",
        Path(os.environ.get("ProgramFiles", "")) / "Inno Setup 6",
    ):
        candidates.append(base / "ISCC.exe")
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise RuntimeError("ISCC.exe not found. Install Inno Setup 6 or set ISCC_PATH.")


def build_installers():
    python = Path(os.environ.get("PYTHON") or sys.executable).resolve()
    if not python.is_file():
        raise RuntimeError(f"Build Python not found: {python}")
    env = os.environ.copy()
    env["ISCC_PATH"] = find_iscc()
    env["PATH"] = os.pathsep.join((str(python.parent), env.get("PATH", "")))
    shell = env.get("COMSPEC") or "cmd.exe"
    for script in ("build_setup.bat", "build_teacher.bat"):
        print(f"\n=== Building {script} ===", flush=True)
        result = subprocess.run(
            [shell, "/d", "/c", str(INSTALLER / script)],
            cwd=INSTALLER,
            env=env,
            stdin=subprocess.DEVNULL,
        )
        if result.returncode:
            raise RuntimeError(f"{script} failed with exit code {result.returncode}")


def asset_records():
    records = []
    for name, path in ASSETS:
        if not path.is_file():
            raise RuntimeError(f"Installer was not produced: {path}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        records.append({
            "name": name,
            "path": path.relative_to(ROOT).as_posix(),
            "size": path.stat().st_size,
            "sha256": digest,
        })
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bump", choices=("patch", "minor", "major"), default="patch")
    parser.add_argument("--version", help="Set an explicit semantic version instead of bumping")
    parser.add_argument("--skip-build", action="store_true", help="Only synchronize version numbers")
    args = parser.parse_args()

    package = ROOT / "src" / "ikeexam" / "__init__.py"
    match = VERSION_RE.search(package.read_text(encoding="utf-8"))
    if not match:
        raise RuntimeError(f"Package version not found in {package}")
    current = match.group(2)
    version = args.version or next_version(current, args.bump)
    parse_version(version)

    replace_version(package, VERSION_RE, version)
    for filename in ("ikeexam_student.iss", "ikeexam_teacher.iss"):
        replace_version(INSTALLER / filename, ISS_VERSION_RE, version)
    print(f"Version synchronized: {current} -> {version}")

    if not args.skip_build:
        build_installers()
        records = asset_records()
        output = INSTALLER / "release-assets.json"
        output.write_text(json.dumps({"version": version, "assets": records},
                                     ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8", newline="\n")
        for record in records:
            print(f"{record['name']}: {record['size']} bytes")
            print(f"  SHA256 {record['sha256']}")
        print(f"Asset metadata: {output}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
