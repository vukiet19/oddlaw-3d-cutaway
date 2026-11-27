"""OddLaw 3D Cutaway Playbook v1 command-line entry point."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    if any(importlib.util.find_spec(name) is None for name in ("yaml", "PIL")):
        if os.environ.get("_ODDLAW_RELAUNCHED"):
            sys.exit("Selected Python needs PyYAML and Pillow.")
        runtimes = [
            os.environ.get("ODDLAW_PYTHON"),
            root / ".venv/Scripts/python.exe",
            root / ".venv/bin/python",
            root.parent / "studio/.venv/Scripts/python.exe",
        ]
        for runtime in filter(None, runtimes):
            path = Path(runtime).resolve()
            if path.is_file() and path != Path(sys.executable).resolve():
                sys.exit(subprocess.call([str(path), str(Path(__file__).resolve()), *sys.argv[1:]],
                                         env={**os.environ, "_ODDLAW_RELAUNCHED": "1"}))
        sys.exit("Install PyYAML and Pillow or point ODDLAW_PYTHON to a working environment.")
    from core.app import main
    sys.exit(main())
