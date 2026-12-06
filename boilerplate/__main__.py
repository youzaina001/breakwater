import sys
import os

if sys.version_info < (3, 11):
    raise SystemExit("STOP: Python 3.11+ is required (hashlib.file_digest); see docs/sandboxed-agents.md")

os.umask(0o077)

from boilerplate.cli import main

raise SystemExit(main(sys.argv[1:]))
