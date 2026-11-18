"""Offline checks for tools/build_package.py (executor package contract)."""
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_package as bp  # noqa: E402

ADDON = ROOT / "home-assistant-addon"


class PackageTests(unittest.TestCase):
    def test_deterministic_zip(self):
        first, report1 = bp.package(ADDON)
        second, report2 = bp.package(ADDON)
        self.assertEqual(first, second)
        self.assertEqual(report1, report2)

    def test_file_list_only_contract_files(self):
        names = set(bp.collect_files(ADDON))
        self.assertTrue({"config.yaml", "build.yaml", "Dockerfile", "bootstrap.py", "app/main.py"} <= names)
        for name in names:
            self.assertTrue(name in bp.ROOT_FILES or (name.startswith("app/") and name.endswith(".py")), name)
            self.assertNotIn("__pycache__", name)

    def test_config_is_strict_json_with_exact_keys_and_arch(self):
        config = bp.strict_json((ADDON / "config.yaml").read_bytes())
        self.assertEqual(set(config), bp.CONFIG_KEYS)
        self.assertEqual(sorted(config["arch"]), ["aarch64", "amd64"])

    def test_build_yaml_pinned_for_every_arch(self):
        config = bp.strict_json((ADDON / "config.yaml").read_bytes())
        build = bp.strict_json((ADDON / "build.yaml").read_bytes())
        self.assertEqual(set(build["build_from"]), set(config["arch"]))
        for value in build["build_from"].values():
            self.assertRegex(value, bp.PIN)

    def test_duplicate_keys_and_nonfinite_rejected(self):
        with self.assertRaises(bp.PackageError):
            bp.strict_json(b'{"a": 1, "a": 2}')
        with self.assertRaises(bp.PackageError):
            bp.strict_json(b'{"a": NaN}')

    def test_validate_rejects_unpinned_or_armv7(self):
        files = bp.collect_files(ADDON)
        bad = dict(files, **{"build.yaml": json.dumps({"build_from": {"aarch64": "x:1", "amd64": "y:2"}}).encode()})
        with self.assertRaises(bp.PackageError):
            bp.validate(bad)
        config = json.loads(files["config.yaml"])
        config["arch"] = ["aarch64", "amd64", "armv7"]
        with self.assertRaises(bp.PackageError):
            bp.validate(dict(files, **{"config.yaml": json.dumps(config).encode()}))

    def test_dockerfile_pins_each_arch_like_build_yaml(self):
        files = bp.collect_files(ADDON)
        text = files["Dockerfile"].decode()
        build = bp.strict_json(files["build.yaml"])["build_from"]
        self.assertTrue(text.startswith("ARG BUILD_ARCH\n"))
        self.assertNotIn("BUILD_FROM", text)
        for arch, pin in build.items():
            self.assertIn("FROM %s AS base-%s\n" % (pin, arch), text)
        self.assertEqual(text.count("\nFROM "), 3)
        self.assertIn("\nFROM base-${BUILD_ARCH}\n", text)

    def test_validate_rejects_bad_dockerfiles(self):
        files = bp.collect_files(ADDON)
        good = files["Dockerfile"].decode()
        build = bp.strict_json(files["build.yaml"])["build_from"]
        other = "ghcr.io/home-assistant/aarch64-base-python@sha256:" + "0" * 64
        bad = {
            "plain python": "FROM python:3.12-alpine\n",
            "old BUILD_FROM layout": "ARG BUILD_FROM\nFROM ${BUILD_FROM}\n",
            "pin drift": good.replace(build["aarch64"], other),
            "missing arch stage": good.replace("FROM %s AS base-amd64\n" % build["amd64"], ""),
            "no ARG first": good.replace("ARG BUILD_ARCH\n", "", 1),
            "extra stage": good.replace("FROM base-${BUILD_ARCH}", "FROM python:3.12-alpine AS extra\nFROM base-${BUILD_ARCH}"),
            "BUILD_FROM mentioned": good + "ARG BUILD_FROM\n",
            "final stage not selecting arch": good.replace("FROM base-${BUILD_ARCH}", "FROM base-aarch64"),
            "not utf8": good.encode() + b"\xff",
        }
        for name, text in bad.items():
            data = text if isinstance(text, bytes) else text.encode()
            with self.subTest(name), self.assertRaises(bp.PackageError):
                bp.validate(dict(files, Dockerfile=data))

    def test_zip_entries_safe_and_within_limits(self):
        data, _ = bp.package(ADDON)
        self.assertLessEqual(len(data), bp.MAX_ZIP)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p.zip"
            path.write_bytes(data)
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                self.assertLessEqual(len(infos), bp.MAX_FILES)
                for info in infos:
                    self.assertEqual(info.date_time, bp.ZIP_DATE)
                    self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
                    self.assertFalse(info.is_dir())
                    self.assertLessEqual(info.file_size, bp.MAX_FILE)
                    self.assertEqual(info.external_attr >> 16, 0o100644)

    def test_report_digests_have_expected_shape(self):
        _, report = bp.package(ADDON)
        for key in ("zip_sha256", "config_digest", "build_digest", "dockerfile_digest"):
            self.assertRegex(report[key], r"sha256:[0-9a-f]{64}$")
        self.assertEqual(report["version"], "1.0.15")

    def test_cli_check_only_writes_nothing(self):
        self.assertEqual(bp.main(["--addon", str(ADDON)]), 0)
        self.assertEqual(bp.main(["--addon", str(ADDON / "nonexistent")]), 1)


if __name__ == "__main__":
    unittest.main()
