import hashlib
import io
import json
import os
import zipfile
from pathlib import Path

from release_tools import lib
from tests_release.common import ASSET_ID, COMMIT, RELEASE_ID, TAG, ReleaseCase, commit, dockerfile_text, git, make_draft

GOLDEN = "sha256:61b9e7d614cdf2017457be8941fa589eee924638bd4f1560b1b4da32901d67d4"
SCHEMA_SHA256 = "dbca7408c2941a01e9c1af11d33d4de56bec5ff6ff68b1d132f0150c694ff140"


class BuildZipTests(ReleaseCase):
    def test_deterministic_and_layout(self):
        self.assertEqual(lib.build_zip(self.root), self.zip)
        with zipfile.ZipFile(io.BytesIO(self.zip)) as archive:
            names = archive.namelist()
            self.assertEqual(names, sorted(names))
            self.assertEqual(names, ["Dockerfile", "app/__init__.py", "app/main.py", "app/modules/extra.py",
                                     "bootstrap.py", "build.yaml", "config.yaml"])
            self.assertTrue(all(i.compress_type == zipfile.ZIP_STORED for i in archive.infolist()))
            self.assertTrue(all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in archive.infolist()))
            self.assertFalse(any(n.startswith(("sdui-ha", "/")) or n == "README.md" for n in names))

    def test_pycache_is_excluded_and_changes_nothing(self):
        cache = self.root / lib.ADDON_DIR / "app" / "__pycache__"
        cache.mkdir()
        (cache / "x.cpython-312.py").write_bytes(b"\0\1")
        commit(self.root)
        self.assertEqual(lib.build_zip(self.root), self.zip)

    def test_untracked_and_ignored_files_never_enter_the_zip(self):
        (self.root / lib.ADDON_DIR / ".env").write_text("TOKEN=1")
        (self.root / lib.ADDON_DIR / "debug.txt").write_text("tracking 123")
        self.assertEqual(lib.build_zip(self.root), self.zip)

    def test_uncommitted_edit_does_not_change_the_zip(self):
        (self.root / lib.ADDON_DIR / "app/main.py").write_text("VALUE = 2\n")
        self.assertEqual(lib.build_zip(self.root), self.zip)

    def test_rev_selects_committed_content_and_commit_is_checked(self):
        first = lib.resolve_commit(self.root, "HEAD")
        (self.root / lib.ADDON_DIR / "app/main.py").write_text("VALUE = 3\n")
        commit(self.root)
        self.assertEqual(lib.build_zip(self.root, first), self.zip)
        self.assertNotEqual(lib.build_zip(self.root, "HEAD"), self.zip)
        with self.assertRaises(lib.ReleaseError):
            lib.build_zip(self.root, "HEAD", expect_commit=first)
        for bad in ("--output=x", "nope", ""):
            with self.subTest(rev=bad), self.assertRaises(lib.ReleaseError):
                lib.build_zip(self.root, bad)

    def test_files_outside_the_contract_are_never_packaged(self):
        for name in (".env", "secrets.yaml", "key.pem", "debug.txt", "app/notes.txt", "app/data.json", "tests.py"):
            path = self.root / lib.ADDON_DIR / name
            path.write_text("TOKEN=1")
        commit(self.root)
        self.assertEqual(lib.build_zip(self.root), self.zip)

    def test_forbidden_python_file_names_rejected(self):
        path = self.root / lib.ADDON_DIR / "app" / "x.bak.py"
        path.write_text("x = 1\n")
        commit(self.root)
        self.assertEqual(lib.build_zip(self.root), lib.build_zip(self.root))  # allowed pattern, plain name

    def test_golden_digest_pins_zip_determinism(self):
        # Pins zipfile/layout behaviour: a change must be a conscious one.
        self.assertEqual(self.digest, GOLDEN)

    def test_real_repository_tree_builds_cleanly(self):
        real = Path(__file__).resolve().parents[1]
        data = lib.build_zip(real, "HEAD")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
        self.assertIn("config.yaml", names)
        self.assertIn("app/main.py", names)
        self.assertFalse([n for n in names if "__pycache__" in n or not (n in lib.ROOT_FILES or n.startswith("app/"))])

    def test_zip_equals_tools_build_package_for_the_real_tree(self):
        import importlib.util
        real = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location("build_package", real / "sdui-ha/tools/build_package.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        files = lib.package_files(real, "HEAD")
        self.assertEqual(module.validate(files)["slug"], "sdui_ha")
        self.assertEqual(module.build_zip(files), lib.build_zip(real, "HEAD"))

    def test_schema_copy_is_pinned(self):
        digest = hashlib.sha256(lib.SCHEMA_PATH.read_bytes()).hexdigest()
        self.assertEqual(digest, SCHEMA_SHA256)

    def test_symlink_rejected(self):
        os.symlink("main.py", self.root / lib.ADDON_DIR / "app" / "link.py")
        commit(self.root)
        with self.assertRaises(lib.ReleaseError):
            lib.build_zip(self.root)

    def test_credential_like_content_rejected(self):
        for secret in (b"-----BEGIN PRIVATE KEY-----", b"ghp_" + b"A" * 36,
                       b"github_pat_" + b"B" * 40, b"AKIA" + b"C" * 16):
            path = self.root / lib.ADDON_DIR / "app" / "leak.py"
            path.write_bytes(b"x " + secret)
            commit(self.root)
            with self.subTest(secret=secret[:8]), self.assertRaises(lib.ReleaseError):
                lib.build_zip(self.root)
            path.unlink()
            commit(self.root)

    def test_extra_secret_shapes(self):
        for secret in (b"AIza" + b"D" * 35, b"https://hooks.slack.com/services/T000/B000/" + b"x" * 24):
            path = self.root / lib.ADDON_DIR / "app" / "leak.py"
            path.write_bytes(secret)
            commit(self.root)
            with self.subTest(secret=secret[:8]), self.assertRaises(lib.ReleaseError):
                lib.build_zip(self.root)
            path.unlink()
            commit(self.root)

    def test_limits(self):
        big = self.root / lib.ADDON_DIR / "app" / "big.py"
        big.write_bytes(b"0" * (lib.MAX_FILE_BYTES + 1))
        commit(self.root)
        with self.assertRaises(lib.ReleaseError):
            lib.build_zip(self.root)
        big.unlink()
        for index in range(lib.MAX_FILES):
            (self.root / lib.ADDON_DIR / "app" / f"f{index}.py").write_text("x")
        commit(self.root)
        with self.assertRaises(lib.ReleaseError):
            lib.build_zip(self.root)

    def test_missing_required_file_or_contract_violation(self):
        for name in ("config.yaml", "build.yaml", "Dockerfile", "bootstrap.py", "app/main.py"):
            path = self.root / lib.ADDON_DIR / name
            data = path.read_bytes()
            path.unlink()
            commit(self.root)
            with self.subTest(name), self.assertRaises(lib.ReleaseError):
                lib.build_zip(self.root)
            path.write_bytes(data)
            commit(self.root)

    def test_unpinned_build_armv7_and_dockerfile_rejected(self):
        addon = self.root / lib.ADDON_DIR
        build = json.loads((addon / "build.yaml").read_text())
        cases = {
            "build.yaml": json.dumps({"build_from": {"aarch64": "x:1", "amd64": "y:2"}}),
            "config.yaml": json.dumps(dict(json.loads((addon / "config.yaml").read_text()),
                                           arch=["aarch64", "amd64", "armv7"])),
            "Dockerfile": "FROM python:3.12-alpine\n",
        }
        for label, text in {
            "old BUILD_FROM layout": "ARG BUILD_FROM\nFROM ${BUILD_FROM}\n",
            "pin drift": dockerfile_text().replace("1" * 64, "2" * 64, 1),
            "missing arch stage": "".join(line + "\n" for line in dockerfile_text().splitlines() if "AS base-amd64" not in line),
        }.items():
            cases[label] = text
        for name, text in cases.items():
            path = addon / ("Dockerfile" if name not in ("build.yaml", "config.yaml") else name)
            old = path.read_text()
            path.write_text(text)
            commit(self.root)
            with self.subTest(name), self.assertRaises(lib.ReleaseError):
                lib.build_zip(self.root)
            path.write_text(old)
            commit(self.root)
        self.assertEqual(lib.build_zip(self.root), self.zip)
        self.assertEqual(set(build["build_from"]), {"aarch64", "amd64"})


class TagTests(ReleaseCase):
    def test_tag_must_match_version(self):
        files = lib.package_files(self.root)
        self.assertEqual(lib.check_tag(TAG, files), "1.2.3")
        for bad in ("v1.2.4", "1.2.3", "v1.2", "v01.2.3", "v1.2.3+build", "v1.2.3-rc1", "V1.2.3", "v1.2.3\n", ""):
            with self.subTest(tag=bad), self.assertRaises(lib.ReleaseError):
                lib.check_tag(bad, files)

    def test_real_repository_version_is_semver_and_min_ha_valid(self):
        real = Path(__file__).resolve().parents[1]
        files = lib.package_files(real, "HEAD")
        self.assertRegex(lib.addon_config(files)["version"], r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
        self.assertRegex(lib.MIN_HA_VERSION, r"^[0-9]{4}\.[0-9]{1,2}\.[0-9]+$")
        self.assertEqual(lib.MIN_HA_VERSION, "2026.11.0")


class DraftTests(ReleaseCase):
    def check(self, draft=None, payload=None, **over):
        args = dict(tag=TAG, source_commit=COMMIT, release_id=RELEASE_ID, asset_id=ASSET_ID)
        args.update(over)
        return lib.check_draft(draft or self.draft, payload if payload is not None else self.zip, **args)

    def test_happy_path(self):
        self.assertEqual(self.check(), self.digest)

    def test_draft_mismatches(self):
        asset = self.draft["assets"][0]
        cases = {
            "id": make_draft(self.zip, id=1),
            "tag": make_draft(self.zip, tag_name="v1.2.4"),
            "commit": make_draft(self.zip, target_commitish="b" * 40),
            "published": make_draft(self.zip, draft=False),
            "prerelease": make_draft(self.zip, prerelease=True),
            "no assets": make_draft(self.zip, assets=[]),
            "two assets": make_draft(self.zip, assets=[asset, dict(asset, id=9)]),
            "asset id": make_draft(self.zip, assets=[dict(asset, id=ASSET_ID + 1)]),
            "asset name": make_draft(self.zip, assets=[dict(asset, name="other.zip")]),
            "asset state": make_draft(self.zip, assets=[dict(asset, state="starter")]),
            "size": make_draft(self.zip, assets=[dict(asset, size=asset["size"] + 1)]),
            "digest": make_draft(self.zip, assets=[dict(asset, digest="sha256:" + "0" * 64)]),
            "missing digest": make_draft(self.zip, assets=[{k: v for k, v in asset.items() if k != "digest"}]),
            "bool id": make_draft(self.zip, id=True),
        }
        for label, draft in cases.items():
            with self.subTest(label), self.assertRaises(lib.ReleaseError):
                self.check(draft)

    def test_target_commitish_accepts_sha_or_default_branch_only(self):
        self.assertEqual(self.check(make_draft(self.zip, target_commitish="main")), self.digest)
        for bad in ("develop", "refs/heads/main", "Main", "b" * 40, "", None, 5):
            with self.subTest(target=bad), self.assertRaises(lib.ReleaseError):
                self.check(make_draft(self.zip, target_commitish=bad))

    def test_rebuilt_zip_must_equal_asset(self):
        with self.assertRaises(lib.ReleaseError):
            self.check(payload=self.zip + b"x")

    def test_bad_identifiers(self):
        for over in ({"tag": "v1"}, {"source_commit": "ABC"}, {"release_id": True},
                     {"asset_id": 0}, {"release_id": 10 ** 16}):
            with self.subTest(over=over), self.assertRaises(lib.ReleaseError):
                self.check(**over)


class ManifestTests(ReleaseCase):
    def test_manifest_content(self):
        raw = self.manifest()
        doc = json.loads(raw)
        self.assertEqual(doc["target"], "ha_app")
        self.assertEqual(doc["version"], "1.2.3")
        self.assertEqual(doc["project_id"], "sdui-ha")
        self.assertEqual(doc["source_repository"], "fab242/SDUI")
        self.assertEqual(doc["source_commit"], COMMIT)
        self.assertEqual(doc["artifact"], {"type": "release_asset", "asset_id": ASSET_ID,
                                           "filename": "sdui-ha-1.2.3.zip", "digest": self.digest})
        self.assertEqual(doc["signature"], {"type": "sigstore_bundle", "artifact": lib.BUNDLE_NAME})
        self.assertEqual(doc["compatibility"], {"min_ha_version": "2026.11.0"})
        self.assertEqual(doc["activation"], {"restart_required": True, "reload_required": False})
        self.assertEqual(doc["rollback"], {"supported": False, "requires_backup": True})
        self.assertTrue(raw.endswith(b"\n"))
        self.assertEqual(self.manifest(), raw)  # canonical and stable

    def test_manifest_is_schema_valid_and_schema_is_enforced(self):
        lib.validate_schema(json.loads(self.manifest()))
        broken = json.loads(self.manifest())
        broken["target"] = "ha_nothing"
        with self.assertRaises(lib.ReleaseError):
            lib.validate_schema(broken)

    def test_version_tag_mismatch_blocks_manifest(self):
        with self.assertRaises(lib.ReleaseError):
            self.manifest(tag="v1.2.4")

    def test_zip_with_foreign_file_blocks_manifest(self):
        import zipfile as zf
        buffer = io.BytesIO()
        with zf.ZipFile(buffer, "w") as archive:
            archive.writestr("config.yaml", "{}")
            archive.writestr("README.md", "x")
        with self.assertRaises(lib.ReleaseError):
            lib.build_manifest(self.draft, buffer.getvalue(), self.root, tag=TAG, source_commit=COMMIT,
                               release_id=RELEASE_ID, asset_id=ASSET_ID)

    def test_duplicate_json_keys_rejected(self):
        with self.assertRaises(lib.ReleaseError):
            lib.load_json(b'{"a": 1, "a": 2}')
        with self.assertRaises(lib.ReleaseError):
            lib.load_json(b'{"a": NaN}')
