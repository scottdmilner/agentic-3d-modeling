"""Orchestrator-side client: launches a Blender server process and calls tools.

    with BlenderSession() as s:
        s.call("reset")
        s.call("exec_python", code="import bpy; bpy.ops.mesh.primitive_cube_add()")
        print(s.call("scene_summary"))

Timeouts: if a call exceeds its timeout, the Blender process is killed and
restarted (scene state is lost; the caller should restore from a snapshot).
"""

import json
import os
import socket
import subprocess
import time
from pathlib import Path

SERVER_SCRIPT = Path(__file__).resolve().parent / "blender_server" / "server.py"
DEFAULT_BLENDER = os.environ.get("BLENDER", str(Path(__file__).resolve().parent / "bin" / "blender5"))


class ToolError(RuntimeError):
    def __init__(self, method, error):
        self.method, self.error = method, error
        super().__init__(f"{method}: {error.get('type')}: {error.get('message')}")


class SessionCrashed(RuntimeError):
    pass


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class BlenderSession:
    def __init__(self, blender=DEFAULT_BLENDER, default_timeout=120.0, log_path=None):
        self.blender = blender
        self.default_timeout = default_timeout
        self.log_path = log_path
        self.proc = self.sock = self.file = None
        self._next_id = 0

    # lifecycle -----------------------------------------------------------
    def start(self, ready_timeout=60.0):
        self.port = _free_port()
        log = open(self.log_path, "ab") if self.log_path else subprocess.DEVNULL
        self.proc = subprocess.Popen(
            [self.blender, "--background", "--factory-startup",
             "--python", str(SERVER_SCRIPT), "--", "--port", str(self.port)],
            stdout=subprocess.PIPE, stderr=log)
        deadline = time.time() + ready_timeout
        for line in self.proc.stdout:  # wait for the READY line
            if b"BLENDER_SERVER_READY" in line:
                break
            if time.time() > deadline:
                self.kill()
                raise SessionCrashed("Blender server did not become ready")
        else:
            raise SessionCrashed(f"Blender exited early (code {self.proc.poll()})")
        self.sock = socket.create_connection(("127.0.0.1", self.port), timeout=10)
        self.file = self.sock.makefile("rwb")
        return self

    def kill(self):
        for closer in (self.file, self.sock):
            try:
                closer and closer.close()
            except OSError:
                pass
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()
        self.proc = self.sock = self.file = None

    def close(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.call("shutdown", timeout=10)
                self.proc.wait(timeout=10)
            except Exception:
                pass
        self.kill()

    def restart(self):
        self.kill()
        return self.start()

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.close()

    # calls ---------------------------------------------------------------
    def call(self, method, timeout=None, **params):
        if self.proc is None:
            raise SessionCrashed("session not started")
        self._next_id += 1
        req = {"id": self._next_id, "method": method, "params": params}
        self.sock.settimeout(timeout or self.default_timeout)
        try:
            self.file.write((json.dumps(req) + "\n").encode())
            self.file.flush()
            line = self.file.readline()
        except (socket.timeout, OSError) as e:
            self.restart()
            raise SessionCrashed(f"{method} timed out or connection lost ({e}); Blender restarted") from e
        if not line:
            self.restart()
            raise SessionCrashed(f"Blender died during {method}; restarted")
        resp = json.loads(line)
        if not resp["ok"]:
            raise ToolError(method, resp["error"])
        return resp["result"]
