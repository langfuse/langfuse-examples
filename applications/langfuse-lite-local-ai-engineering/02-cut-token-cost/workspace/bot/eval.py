"""Category accuracy as a Langfuse experiment: python -m bot.eval [--name NAME]

Creates the dataset "ticket-categories" from data/eval.jsonl if it does not exist
yet, runs the category extraction on every item and scores exact_match per item and
accuracy for the run.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from langfuse import Evaluation, get_client

from .agent import classify

DATASET = "ticket-categories"
DATA = Path(__file__).resolve().parent.parent / "data" / "eval.jsonl"


def ensure_dataset():
    langfuse = get_client()
    try:
        return langfuse.get_dataset(DATASET)
    except Exception:
        langfuse.create_dataset(name=DATASET, description="Support tickets with their correct category")
        for line in DATA.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                langfuse.create_dataset_item(dataset_name=DATASET, input={"ticket": row["ticket"]},
                                             expected_output=row["category"])
        return langfuse.get_dataset(DATASET)


def exact_match(*, output, expected_output, **_):
    return Evaluation(name="exact_match", value=1.0 if output == expected_output else 0.0)


def accuracy(*, item_results, **_):
    values = [e.value for r in item_results for e in r.evaluations if e.name == "exact_match"]
    return Evaluation(name="accuracy", value=sum(values) / len(values) if values else 0.0)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--name", default="classifier", help="experiment name")
    args = p.parse_args()
    dataset = ensure_dataset()
    result = dataset.run_experiment(
        name=args.name, task=lambda *, item, **_: classify(item.input["ticket"]),
        evaluators=[exact_match], run_evaluators=[accuracy], max_concurrency=4,
    )
    score = next((e.value for e in result.run_evaluations if e.name == "accuracy"), None)
    print(f"{result.run_name}: accuracy {score:.2f} on {len(result.item_results)} items")
    get_client().flush()


if __name__ == "__main__":
    main()
