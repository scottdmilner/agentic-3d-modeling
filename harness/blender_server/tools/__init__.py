"""Tool registry. Every module in this package registers functions with @tool.

Tools are plain functions that take JSON-able kwargs and return JSON-able
values. They must not know about sockets or MCP.
"""

REGISTRY = {}


class Shutdown(Exception):
    """Raised by the shutdown tool to stop the server loop."""


def tool(fn=None, *, name=None):
    def deco(f):
        REGISTRY[name or f.__name__] = f
        return f
    return deco(fn) if fn is not None else deco


# Import tool modules so their @tool decorators run.
from . import core, inspect_mesh, render  # noqa: E402,F401
