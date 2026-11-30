"""Explicitly replay the archived requests against an OpenAI-compatible endpoint."""
import argparse
import json
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--endpoint", required=True, help="Base URL, excluding /v1")
    p.add_argument("--output", type=Path, required=True, help="New JSONL file for these measurements")
    p.add_argument("--case", help="Optional case ID for a single request")
    args = p.parse_args()
    records = [json.loads(line) for line in (BASE / "qwen4b-vulkan" / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    if args.case:
        records = [r for r in records if r["id"] == args.case]
        if not records:
            p.error("Unknown case ID")
    else:
        records.sort(key=lambda r: r["id"] != "cdt-06")
    args.output.parent.mkdir(exist_ok=True, parents=True)
    url = args.endpoint.rstrip("/") + "/v1/chat/completions"
    with args.output.open("x", encoding="utf-8") as output:
        for r in records:
            body = json.dumps(r["request"], ensure_ascii=False).encode("utf-8")
            request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            start = time.monotonic()
            with urllib.request.urlopen(request, timeout=10800) as stream:
                raw = json.load(stream)
            result = dict(id=r["id"], source=r["source"], request=r["request"], raw=raw,
                          elapsed_seconds=time.monotonic() - start)
            output.write(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
            output.flush()
            print(r["id"], raw["choices"][0]["finish_reason"], flush=True)


if __name__ == "__main__":
    main()
