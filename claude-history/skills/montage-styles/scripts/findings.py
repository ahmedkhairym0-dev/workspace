"""Reads `hyperframes check --json` from stdin and prints each problem once."""
import json, sys

text = sys.stdin.read()
try:
    report = json.loads(text[text.index("{"):text.rindex("}") + 1])
except ValueError:
    sys.exit("check gave no report:\n" + text[-800:])

# Expected here: the plan becomes one file on purpose, a punch-in makes #zoom larger than its frame, and the closing fade covers everything.
EXPECTED = {("nested_structure_needs_subcomposition", None), ("timeline_track_too_dense", None), ("composition_file_too_large", None),
            ("container_overflow", "#zoom"), ("canvas_covered", "#fade")}
closing = report.get("layout", {}).get("duration", 1e9) - .8
seen = set()


def walk(node):
    if isinstance(node, dict):
        code, where = node.get("code"), node.get("selector")
        faded = code == "text_occluded" and (node.get("time") or 0) > closing
        if code and not faded and not {(code, None), (code, where)} & EXPECTED and (code, where) not in seen:
            seen.add((code, where))
            print(node.get("severity"), code, f"at {node.get('time')}s", where, "|", node.get("message", "")[:220])
        for value in node.values():
            walk(value)
    elif isinstance(node, list):
        for value in node:
            walk(value)


walk(report)
print("OK" if report.get("ok") else "ERRORS", f"({len(seen)} to look at)")
sys.exit(not report.get("ok"))
