"""Exercise the local executable JAR from an isolated working directory."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error
import zipfile

jar = Path(sys.argv[1]).resolve()
with zipfile.ZipFile(jar) as archive:
    assert archive.testzip() is None
    assert "BOOT-INF/classes/META-INF/LICENSE" in archive.namelist()
    assert any(name.startswith("BOOT-INF/lib/") for name in archive.namelist())

token = secrets.token_urlsafe(40)
base = "http://127.0.0.1:18080/api/flags"

def call(method, path, body=None, admin=False):
    headers = {"Content-Type": "application/json"}
    if admin:
        headers["X-Admin-Token"] = token
    request = urllib.request.Request(base + path, method=method, headers=headers,
                                     data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()

with tempfile.TemporaryDirectory() as work:
    def start(log):
        server = subprocess.Popen(["java", "-jar", str(jar), "--server.address=127.0.0.1",
                                   "--server.port=18080"], cwd=work, env={
            **os.environ, "FEATURE_FLAGS_ADMIN_TOKEN": token}, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(80):
                if server.poll() is not None:
                    raise RuntimeError("Packaged service terminated during startup")
                try:
                    if call("GET", "/fixture")[0] == 200:
                        return server
                except OSError:
                    pass
                time.sleep(0.25)
            raise RuntimeError("Packaged service did not start")
        except BaseException:
            stop(server)
            raise

    def stop(server):
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()

    with open(Path(work) / "server.log", "wb") as log:
        server = start(log)
        try:
            assert call("GET", "/snapshot")[0] == 401
            assert call("PUT", "/fixture", {"enabled": True}, True)[0] == 200
            assert call("PUT", "/fixture/rollout", {"percentage": 25}, True)[0] == 200
            status, data = call("GET", "/snapshot", admin=True)
            assert status == 200
            snapshot = json.loads(data)
            assert snapshot["flags"]["fixture"] == {"enabled": True, "rolloutPercentage": 25}
        finally:
            stop(server)
        server = start(log)
        try:
            assert json.loads(call("GET", "/fixture")[1])["enabled"] is False
            assert call("POST", "/snapshot/import", snapshot, True)[0] == 200
            assert json.loads(call("GET", "/snapshot", admin=True)[1]) == snapshot
        finally:
            stop(server)
        assert token.encode() not in (Path(work) / "server.log").read_bytes()
print("Executable JAR: auth, update, rollout, snapshot, restart, restore and log privacy passed.")
