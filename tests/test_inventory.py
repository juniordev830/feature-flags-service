import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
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
                                      "a-1.jar/META-INF/NOTICE.txt": b"notice a"})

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
                ("BOOT-INF/lib/logback-core-1.5.38.jar", payload),
                ("BOOT-INF/lib/logback-classic-1.5.38.jar", payload),
            ]))
            output = root / "one.zip"
            manifest = inventory.package(path, output)
            records = {record["jar"]: record for record in manifest["runtime"]}
            self.assertTrue(all(record["license_status"] == "review-required"
                                for record in records.values()))
            self.assertEqual(len(records["jspecify-1.0.1.jar"]["supplemental_notices"]), 1)
            self.assertNotIn("supplemental_notices", records["jspecify-1.0.2.jar"])
            self.assertEqual(len(records["logback-core-1.5.38.jar"]["supplemental_notices"]), 2)
            self.assertEqual(len(records["logback-classic-1.5.38.jar"]["supplemental_notices"]), 2)
            with zipfile.ZipFile(output) as archive:
                self.assertIn("upstream/SOURCES.md", archive.namelist())
                for record in records.values():
                    for name in record.get("supplemental_notices", []):
                        self.assertIn(name, archive.namelist())
                        self.assertIn(name, archive.read("SHA256SUMS").decode())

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
