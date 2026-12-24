"""Extract an inventory and original legal notices from the actual runtime JARs.

Presence of a notice is not proof of redistribution rights.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile
import zipfile

NOTICE = re.compile(r"(?:LICENSE|LICENCE|NOTICE|COPYING|COPYRIGHT|THIRD[-_ ]?PARTY[-_ ]?NOTICES?)(?:[._-].*)?", re.I)
JAR = re.compile(r"[A-Za-z0-9_.+-]+\.jar")
COORDINATE = re.compile(r"[A-Za-z0-9_.+-]+")


def checked_names(archive):
    names = archive.namelist()
    if len(names) != len(set(names)):
        raise ValueError("duplicate ZIP members")
    for name in names:
        parts = PurePosixPath(name)
        if parts.is_absolute() or ".." in parts.parts or "\\" in name or any(ord(c) < 32 for c in name):
            raise ValueError("unsafe ZIP member")
    if archive.testzip() is not None:
        raise ValueError("corrupt ZIP member")
    return names


def coordinates(artifact, names):
    found = set()
    for name in names:
        if not re.fullmatch(r"META-INF/maven/[^/]+/[^/]+/pom\.properties", name):
            continue
        values = {}
        for line in artifact.read(name).decode("latin-1").splitlines():
            key, sep, value = line.partition("=")
            if sep and key in {"groupId", "artifactId", "version"}:
                values[key] = value.strip()
        if all(COORDINATE.fullmatch(values.get(key, "")) for key in ("groupId", "artifactId", "version")):
            found.add(":".join(values[key] for key in ("groupId", "artifactId", "version")))
    return sorted(found)


def inspect(jar):
    result, notices = [], {}
    with zipfile.ZipFile(jar) as outer:
        names = checked_names(outer)
        dependencies = sorted(name for name in names if name.startswith("BOOT-INF/lib/") and not name.endswith("/"))
        if not dependencies:
            raise ValueError("missing runtime dependency JARs")
        for name in dependencies:
            filename = name.removeprefix("BOOT-INF/lib/")
            if not JAR.fullmatch(filename):
                raise ValueError("unexpected runtime dependency path")
            data = outer.read(name)
            with zipfile.ZipFile(io.BytesIO(data)) as artifact:
                members = checked_names(artifact)
                documents = sorted(member for member in members if NOTICE.fullmatch(PurePosixPath(member).name)
                                   and not member.endswith("/"))
                for document in documents:
                    notices[filename + "/" + document] = artifact.read(document)
                has_license = any(re.match(r"(?:LICEN[CS]E|COPYING)", PurePosixPath(document).name, re.I)
                                  and artifact.getinfo(document).file_size > 0 for document in documents)
                result.append({
                    "jar": filename, "sha256": hashlib.sha256(data).hexdigest(),
                    "coordinates": coordinates(artifact, members),
                    "license_status": "license-text-present" if has_license else "review-required",
                    "notices": documents,
                })
    return result, notices


def assert_security_versions(records):
    """Verify the pinned security versions in the final executable artifact."""
    expected = {"tomcat-embed-core-11.0.30.jar", "tomcat-embed-el-11.0.30.jar",
                "tomcat-embed-websocket-11.0.30.jar", "snakeyaml-2.7.jar"}
    actual = {record["jar"] for record in records
              if record["jar"].startswith(("tomcat-embed-", "snakeyaml-"))}
    if actual != expected:
        raise ValueError("unexpected Tomcat/SnakeYAML runtime artifact versions")


def package(jar, destination, check_security=False):
    records, notices = inspect(jar)
    if check_security:
        assert_security_versions(records)
    manifest = {"jar": jar.name, "sha256": hashlib.sha256(jar.read_bytes()).hexdigest(),
                "runtime": records, "note": "Inventory of nested runtime JARs; missing notices/coordinates require review."}
    files = {"runtime.json": (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()}
    files.update({"notices/" + path: data for path, data in notices.items()})
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                                  for name, data in sorted(files.items())).encode()
    fd, temporary = tempfile.mkstemp(prefix=".runtime-inventory-", dir=destination.parent)
    try:
        with os.fdopen(fd, "w+b") as stream:
            with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
                for name, data in sorted(files.items()):
                    entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                    entry.create_system = 3
                    entry.external_attr = 0o100644 << 16
                    archive.writestr(entry, data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, destination)
    finally:
        Path(temporary).unlink()
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check-security-versions", action="store_true")
    args = parser.parse_args()
    manifest = package(args.jar, args.output, args.check_security_versions)
    print(json.dumps(manifest, indent=2, sort_keys=True))
