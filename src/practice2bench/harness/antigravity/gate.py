"""Antigravity CLI hook for a document-only session, launched in isolated Python."""

import json
import sys
from pathlib import Path
from typing import Any


def decision(request: dict[str, Any]) -> dict[str, str]:
    if request.get("hookEventName") == "PreInvocation":
        return {}
    tool = request.get("toolCall", {}).get("name")
    if tool == "finish":
        # finish delivers the JSON schema output back to the CLI.
        return {"decision": "allow"}
    return {
        "decision": "deny",
        "reason": "This evaluation only accepts a document using the supplied information.",
    }


def main() -> None:
    request = json.load(sys.stdin.buffer)
    result = decision(request)
    event = {
        "event": request.get("hookEventName"),
        "tool": request.get("toolCall", {}).get("name"),
        "decision": result.get("decision"),
        "model": request.get("modelName"),
    }
    with Path(__file__).with_suffix(".jsonl").open("ab") as log:
        log.write(json.dumps(event).encode() + b"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
