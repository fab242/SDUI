#!/usr/bin/env python3
"""Offline, deterministic source package for the sdui-ha Home Assistant app.

Mirrors the file and format rules of the MCP ha_app executor package contract.
Standard library only; never touches the network.
"""
import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ARCHITECTURES = {"amd64", "aarch64"}
CONFIG_KEYS = {"name", "slug", "version", "description", "url", "arch", "startup", "boot",
               "init", "hassio_api", "homeassistant_api", "ports", "options", "schema"}
MAX_ZIP, MAX_FILES, MAX_FILE, MAX_TOTAL = 8 * 2**20, 400, 2 * 2**20, 16 * 2**20
ZIP_DATE = (1980, 1, 1, 0, 0, 0)
PIN = re.compile(r"ghcr\.io/[a-z0-9_./-]+@sha256:[0-9a-f]{64}")
ROOT_FILES = ("config.yaml", "build.yaml", "Dockerfile", "bootstrap.py")


class PackageError(Exception):
    pass


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise PackageError("duplicate key")
        result[key] = value
    return result


def _reject(value):
    raise PackageError("non-finite number")


def strict_json(data: bytes):
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_reject)
    except (ValueError, UnicodeError) as exc:
        raise PackageError("document is not strict JSON") from exc


def normalized_config_digest(config: dict) -> str:
    normalized = {k: v for k, v in config.items() if k != "version"}
    return digest(json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode())


def collect_files(addon: Path) -> dict:
    files = {name: (addon / name).read_bytes() for name in ROOT_FILES}
    for path in sorted((addon / "app").rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        files[path.relative_to(addon).as_posix()] = path.read_bytes()
    return files


def validate(files: dict) -> dict:
    if len(files) > MAX_FILES or sum(map(len, files.values())) > MAX_TOTAL \
            or any(len(v) > MAX_FILE for v in files.values()):
        raise PackageError("limits exceeded")
    for required in ("app/__init__.py", "app/main.py"):
        if required not in files:
            raise PackageError("missing " + required)
    config, build = strict_json(files["config.yaml"]), strict_json(files["build.yaml"])
    if type(config) is not dict or set(config) != CONFIG_KEYS:
        raise PackageError("config keys differ from contract")
    arch = config["arch"]
    if type(arch) is not list or not arch or any(a not in ARCHITECTURES for a in arch):
        raise PackageError("unsupported architecture")
    if type(build) is not dict or set(build) != {"build_from"} or type(build["build_from"]) is not dict \
            or set(build["build_from"]) != set(arch) \
            or not all(type(v) is str and PIN.fullmatch(v) for v in build["build_from"].values()):
        raise PackageError("build.yaml not pinned by digest")
    check_dockerfile(files["Dockerfile"], arch, build["build_from"], PackageError)
    return config


def check_dockerfile(dockerfile: bytes, arch: list, bases: dict, error):
    """Dockerfile pins each base itself (the Supervisor rejects '@' in build.yaml build_from).

    Layout: ARG BUILD_ARCH first, one 'FROM <pin from build.yaml> AS base-<arch>' per
    architecture, then exactly one final 'FROM base-${BUILD_ARCH}'. No BUILD_FROM.
    """
    try:
        text = dockerfile.decode("utf-8")
    except UnicodeError:
        raise error("Dockerfile is not UTF-8")
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
    froms = [line for line in lines if line.upper().startswith("FROM ")]
    expected = ["FROM %s AS base-%s" % (bases[a], a) for a in sorted(arch)] + ["FROM base-${BUILD_ARCH}"]
    if "BUILD_FROM" in text or not lines or lines[0] != "ARG BUILD_ARCH" or sorted(froms[:-1]) != sorted(expected[:-1]) \
            or froms[-1:] != [expected[-1]] or len(froms) != len(arch) + 1:
        raise error("Dockerfile must pin the base images per architecture (ARG BUILD_ARCH, one pinned stage per arch, final FROM base-${BUILD_ARCH})")


def build_zip(files: dict) -> bytes:
    import io
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=ZIP_DATE)
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, files[name])
    data = buffer.getvalue()
    if len(data) > MAX_ZIP:
        raise PackageError("zip too large")
    return data


def package(addon: Path):
    files = collect_files(addon)
    config = validate(files)
    data = build_zip(files)
    report = {"version": config["version"], "zip_sha256": digest(data), "files": len(files),
              "config_digest": normalized_config_digest(config),
              "build_digest": digest(files["build.yaml"]),
              "dockerfile_digest": digest(files["Dockerfile"])}
    return data, report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--addon", type=Path, default=Path(__file__).resolve().parents[1] / "home-assistant-addon")
    parser.add_argument("--output", type=Path, help="write the ZIP here (omit for check-only)")
    args = parser.parse_args(argv)
    try:
        data, report = package(args.addon)
    except (PackageError, OSError) as exc:
        print("error:", exc, file=sys.stderr)
        return 1
    if args.output:
        args.output.write_bytes(data)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
