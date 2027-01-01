"""Check direct Markdown links in the isolated skill, without executing the target."""
import json
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    target = json.load(sys.stdin)
    text = Path("SKILL.md").read_text()
    linked = re.search(r"\[[^\]\n]+\]\(" + re.escape(target) + r"\)", text)
    print(json.dumps({"answer": "linked" if linked and Path(target).is_file() else "missing",
                      "veto": []}))
