"""Isolate a trusted pack check's imports, errors, and process lifetime."""

import contextlib
import json
import runpy
import sys
from pathlib import Path


def main() -> None:
    script, name, artifacts, materials = sys.argv[1:]
    # Checks may share helpers shipped in the same checks directory.
    sys.path.insert(0, str(Path(script).parent))
    sys.dont_write_bytecode = True
    with contextlib.redirect_stdout(sys.stderr):
        check = runpy.run_path(script)[name]
        result = check(Path(artifacts), Path(materials))
        if hasattr(result, "model_dump"):
            result = result.model_dump()
    # The caller validates this wire response with the same CheckResult schema.
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
