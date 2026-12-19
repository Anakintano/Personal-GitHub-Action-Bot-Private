import argparse
import csv
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

if __package__:
    from .model import CATEGORIES, MODEL_PATH
else:
    from model import CATEGORIES, MODEL_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the synthetic seed and train the CI classifier.")
    parser.add_argument("--db", type=Path, help="Read collected analyses from an existing SQLite database")
    parser.add_argument(
        "--output", type=Path, default=MODEL_PATH,
        help="Classifier artifact path (default: ml/model.joblib)",
    )
    parser.add_argument(
        "--report", type=Path, help="Write synthetic holdout metrics as JSON",
    )
    parser.add_argument(
        "--evaluate-only", action="store_true",
        help="Evaluate the synthetic holdout without writing a classifier artifact",
    )
    parser.add_argument(
        "--synthetic-seed", type=Path,
        default=Path(__file__).with_name("data") / "seed.csv",
        help="CSV with log and category columns for a synthetic training seed",
    )
    args = parser.parse_args()
    if args.synthetic_seed.resolve() in {
        args.output.resolve(), args.report.resolve() if args.report else None
    }:
        parser.error("Classifier output and report cannot overwrite the seed CSV")
    if args.evaluate_only and args.db:
        parser.error("--db is used only for final training")
    if args.report and args.report.resolve() == args.output.resolve():
        parser.error("--report and --output must point to different files")
    if args.db and args.db.resolve() in {
        args.output.resolve(), args.report.resolve() if args.report else None
    }:
        parser.error("Classifier output and report cannot overwrite --db")

    with args.synthetic_seed.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if not {"log", "category"} <= set(reader.fieldnames or ()):
            parser.error("seed CSV must contain log and category columns")
        rows = list(reader)
    logs = [row["log"] or "" for row in rows]
    labels = [row["category"] or "" for row in rows]
    if any(not line.strip() for line in logs) or set(labels) - set(CATEGORIES):
        parser.error("seed CSV contains an empty log or unknown category")
    counts = Counter(labels)
    if any(counts[category] < 4 for category in CATEGORIES):
        parser.error("seed CSV needs at least four examples per supported category")

    train_x, held_out_x, train_y, held_out_y = train_test_split(
        logs, labels, test_size=0.25, stratify=labels, random_state=42
    )
    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2)), LogisticRegression(C=10, max_iter=1000)
    )
    model.fit(train_x, train_y)
    predicted = model.predict(held_out_x)
    accuracy = accuracy_score(held_out_y, predicted)
    print(f"Synthetic held-out accuracy ({len(held_out_y)} examples): {accuracy:.1%}")
    print("Rows = actual, columns = predicted:", ", ".join(CATEGORIES))
    matrix = confusion_matrix(held_out_y, predicted, labels=CATEGORIES)
    print(matrix)

    if args.db:
        with closing(sqlite3.connect(f"{args.db.resolve().as_uri()}?mode=ro", uri=True)) as db:
            for log, category in db.execute("SELECT trimmed_log, category FROM analyses"):
                if log and category in CATEGORIES:
                    logs.append(log)
                    labels.append(category)

    if not args.evaluate_only:
        model.fit(logs, labels)
        with TemporaryDirectory(dir=args.output.parent) as directory:
            candidate = Path(directory) / args.output.name
            joblib.dump(model, candidate)
            candidate.replace(args.output)
        print(f"Saved {args.output} from {len(logs)} examples.")
    if args.report:
        report = {
            "seed_examples": len(rows),
            "held_out_examples": len(held_out_y),
            "final_training_examples": None if args.evaluate_only else len(logs),
            "synthetic_holdout_accuracy": float(accuracy),
            "labels": CATEGORIES,
            "confusion_matrix": matrix.tolist(),
        }
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
