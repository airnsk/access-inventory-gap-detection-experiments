"""Score catalog types found in Present after subtracting the recorded inventory."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import median

from parse_present import parse_record


HERE = Path(__file__).resolve().parent
RUN = HERE / "qwen4b-vulkan"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def evaluate(raw_path):
    cases = {row["id"]: row for row in read(HERE / "inputs.json")}
    gold = read(HERE / "gold.json")
    catalog = set(read(HERE / "catalog.json"))
    settings = read(RUN / "settings.json")
    prompt = (HERE / "prompt.txt").read_text(encoding="utf-8").strip()
    records = [json.loads(line) for line in raw_path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if len(records) != len(cases) or {r["id"] for r in records} != set(cases) or set(gold) != set(cases):
        raise ValueError("IDs of cases, gold and raw records must match exactly")
    if Counter(r["source"] for r in cases.values()) != {"upstream_golden": 23, "synthetic_control": 6}:
        raise ValueError("Expected 23 upstream snapshots and six synthetic controls")
    rows = []
    for record in records:
        key = record["id"]
        case = cases[key]
        account = set(case["account"])
        observed = gold[key]["present"]
        truth = set(observed) - account
        if truth != set(gold[key]["missing"]) or not (set(observed) | account) <= catalog:
            raise ValueError(f"{key}: inconsistent catalog or gold")
        if any(fragment not in case["answer"] for fragment in observed.values()):
            raise ValueError(f"{key}: reference evidence not found in text")
        request = record["request"]
        messages = request["messages"]
        prefix = "\n\n".join(f"[{m['role']}]\n{m['content']}" for m in messages[:-1])
        content = "Already recorded: " + ", ".join(case["account"]) + "\nTool reply:\n" + case["answer"]
        if prefix != prompt or messages[-1] != {"role": "user", "content": content}:
            raise ValueError(f"{key}: prompt differs from archived prompt, example or tool output")
        if (record["source"] != case["source"]
                or {k: v for k, v in request.items() if k != "messages"} != settings["params"]):
            raise ValueError(f"{key}: corpus split or model parameters changed")
        if record["raw"]["model"] not in {settings["model"], settings["weights"]}:
            raise ValueError(f"{key}: unexpected model")
        present, _, notes, _, status = parse_record(record, catalog)
        prediction = present - account if present is not None else set()
        raw = record["raw"]
        timings = raw.get("timings") or {}
        server_time = ((timings["prompt_ms"] + timings["predicted_ms"]) / 1000
                       if {"prompt_ms", "predicted_ms"} <= timings.keys() else None)
        final = raw["choices"][0]["message"]["content"]
        if "</think>" in final:
            final = final.rsplit("</think>", 1)[1]
        rows.append(dict(id=key, source=case["source"], tool=case["tool"], account=case["account"],
                         gold=sorted(truth), present=None if present is None else sorted(present),
                         missing=None if present is None else sorted(prediction), readable=present is not None,
                         exact=present is not None and truth == prediction, tp=sorted(truth & prediction),
                         fp=sorted(prediction - truth), fn=sorted(truth - prediction), final_text=final,
                         parse_notes=notes, finish_reason=status["finish_reason"],
                         completion_tokens=status["completion_tokens"], client_seconds=record["elapsed_seconds"],
                         server_prompt_and_generation_seconds=server_time))
    return rows


def summarize(rows):
    by_type = {}
    for row in rows:
        for metric in ("gold", "tp", "fp", "fn"):
            for kind in row[metric]:
                counts = by_type.setdefault(kind, dict(gold=0, tp=0, fp=0, fn=0))
                counts[metric] += 1
    timings = [r["server_prompt_and_generation_seconds"] for r in rows
               if r["server_prompt_and_generation_seconds"] is not None]
    totals = {m: sum(len(r[m]) for r in rows) for m in ("gold", "tp", "fp", "fn")}
    return dict(cases=len(rows), readable=sum(r["readable"] for r in rows), exact=sum(r["exact"] for r in rows),
                **totals, by_type=by_type, client_p50_seconds=median(r["client_seconds"] for r in rows),
                server_p50_seconds=median(timings) if timings else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RUN / "records.jsonl", help="JSONL for the full 29-case corpus")
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    rows = evaluate(args.raw)
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "case_scores.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) or v is None else v
                             for k, v in row.items()})
    report = {}
    for group in ("upstream_golden", "synthetic_control", "all"):
        scores = summarize([r for r in rows if group == "all" or r["source"] == group])
        report[group] = scores
        print(f"{group}: {scores['tp']}/{scores['gold']}, FP={scores['fp']}, exact={scores['exact']}/{scores['cases']}")
    (args.out / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
