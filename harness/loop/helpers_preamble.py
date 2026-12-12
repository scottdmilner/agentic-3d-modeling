"""One-line preamble that defines a helper module's functions inside a creator script (config `helpers:`).

The creator writes only its own code. Before execution and in every saved snapshot, run_loop.py puts this single
line in front of it, so:
- the saved script stays self-contained (scoring, the upstream exporter and topology passes run it unchanged);
- the creator's line numbers in tracebacks shift by exactly 1;
- errors inside a helper are reported as "t3_helpers.py", line N, matching the helper source;
- static code features (primitive_*_add counts etc.) see only the model's code, since the helper source is base64.
"""

import base64
import hashlib
from pathlib import Path

MARK = "# T3_HELPERS_PREAMBLE"


def preamble(path):
    src = Path(path).read_bytes()
    b64 = base64.b64encode(src).decode()
    sha = hashlib.sha256(src).hexdigest()[:12]
    return (f'exec(compile(__import__("base64").b64decode("{b64}"), "{Path(path).name}", "exec"))  '
            f"{MARK} {Path(path).name} sha256:{sha}")


def wrap(path, code):
    """Model code -> executable/saved script. Idempotent; empty code stays empty."""
    if not code or code.startswith("exec(") and MARK in code.split("\n", 1)[0]:
        return code
    return preamble(path) + "\n" + code


def strip(code):
    """Saved script -> the model's own code (for analysis of helper usage)."""
    first, _, rest = (code or "").partition("\n")
    return rest if MARK in first else code
