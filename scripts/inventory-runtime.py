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

NOTICE = re.compile(r"(?:.*[._-])?(?:LICENSE|LICENCE|NOTICE|COPYING|COPYRIGHT|THIRD[-_ ]?PARTY[-_ ]?NOTICES?)(?:[._-].*)?", re.I)
JAR = re.compile(r"[A-Za-z0-9_.+-]+\.jar")
COORDINATE = re.compile(r"[A-Za-z0-9_.+-]+")


def is_notice(name):
    basename = PurePosixPath(name).name
    return (not name.endswith("/") and not basename.lower().endswith((".class", ".java", ".jar"))
            and NOTICE.fullmatch(basename) is not None)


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
                documents = sorted(member for member in members if is_notice(member))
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


# Digest of the sorted member-name/content-hash manifest of the loader embedded
# by the official Spring Boot 4.0.10 loader-tools JAR (99 classes + 1 service).
# The application classes and nested runtime JARs have separate identities.
LOADER_MEMBERS_SHA256 = "82a4c80d4e3d52f31dd01a8c9c53aa73f0aa9d45c82f021efb3e8db9faddd7ff"
LOADER_SERVICE = "META-INF/services/java.nio.file.spi.FileSystemProvider"


def inspect_outer(jar):
    docs = Path(__file__).resolve().parents[1] / "docs/runtime-notices"
    with zipfile.ZipFile(jar) as archive:
        names = checked_names(archive)
        members = sorted(name for name in names if (
            name.endswith(".class") and not name.startswith("BOOT-INF/")
        ) or name == LOADER_SERVICE)
        hashed = "".join(f"{hashlib.sha256(archive.read(name)).hexdigest()}  {name}\n"
                         for name in members)
        digest = hashlib.sha256(hashed.encode()).hexdigest()
        if digest != LOADER_MEMBERS_SHA256:
            raise ValueError("outer Spring Boot loader differs from audited artifact members")
        notices = {"outer/" + name: archive.read(name) for name in names
                   if not name.startswith("BOOT-INF/lib/") and not name.endswith("/")
                   and is_notice(name)}
    upstream = {}
    for filename, expected in (
        ("spring-boot-loader-4.0.10-LICENSE.txt", "7200000367e0e8b47822d563a5ddd2dd3a97cc05b32bd7dbcc7b4eeb92b76628"),
        ("spring-boot-loader-4.0.10-NOTICE.txt", "c709247f52c1d4c15dd276c815e5da98f9f0c0052af3343cbcfdb5bd2c177121"),
    ):
        data = (docs / filename).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"loader notice hash mismatch: {filename}")
        upstream["upstream/outer-loader/" + filename] = data
    return {"members_sha256": digest, "member_count": len(members),
            "upstream_notices": sorted(upstream)}, notices, upstream


def assert_security_versions(records):
    """Verify the pinned security versions in the final executable artifact."""
    expected = {"tomcat-embed-core-11.0.30.jar", "tomcat-embed-el-11.0.30.jar",
                "tomcat-embed-websocket-11.0.30.jar", "snakeyaml-2.7.jar"}
    actual = {record["jar"] for record in records
              if record["jar"].startswith(("tomcat-embed-", "snakeyaml-"))}
    if actual != expected:
        raise ValueError("unexpected Tomcat/SnakeYAML runtime artifact versions")


# Independently verified text from exact upstream tags. Keep upstream declarations
# distinct from notices embedded in the artifact; these are not a legal clearance.
SUPPLEMENTS = {
    "jspecify-1.0.1.jar": (
        ("jspecify-1.0.1-LICENSE.txt", "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"),
        ("jspecify-1.0.1-ATTRIBUTION.txt", "fe3e4717831fbb4064457c9046308d8839214e04e9a19e69039fffc5cb16005b"),),
    "snakeyaml-2.7.jar": (
        ("snakeyaml-2.7-LICENSE.txt", "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"),
        ("snakeyaml-2.7-ATTRIBUTION.txt", "5ef046ac02d06d4ef37ad4f4db89b2711c4fe5ee2f96f907a6d978bfb5be7d27"),),
    "logback-classic-1.5.38.jar": (
        ("logback-1.5.38-LICENSE-declaration.txt", "f1eedf4f2cb9e901d6ae549a06d0c20dcde0136d37e38b50adaf51d4673f66d2"),
        ("logback-1.5.38-module-LICENSE.txt", "9224b901579a551596e2a6f0b3488ce833f557bd1c83179858081a0f16a19209"),
        ("epl-2.0.txt", "61616a4066701bc7888ad910de1633dbc55eb4d4d30d930feef55afb9492e33c")),
    "logback-core-1.5.38.jar": (
        ("logback-1.5.38-LICENSE-declaration.txt", "f1eedf4f2cb9e901d6ae549a06d0c20dcde0136d37e38b50adaf51d4673f66d2"),
        ("logback-1.5.38-module-LICENSE.txt", "9224b901579a551596e2a6f0b3488ce833f557bd1c83179858081a0f16a19209"),
        ("epl-2.0.txt", "61616a4066701bc7888ad910de1633dbc55eb4d4d30d930feef55afb9492e33c")),
}


def runtime_lock():
    path = Path(__file__).resolve().parents[1] / "docs/runtime-notices/runtime-lock.json"
    return json.loads(path.read_text(encoding="utf-8"))


def assert_runtime_lock(records):
    expected = runtime_lock()["runtime"]
    actual = {record["jar"]: record["sha256"] for record in records}
    if actual != expected or len(actual) != len(records):
        raise ValueError("runtime inventory differs from audited artifact hashes; review dependencies")


def upstream_supplements(records):
    docs = Path(__file__).resolve().parents[1] / "docs" / "runtime-notices"
    supplements = {}
    locked = runtime_lock()["runtime"]
    for record in records:
        # A matching filename alone does not establish the artifact identity.
        files = (SUPPLEMENTS.get(record["jar"], ())
                 if locked.get(record["jar"]) == record["sha256"] else ())
        paths = []
        for filename, digest in files:
            data = (docs / filename).read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"upstream notice hash mismatch: {filename}")
            member = "upstream/" + record["jar"] + "/" + filename
            supplements[member] = data
            paths.append(member)
        if paths:
            record["supplemental_notices"] = paths
    if supplements:
        supplements["upstream/SOURCES.md"] = (docs / "SOURCES.md").read_bytes()
    return supplements


LOGBACK_SOURCE_SHA256 = "914e491172dc14f0ff4d164b0431f71176477ed0468548f683c7a6b132f20a59"


def logback_source(source):
    # Full git archive of the official v_1.5.38 commit, including build POMs,
    # module source, tests and upstream legal notices. No code is executed.
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != LOGBACK_SOURCE_SHA256:
        raise ValueError("Logback corresponding-source archive differs from verified commit")
    return data


JAKARTA_SOURCE_SHA256 = "009587ef1a9db6c071014e3ac27e28dc415b1d19a3bb025f97d8b84cec0beea4"


def jakarta_source(source):
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != JAKARTA_SOURCE_SHA256:
        raise ValueError("Jakarta Annotation corresponding-source archive differs from verified commit")
    return data


def tomcat_schema_sources(jar, records):
    # Tomcat core embeds the editable XML/DTD schema source, including the
    # CDDL and EPL notices in their headers. Keep source-form copies available
    # without requiring recipients to unpack executable JARs.
    name = "tomcat-embed-core-11.0.30.jar"
    record = next((item for item in records if item["jar"] == name), None)
    if record is None or record["sha256"] != runtime_lock()["runtime"].get(name):
        return {}
    with zipfile.ZipFile(jar) as outer:
        with zipfile.ZipFile(io.BytesIO(outer.read("BOOT-INF/lib/" + name))) as artifact:
            members = checked_names(artifact)
            sources = {"upstream/" + name + "/" + member: artifact.read(member)
                       for member in members if member.startswith("jakarta/servlet/resources/")
                       and member.endswith((".xsd", ".dtd"))}
    if not sources:
        raise ValueError("Tomcat source-form schema files are missing")
    record["source_files"] = sorted(sources)
    return sources


def package(jar, destination, check_security=False, check_runtime=False, source=None,
            jakarta=None, check_loader=False):
    records, notices = inspect(jar)
    if check_security:
        assert_security_versions(records)
    if check_runtime:
        assert_runtime_lock(records)
    if (source is not None or jakarta is not None or check_loader) and not check_runtime:
        raise ValueError("Source and loader verification require the exact runtime lock")
    supplemental = upstream_supplements(records)
    if check_runtime:
        supplemental.update(tomcat_schema_sources(jar, records))
    if source is not None:
        supplemental["upstream/logback-1.5.38-source.tar"] = logback_source(source)
    if jakarta is not None:
        supplemental["upstream/jakarta.annotation-api-3.0.0-source.tar"] = jakarta_source(jakarta)
    outer = None
    if check_loader:
        outer, outer_notices, loader_notices = inspect_outer(jar)
        notices.update(outer_notices)
        supplemental.update(loader_notices)
        supplemental["upstream/SOURCES.md"] = (
            Path(__file__).resolve().parents[1] / "docs/runtime-notices/SOURCES.md").read_bytes()
    manifest = {"jar": jar.name, "sha256": hashlib.sha256(jar.read_bytes()).hexdigest(),
                "runtime": records, "note": "Inventory of nested runtime JARs; loader identity only when requested; missing notices/coordinates require review."}
    if outer is not None:
        manifest["outer_loader"] = outer
    files = {"runtime.json": (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()}
    files.update({"notices/" + path: data for path, data in notices.items()})
    files.update(supplemental)
    if check_runtime:
        files["runtime-lock.json"] = (json.dumps(runtime_lock(), indent=2, sort_keys=True) + "\n").encode()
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
    parser.add_argument("--check-runtime-lock", action="store_true")
    parser.add_argument("--logback-source", type=Path)
    parser.add_argument("--jakarta-source", type=Path)
    parser.add_argument("--check-loader", action="store_true")
    args = parser.parse_args()
    manifest = package(args.jar, args.output, args.check_security_versions, args.check_runtime_lock, args.logback_source,
                       args.jakarta_source, args.check_loader)
    print(json.dumps(manifest, indent=2, sort_keys=True))
