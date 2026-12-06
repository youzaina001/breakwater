"""Restore image-managed files into the sandbox home without replacing login state."""
from pathlib import Path
import json
import os
import sys
import tempfile

source = Path(sys.argv[1])
home = Path.home()
for original in sorted(source.rglob("*")):
    if not original.is_file():
        continue
    relative = original.relative_to(source)
    target = home / relative
    for path in (target, *target.parents):
        if path == home:
            break
        if path.is_symlink():
            sys.exit(f"STOP: image-managed home path is a symlink: {relative}")
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    data = original.read_bytes()
    if relative == Path(".claude/settings.json") and target.exists():
        settings = json.loads(target.read_text())
        node = settings
        for key in ("pluginConfigs", "agents-md@builtin", "options"):
            if not isinstance(node, dict):
                sys.exit("STOP: Claude settings must contain objects for plugin configuration")
            node = node.setdefault(key, {})
        if not isinstance(node, dict):
            sys.exit("STOP: Claude instruction options must be an object")
        node["instructionFiles"] = json.loads(data)["pluginConfigs"]["agents-md@builtin"]["options"]["instructionFiles"]
        data = json.dumps(settings).encode()
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(data)
            output.flush()
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
