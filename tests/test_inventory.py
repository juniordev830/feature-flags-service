import importlib.util
import io
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location("inventory", Path(__file__).resolve().parents[1] / "scripts/inventory-runtime.py")
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


def jar(entries):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for name, value in entries:
            z.writestr(name, value)
    return stream.getvalue()


class RuntimeInventoryTests(unittest.TestCase):
    def test_actual_nested_notices_and_missing_are_separate(self):
        entries = [
            ("BOOT-INF/lib/a-1.jar", jar([("META-INF/LICENSE", b"license a"),
                                        ("META-INF/NOTICE.txt", b"notice a"),
                                        ("META-INF/FastDoubleParser-ThirdParty-LICENSE", b"prefixed license"),
                                        ("META-INF/Schubfach-LICENSE", b"schubfach license"),
                                        ("org/example/License.class", b"not a license document"),
                                        ("META-INF/maven/com.demo/a/pom.properties", "groupId=com.demo\nartifactId=a\nversion=1\n"),
                                        ("private.txt", b"never copy")])),
            ("BOOT-INF/lib/b-1.jar", jar([("other.txt", b"never copy")]))
        ]
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "service.jar"
            path.write_bytes(jar(entries))
            result, notices = inventory.inspect(path)
            self.assertEqual(len(result), 2)
            self.assertEqual(result[0]["coordinates"], ["com.demo:a:1"])
            self.assertEqual(result[0]["license_status"], "license-text-present")
            self.assertEqual(result[1]["license_status"], "review-required")
            self.assertEqual(notices, {"a-1.jar/META-INF/LICENSE": b"license a",
                                      "a-1.jar/META-INF/NOTICE.txt": b"notice a",
                                      "a-1.jar/META-INF/FastDoubleParser-ThirdParty-LICENSE": b"prefixed license",
                                      "a-1.jar/META-INF/Schubfach-LICENSE": b"schubfach license"})

    def test_rejects_unsafe_nested_member_and_nonjar(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "service.jar"
            for payload in (b"not zip", jar([("../LICENSE", b"bad")])):
                path.write_bytes(jar([("BOOT-INF/lib/a.jar", payload)]))
                with self.assertRaises((ValueError, zipfile.BadZipFile)):
                    inventory.inspect(path)

    def test_runtime_security_versions(self):
        expected = ["tomcat-embed-core-11.0.30.jar",
                    "tomcat-embed-el-11.0.30.jar",
                    "tomcat-embed-websocket-11.0.30.jar",
                    "snakeyaml-2.7.jar"]
        records = [{"jar": name} for name in expected]
        inventory.assert_security_versions(records)
        for old in ["tomcat-embed-core-11.0.27.jar", "snakeyaml-2.5.jar"]:
            with self.assertRaises(ValueError):
                inventory.assert_security_versions(records + [{"jar": old}])
        with self.assertRaises(ValueError):
            inventory.assert_security_versions(records[:-1])

    def test_supplements_are_version_specific_and_do_not_clear_review(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            path = root / "service.jar"
            payload = jar([("other.txt", b"no embedded license")])
            path.write_bytes(jar([
                ("BOOT-INF/lib/jspecify-1.0.1.jar", payload),
                ("BOOT-INF/lib/jspecify-1.0.2.jar", payload),
                ("BOOT-INF/lib/snakeyaml-2.7.jar", payload),
                ("BOOT-INF/lib/logback-core-1.5.38.jar", payload),
                ("BOOT-INF/lib/logback-classic-1.5.38.jar", payload),
            ]))
            output = root / "one.zip"
            # A same-named counterfeit must not receive a reviewed supplement.
            rejected = inventory.package(path, root / "untrusted.zip")
            self.assertTrue(all("supplemental_notices" not in record for record in rejected["runtime"]))
            digest = hashlib.sha256(payload).hexdigest()
            synthetic_lock = {"runtime": {name: digest for name in inventory.SUPPLEMENTS}}
            with patch.object(inventory, "runtime_lock", return_value=synthetic_lock):
                manifest = inventory.package(path, output)
            records = {record["jar"]: record for record in manifest["runtime"]}
            self.assertTrue(all(record["license_status"] == "review-required"
                                for record in records.values()))
            self.assertEqual(len(records["jspecify-1.0.1.jar"]["supplemental_notices"]), 2)
            self.assertNotIn("supplemental_notices", records["jspecify-1.0.2.jar"])
            self.assertEqual(len(records["snakeyaml-2.7.jar"]["supplemental_notices"]), 2)
            self.assertEqual(len(records["logback-core-1.5.38.jar"]["supplemental_notices"]), 3)
            self.assertEqual(len(records["logback-classic-1.5.38.jar"]["supplemental_notices"]), 3)
            with zipfile.ZipFile(output) as archive:
                self.assertIn("upstream/SOURCES.md", archive.namelist())
                for record in records.values():
                    for name in record.get("supplemental_notices", []):
                        self.assertIn(name, archive.namelist())
                        self.assertIn(name, archive.read("SHA256SUMS").decode())

    def test_exact_runtime_lock_rejects_any_artifact_drift(self):
        baseline = inventory.runtime_lock()["runtime"]
        records = [{"jar": name, "sha256": digest} for name, digest in baseline.items()]
        self.assertEqual(len(records), 34)
        inventory.assert_runtime_lock(records)
        for candidate in (records[:-1], records + [{"jar": "extra.jar", "sha256": "0"*64}],
                          [dict(records[0], sha256="0"*64)] + records[1:], records + records[:1]):
            with self.subTest(length=len(candidate)):
                with self.assertRaises(ValueError):
                    inventory.assert_runtime_lock(candidate)

    def test_source_requires_exact_identity_and_checked_runtime(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            source = root / "source.tar"
            source.write_bytes(b"synthetic source bytes")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                inventory.logback_source(source)
            with patch.object(inventory, "LOGBACK_SOURCE_SHA256", digest):
                self.assertEqual(inventory.logback_source(source), source.read_bytes())
                path = root / "service.jar"
                dependency = jar([("LICENSE", b"synthetic")])
                path.write_bytes(jar([("BOOT-INF/lib/a.jar", dependency)]))
                with self.assertRaises(ValueError):
                    inventory.package(path, root / "no-lock.zip", source=source)
                synthetic = {"runtime": {"a.jar": hashlib.sha256(dependency).hexdigest()}}
                with patch.object(inventory, "runtime_lock", return_value=synthetic):
                    inventory.package(path, root / "checked.zip", check_runtime=True, source=source)
                with zipfile.ZipFile(root / "checked.zip") as result:
                    name = "upstream/logback-1.5.38-source.tar"
                    self.assertEqual(result.read(name), source.read_bytes())
                    self.assertIn(name, result.read("SHA256SUMS").decode())

    def test_outer_loader_identity_includes_classes_service_and_original_notices(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            path = root / "service.jar"
            members = {
                "org/springframework/boot/loader/launch/JarLauncher.class": b"loader",
                "META-INF/services/java.nio.file.spi.FileSystemProvider": b"provider\n",
            }
            user_notice = ("META-INF/LICENSE", b"application license")
            dependencies = ("BOOT-INF/lib/a.jar", jar([("LICENSE", b"dependency")]))
            digest = hashlib.sha256("".join(
                f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                for name, data in sorted(members.items())).encode()).hexdigest()
            with patch.object(inventory, "LOADER_MEMBERS_SHA256", digest):
                path.write_bytes(jar([*members.items(), user_notice, dependencies]))
                actual, notices, upstream = inventory.inspect_outer(path)
                self.assertEqual(actual["members_sha256"], digest)
                self.assertEqual(actual["member_count"], 2)
                self.assertEqual(notices, {"outer/META-INF/LICENSE": b"application license"})
                self.assertEqual(len(upstream), 2)
                with self.assertRaises(ValueError):
                    inventory.package(path, root / "without-lock.zip", check_loader=True)
                for changed in (
                    [("org/springframework/boot/loader/launch/JarLauncher.class", b"malformed"), *list(members.items())[1:]],
                    list(members.items())[:1],
                    [*members.items(), ("org/unexpected/Injected.class", b"unexpected")],
                ):
                    path.write_bytes(jar([*changed, user_notice, dependencies]))
                    with self.assertRaises(ValueError):
                        inventory.inspect_outer(path)

    def test_jakarta_source_requires_exact_identity_and_runtime_lock(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            source = root / "jakarta-source.tar"
            source.write_bytes(b"synthetic source bytes")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                inventory.jakarta_source(source)
            with patch.object(inventory, "JAKARTA_SOURCE_SHA256", digest):
                self.assertEqual(inventory.jakarta_source(source), source.read_bytes())
                path = root / "service.jar"
                dependency = jar([("LICENSE", b"synthetic")])
                path.write_bytes(jar([("BOOT-INF/lib/a.jar", dependency)]))
                with self.assertRaises(ValueError):
                    inventory.package(path, root / "no-lock.zip", jakarta=source)
                synthetic = {"runtime": {"a.jar": hashlib.sha256(dependency).hexdigest()}}
                with patch.object(inventory, "runtime_lock", return_value=synthetic):
                    inventory.package(path, root / "checked.zip", check_runtime=True, jakarta=source)
                with zipfile.ZipFile(root / "checked.zip") as result:
                    name = "upstream/jakarta.annotation-api-3.0.0-source.tar"
                    self.assertEqual(result.read(name), source.read_bytes())
                    self.assertIn(name, result.read("SHA256SUMS").decode())

    def test_checked_tomcat_schema_sources_are_exact_not_executable(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            path = root / "service.jar"
            name = "tomcat-embed-core-11.0.30.jar"
            schema = "jakarta/servlet/resources/javaee_5.xsd"
            data = b"<!-- editable schema and copyright -->"
            dependency = jar([(schema, data), ("META-INF/LICENSE", b"license"),
                              ("jakarta/servlet/resources/Fake.class", b"not source")])
            path.write_bytes(jar([("BOOT-INF/lib/" + name, dependency)]))
            synthetic = {"runtime": {name: hashlib.sha256(dependency).hexdigest()}}
            with patch.object(inventory, "runtime_lock", return_value=synthetic):
                manifest = inventory.package(path, root / "exact.zip", check_runtime=True)
            archived = "upstream/" + name + "/" + schema
            self.assertEqual(manifest["runtime"][0]["source_files"], [archived])
            with zipfile.ZipFile(root / "exact.zip") as result:
                self.assertEqual(result.read(archived), data)
                self.assertIn(archived, result.read("SHA256SUMS").decode())
                self.assertFalse(any(member.endswith(".class") for member in result.namelist()))
            with patch.object(inventory, "runtime_lock", return_value=synthetic):
                manifest = inventory.package(path, root / "unlocked.zip")
                self.assertNotIn("source_files", manifest["runtime"][0])

    def test_output_deterministic_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            path = root / "service.jar"
            path.write_bytes(jar([("BOOT-INF/lib/a.jar", jar([("LICENSE", b"a")]))]))
            first, second = root / "one.zip", root / "two.zip"
            inventory.package(path, first)
            inventory.package(path, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with self.assertRaises(FileExistsError):
                inventory.package(path, first)
            with zipfile.ZipFile(first) as z:
                self.assertIsNone(z.testzip())
                self.assertIn("runtime.json", z.namelist())
                self.assertEqual(z.read("notices/a.jar/LICENSE"), b"a")


if __name__ == "__main__":
    unittest.main()
