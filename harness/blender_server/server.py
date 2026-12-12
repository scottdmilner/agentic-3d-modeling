"""JSON-RPC server that runs *inside* Blender.

Launch (the client does this for you):
    blender --background --factory-startup --python server.py -- --port 8765

Protocol: newline-delimited JSON over TCP, one request -> one response.
    request:  {"id": 1, "method": "exec_python", "params": {"code": "..."}}
    response: {"id": 1, "ok": true,  "result": {...}}
              {"id": 1, "ok": false, "error": {"type": "...", "message": "...", "traceback": "..."}}

Design notes:
- Single-threaded, blocking accept loop on Blender's main thread. bpy is not
  thread-safe, and background mode has no event loop, so this is the simplest
  correct option.
- One client at a time (the orchestrator owns one Blender process per instance).
- Timeouts are enforced client-side: a stuck bpy call can't be interrupted
  safely, so the client kills and restarts the process instead.
- Tool functions live in tools/ and know nothing about the transport, so the
  same functions can later be exposed over MCP.
"""

import argparse
import json
import os
import socket
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import tools  # noqa: E402  (registry; importing it registers every tool module)


def _parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    return p.parse_args(argv)


def _handle(req):
    rid = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}
    fn = tools.REGISTRY.get(method)
    if fn is None:
        return {"id": rid, "ok": False,
                "error": {"type": "UnknownMethod", "message": f"no tool named {method!r}",
                          "available": sorted(tools.REGISTRY)}}
    try:
        return {"id": rid, "ok": True, "result": fn(**params)}
    except tools.Shutdown:
        raise
    except Exception as e:  # report every tool error back to the caller
        return {"id": rid, "ok": False,
                "error": {"type": type(e).__name__, "message": str(e),
                          "traceback": traceback.format_exc()}}


def _serve_client(conn):
    f = conn.makefile("rwb")
    for line in f:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as e:
            resp = {"id": None, "ok": False, "error": {"type": "BadRequest", "message": str(e)}}
        else:
            try:
                resp = _handle(req)
            except tools.Shutdown:
                f.write((json.dumps({"id": req.get("id"), "ok": True, "result": "bye"}) + "\n").encode())
                f.flush()
                return True
        f.write((json.dumps(resp, default=str) + "\n").encode())
        f.flush()
    return False


def main():
    args = _parse_args()
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(1)
    # The client waits for this exact line on stdout before connecting.
    print(f"BLENDER_SERVER_READY {args.host}:{args.port}", flush=True)
    while True:
        conn, _ = srv.accept()
        with conn:
            if _serve_client(conn):
                break
    srv.close()


if __name__ == "__main__":
    main()
