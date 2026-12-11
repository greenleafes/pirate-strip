#!/usr/bin/env python3
"""Entry point for Pirate Strip."""

import sys
from pirate_strip.app import run, terminate_stale_instances

if __name__ == "__main__":
    persist = "--save" in sys.argv[1:]
    reset = not persist or any(arg in ("--new", "--reset") for arg in sys.argv[1:])
    if "--keep-existing" not in sys.argv[1:]:
        terminate_stale_instances()
    sys.exit(run(reset_run=reset, persist=persist))
