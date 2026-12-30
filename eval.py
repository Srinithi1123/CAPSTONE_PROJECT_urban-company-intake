import csv
import json
import os

os.environ["LLM_PROVIDER"] = "fake"

from app.triage import run_triage  # noqa: E402


def main():
    with open("data/labelled_eval.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    n = len(rows)
    cat_correct = 0
    pri_correct = 0
    lang_stats = {}

    for row in rows:
        out = run_triage(row["message"])
        lang = row.get("language", "unknown")
        if lang not in lang_stats:
            lang_stats[lang] = {"n": 0, "cat": 0, "pri": 0}
        lang_stats[lang]["n"] += 1

        if out.category == row["category"].strip():
            cat_correct += 1
            lang_stats[lang]["cat"] += 1
        if out.priority == row["priority"].strip():
            pri_correct += 1
            lang_stats[lang]["pri"] += 1

    results = {
        "n": n,
        "category_accuracy": round(cat_correct / n, 3),
        "priority_accuracy": round(pri_correct / n, 3),
    }

    with open("eval_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
        f.write("\n")

    print(json.dumps(results, indent=2))
    for lang, st in lang_stats.items():
        print(
            f"  {lang}: n={st['n']}, "
            f"category={round(st['cat']/st['n'], 3)}, "
            f"priority={round(st['pri']/st['n'], 3)}"
        )


if __name__ == "__main__":
    main()
