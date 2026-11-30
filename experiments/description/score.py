import argparse
import json
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent


def normalize(name):
    return " ".join(unicodedata.normalize("NFC", name).casefold().split())


def score(cases, records):
    if len(cases) != len(records) or set(cases) != {record["id"] for record in records}:
        raise ValueError("The case IDs and response IDs must match.")
    overall = {"cases": len(cases), "correct_presence": 0, "correct_list": 0}
    by_expected_count = {}
    for record in records:
        case = cases[record["id"]]
        gold = set(case["expected_missing"])
        name_map = {
            normalize(alias): name
            for name in gold
            for alias in [name, *case["aliases"].get(name, [])]
        }
        body = record["raw"]["choices"][0]["message"]["content"].strip()
        fence = chr(96) * 3
        if body.startswith(fence):
            body = body.split("\n", 1)[1].strip().removesuffix(fence).strip()
        result = json.loads(body)
        probability = result["probability"]
        if type(probability) not in (float, int) or not 0 <= probability <= 1:
            raise ValueError(f"Invalid probability for {record['id']}")
        names = result["missing"]
        if not isinstance(names, list) or any(not isinstance(name, str) or not name.strip() for name in names):
            raise ValueError(f"Invalid list for {record['id']}")
        predicted = {name_map.get(normalize(name), name) for name in names}
        correct_presence = (probability >= 0.5) == bool(gold)
        correct_list = predicted == gold
        group = by_expected_count.setdefault(len(gold), {"cases": 0, "correct_presence": 0, "correct_list": 0})
        group["cases"] += 1
        for counts in (overall, group):
            counts["correct_presence"] += correct_presence
            counts["correct_list"] += correct_list
    return {"overall": overall, "by_expected_count": dict(sorted(by_expected_count.items()))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=("qwen", "gigachat"))
    args = parser.parse_args()
    cases = {case["id"]: case for case in json.loads((HERE / "cases.json").read_text(encoding="utf-8"))}
    records = [json.loads(line) for line in (HERE / f"{args.model}.jsonl").read_text(encoding="utf-8").splitlines()]
    print(json.dumps(score(cases, records), indent=2))


if __name__ == "__main__":
    main()
