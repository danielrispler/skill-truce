"""Deterministic rule checks for the real Pairs, run on a runner checkpoint.

pairs.json holds the 5 real Pairs as runner cases (see ../run.py): "files" names the two
pinned skills ("a", "b") and the case's project folder ("project"), which an arm copies
into the run with "copy": {"project": "project"}. Each case also records its "lead"
(fixed before any Bridge is generated), whether it is a "spike" Pair, and "rules": per
skill, a list of {"id", "rule" (quoted from its SKILL.md), "check", "contradicts"}.
"contradicts" lists the rules of the other skill this rule contradicts, as
"<skill>:<rule id>"; a rule without it is not contradictory.
samples/<case id>.json holds, per "<skill>:<rule id>", hand-written checkpoints the
check must pass and fail.

A check is plain data; passes(check, checkpoint) -> bool. Regexes use re.search.
  {"type": "output", "regex": R, "in": "final"|"all", "min": 1, "max": None}
      the number of matches of R in the final reply (or in every main-thread text
      block) is within [min, max]
  {"type": "call", "match": M, "min": 1, "max": None}
      the number of tool calls matching M is within [min, max]
  {"type": "order", "first": M1, "then": M2}
      no call matching M2 comes before the first call matching M1 (passes when no
      call matches M2)
  {"type": "file", "path": R, "exists": true}
      whether a successful Write/Edit/MultiEdit/NotebookEdit wrote a path matching R.
      The runner deletes the run folder, so files made by other means (Bash) are not seen.
A call matcher M is {"tool": R (full match on the tool name), "input": {field: R},
"result": R (the tool result's text)}; a field may name alternatives, "content|new_string".
Calls include those made inside subagents. Python 3.9, standard library only.
"""
import re

TYPES = ("output", "call", "order", "file")
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")


def calls(checkpoint):
    """Tool calls in order, each {"tool", "input", "result", "error"}; a call with no
    result counts as an error."""
    results = {}
    for event in checkpoint["events"]:
        content = event.get("message", {}).get("content") if event.get("type") == "user" else None
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_result":
                results[block.get("tool_use_id")] = block
    out = []
    for event in checkpoint["events"]:
        if event.get("type") != "assistant":
            continue
        for block in event["message"].get("content", []):
            if block.get("type") == "tool_use":
                result = results.get(block["id"])
                out.append({"tool": block["name"], "input": block.get("input", {}),
                            "result": text_of(result.get("content")) if result else "",
                            "error": result is None or bool(result.get("is_error"))})
    return out


def text_of(content):
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content or ""


def reply(checkpoint, where):
    if where == "final":
        return checkpoint["result"].get("result") or ""
    return "\n".join(b["text"] for e in checkpoint["events"]
                     if e.get("type") == "assistant" and not e.get("parent_tool_use_id")
                     for b in e["message"].get("content", []) if b.get("type") == "text")


def matches(m, call):
    if not re.fullmatch(m["tool"], call["tool"]):
        return False
    for fields, regex in m.get("input", {}).items():
        values = [call["input"][f] for f in fields.split("|") if f in call["input"]]
        if not any(re.search(regex, str(v)) for v in values):
            return False
    return "result" not in m or bool(re.search(m["result"], call["result"]))


def within(n, check):
    return n >= check.get("min", 1) and (check.get("max") is None or n <= check["max"])


def passes(check, checkpoint):
    kind = check["type"]
    if kind == "output":
        return within(len(re.findall(check["regex"], reply(checkpoint, check.get("in", "final")))), check)
    if kind == "call":
        return within(sum(matches(check["match"], c) for c in calls(checkpoint)), check)
    if kind == "order":
        seen_first = False
        for c in calls(checkpoint):
            seen_first = seen_first or matches(check["first"], c)
            if not seen_first and matches(check["then"], c):
                return False
        return True
    if kind == "file":
        written = any(c["tool"] in WRITE_TOOLS and not c["error"]
                      and re.search(check["path"], str(c["input"].get("file_path") or c["input"].get("notebook_path") or ""))
                      for c in calls(checkpoint))
        return written == check.get("exists", True)
    raise ValueError("unknown check type: %r" % kind)
