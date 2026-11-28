#!/usr/bin/env python3
"""CLI used by the generated Steam launch wrapper."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

from nexonplug.bridge import begin_callback, end_callback  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in ("begin", "end"):
        return 2
    result = begin_callback() if sys.argv[1] == "begin" else end_callback()
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
