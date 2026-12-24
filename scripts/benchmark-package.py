"""Measure serial loopback traffic in a fresh synthetic, non-production catalog."""
import json
import os
from pathlib import Path
import secrets
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request

def summary(samples):
    ordered = sorted(samples)
    return {"n": len(samples), "p50_ms": round(statistics.median(samples), 2),
            "p95_ms": round(ordered[(95 * len(samples) + 99) // 100 - 1], 2),
            "max_ms": round(max(samples), 2)}

def main():
    jar = Path(sys.argv[1]).resolve(strict=True)
    token = secrets.token_urlsafe(40)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    base = f"http://127.0.0.1:{port}/api/flags"
    def call(method, path, data=None, admin=False):
        headers = {"Content-Type": "application/json"}
        if admin:
            headers["X-Admin-Token"] = token
        req = urllib.request.Request(base + path, method=method, headers=headers,
                                     data=None if data is None else json.dumps(data).encode())
        before = time.perf_counter()
        with urllib.request.urlopen(req, timeout=10) as response:
            assert response.status == 200
            body = json.load(response)
        return body, (time.perf_counter() - before) * 1000
    with tempfile.TemporaryDirectory() as work, open(Path(work) / "server.log", "wb") as log:
        started = time.perf_counter()
        env = {**os.environ, "FEATURE_FLAGS_ADMIN_TOKEN": token}
        server = subprocess.Popen(["java", "-Xms128m", "-Xmx512m", "-jar", str(jar),
                                   "--server.address=127.0.0.1", f"--server.port={port}"],
                                  cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(120):
                if server.poll() is not None:
                    raise RuntimeError("benchmark service terminated")
                try:
                    call("GET", "/fixture")
                    break
                except OSError:
                    time.sleep(0.25)
            else:
                raise RuntimeError("benchmark service failed to start")
            print("startup_ms", round((time.perf_counter() - started) * 1000, 2))
            previous = 0
            for size in (100, 1000, 10000):
                writes = []
                for offset in range(previous, size, 100):
                    batch = {f"flag{i:05}": True for i in range(offset, offset + 100)}
                    actual, elapsed = call("POST", "/bulk", batch, True)
                    assert actual == batch
                    writes.append(elapsed)
                previous = size
                # The 50% configuration exercises the hashing rather than its 100% shortcut.
                for i in range(100):
                    call("PUT", f"/flag{i:05}/rollout", {"percentage": 50}, True)
                names = [f"flag{i:05}" for i in range(100)]
                matrix = {"names": names, "subjects": [f"synthetic{i}" for i in range(10)]}
                samples = {key: [] for key in ("read", "list", "matrix", "snapshot_page")}
                # Separate three warmup iterations from recorded samples.
                for i in range(33):
                    row, read_ms = call("GET", "/flag00000")
                    listed, list_ms = call("GET", "", admin=True)
                    evaluated, matrix_ms = call("POST", "/evaluate/matrix", matrix)
                    snapshot, snapshot_ms = call("GET", "/snapshot/page", admin=True)
                    assert row == {"name": "flag00000", "enabled": True}
                    assert len(listed) == size and all(listed.values())
                    assert set(evaluated) == set(matrix["subjects"])
                    assert all(set(row) == set(names) for row in evaluated.values())
                    assert len(snapshot["flags"]) == min(500, size)
                    if i >= 3:
                        for key, value in zip(samples, (read_ms, list_ms, matrix_ms, snapshot_ms)):
                            samples[key].append(value)
                report = {"flags": size, "bulk_100": summary(writes),
                          **{key: summary(value) for key, value in samples.items()}}
                print(json.dumps(report, sort_keys=True))
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()

if __name__ == "__main__":
    main()
