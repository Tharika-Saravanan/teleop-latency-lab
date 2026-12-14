"""Print results/summary.csv as a Markdown table you can paste into the README."""
import csv
import sys


def main(args=None):
    path = sys.argv[1] if len(sys.argv) > 1 else "results/summary.csv"
    try:
        with open(path, newline="") as handle:
            rows = list(csv.reader(handle))
    except FileNotFoundError:
        print(f"{path} not found. Run the experiments first (scripts/run_experiments.sh).")
        return
    if not rows:
        print("summary.csv is empty")
        return
    header, body = rows[0], rows[1:]
    print("| " + " | ".join(header) + " |")
    print("|" + "|".join(["---"] * len(header)) + "|")
    for row in body:
        print("| " + " | ".join(row) + " |")


if __name__ == "__main__":
    main()
