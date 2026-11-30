"""Frozen field parsing rules used when scoring the recorded runs."""
import re

LABEL = re.compile(r"^(?:[-*•]\s+)?(present|missing)\s*:\s*(.*)$", re.IGNORECASE)

BULLET = re.compile(r"^[-*•]\s+")

FENCE = re.compile(r"^`{3}(?:[A-Za-z]+)?$")

def parse_list(value, catalog):
    value = value.strip().rstrip(".").strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1].strip()
        if not value:
            return set(), []
    if not value:
        return None, ["empty value (use none)"]
    tokens = [item.strip().strip("'\x22 ").casefold() for item in value.split(",")]
    if tokens == ["none"]:
        return set(), []
    errors = ["unknown token " + repr(token) for token in tokens if token not in catalog]
    return (None if errors else set(tokens)), errors

def parse_final(content, catalog):
    lines = {"present": [], "missing": []}
    seen = set()
    duplicate = set()
    extra = []
    active = None
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or FENCE.fullmatch(line):
            continue
        line = line.replace("**", "").replace("`", "")
        heading = LABEL.fullmatch(line)
        if heading:
            active = heading.group(1).lower()
            if active in seen:
                duplicate.add(active)
            seen.add(active)
            if heading.group(2):
                lines[active].append(heading.group(2))
        elif active and BULLET.match(line):
            lines[active].append(BULLET.sub("", line))
        else:
            extra.append(raw_line.strip())
            active = None
    result = {}
    notes = []
    for name, fragments in lines.items():
        if name not in seen or name in duplicate:
            result[name] = None
            notes.append(name + (" heading repeated" if name in duplicate else " heading absent"))
        else:
            result[name], errors = parse_list(",".join(fragments), catalog)
            notes.extend(f"{name}: {e}" for e in errors)
    return result["present"], result["missing"], notes, extra

def parse_record(record, catalog):
    raw = record.get("raw") or {}
    choice = (raw.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    content = message.get("content") or ""
    reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
    # Accept only text following a complete reasoning block. Never score its contents.
    note = []
    if "</think>" in content:
        _, content = content.rsplit("</think>", 1)
        reasoning = reasoning or "<inline block>"
    if "<think>" in content:
        note.append("unterminated thinking block")
        reasoning = reasoning or "<inline block>"
        content = ""
    usage = raw.get("usage") or {}
    finish = choice.get("finish_reason") or "no_response"
    status = dict(reasoning_nonempty=bool(reasoning.strip()), final_nonempty=bool(content.strip()),
                  finish_reason=finish, prompt_tokens=usage.get("prompt_tokens"),
                  completion_tokens=usage.get("completion_tokens"), elapsed_ms=record.get("elapsed_ms"))
    if record.get("error") or finish != "stop":
        error = record.get("error") or f"finish_reason={finish}"
        return None, None, [str(error), *note], [], status
    present, missing, issues, extra = parse_final(content, catalog)
    return present, missing, note + issues, extra, status
