r"""Split the checked questions into dev and test halves. Run it once.

Run it from the backend folder, after every question is checked:
    .\venv\Scripts\python.exe -m eval.make_split

Within each category the questions are shuffled with a fixed seed and cut
in half, so both halves get the same mix and nobody chooses where a
question lands. The result is saved to eval/split.json.
Dev questions may be studied and tuned on. Test questions are run once,
at the very end (Step 12).
"""
import json
import random
from collections import defaultdict
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SPLIT_FILE = HERE / "split.json"
SEED = 20261224


def main():
    questions = yaml.safe_load((HERE / "questions.yaml").read_text(encoding="utf-8-sig"))
    unchecked = [q["id"] for q in questions if not q["checked"]]
    if unchecked:
        raise SystemExit(f"Check these first (set checked: true): {', '.join(unchecked)}")
    if SPLIT_FILE.exists():
        raise SystemExit(f"{SPLIT_FILE.name} already exists. The split is made once.")

    by_category = defaultdict(list)
    for q in questions:
        by_category[q["category"]].append(q["id"])

    rng = random.Random(SEED)
    split = {"seed": SEED, "dev": [], "test": []}
    for category in sorted(by_category):
        ids = sorted(by_category[category])
        rng.shuffle(ids)
        half = len(ids) // 2
        split["dev"] += ids[:half]
        split["test"] += ids[half:]
        print(f"{category:<8} dev {half:>2}   test {len(ids) - half:>2}")

    split["dev"].sort()
    split["test"].sort()
    SPLIT_FILE.write_text(json.dumps(split, indent=2) + "\n", encoding="utf-8")
    print(f"\ndev {len(split['dev'])}, test {len(split['test'])}. Saved to {SPLIT_FILE}")


if __name__ == "__main__":
    main()
