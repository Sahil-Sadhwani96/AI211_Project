"""Compare all the solver configurations on the same puzzles.

For every puzzle, word-list size and algorithm it records: status, runtime, nodes (assignments),
backtracks and consistency checks. Results are printed as a table and saved to results/benchmark.csv.

Run:   python benchmark.py
More:  python benchmark.py --sizes 500 1000 full      (word-list subsets of increasing size)
       python benchmark.py --timeout 10 --plot        (plots need:  pip install matplotlib)
"""
import argparse
import csv
from pathlib import Path

from crossword_solver.models import CSP
from crossword_solver.parser import WordIndex, load_grid, load_wordlist
from crossword_solver.solver import ALGORITHMS, solve

FOLDER = Path(__file__).resolve().parent
DATA = FOLDER / "data"
DEFAULT_PUZZLES = ["puzzle_3x3", "puzzle_4x4", "puzzle_5x5", "puzzle_6x6", "puzzle_7x7"]
COLUMNS = ["puzzle", "words", "algorithm", "status", "runtime_sec",
           "nodes", "backtracks", "checks"]


def run_benchmark(puzzles, sizes, timeout):
    rows = []
    for size in sizes:
        word_list = load_wordlist(str(DATA / "demo_wordlist.txt"), limit=size)
        index = WordIndex.from_wordlist(word_list)
        for name in puzzles:
            csp = CSP(load_grid(str(DATA / (name + ".txt"))), index)
            for algorithm in ALGORITHMS:
                stats = solve(csp, mode=algorithm, timeout=timeout)
                rows.append({"puzzle": name, "words": len(index), "algorithm": algorithm,
                             "status": stats.status, "runtime_sec": round(stats.runtime_sec, 4),
                             "nodes": stats.nodes_assigned, "backtracks": stats.backtracks,
                             "checks": stats.consistency_checks})
                print(f"{name:12} {len(index):6} words  {algorithm:15} {stats.status:13} "
                      f"{stats.runtime_sec:8.3f}s  nodes={stats.nodes_assigned}")
    return rows


def save_csv(rows, path):
    path.parent.mkdir(exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print("\nTable saved to", path)


def make_plots(rows, folder):
    import matplotlib
    matplotlib.use("Agg")                      # draw to files, no window needed
    import matplotlib.pyplot as plt

    # Use the largest word list for the plots.
    biggest = max(row["words"] for row in rows)
    rows = [row for row in rows if row["words"] == biggest]
    puzzles = list(dict.fromkeys(row["puzzle"] for row in rows))

    for column, title in [("runtime_sec", "Runtime (seconds)"), ("nodes", "Nodes assigned")]:
        plt.figure(figsize=(10, 5))
        width = 0.8 / len(ALGORITHMS)
        for i, algorithm in enumerate(ALGORITHMS):
            values = [next(r[column] for r in rows
                           if r["puzzle"] == p and r["algorithm"] == algorithm) for p in puzzles]
            positions = [x + i * width for x in range(len(puzzles))]
            plt.bar(positions, values, width, label=algorithm)
        plt.xticks([x + 0.4 for x in range(len(puzzles))], puzzles)
        plt.yscale("log")
        plt.ylabel(title + " (log scale)")
        plt.title(title + " by algorithm")
        plt.legend()
        plt.tight_layout()
        plt.savefig(folder / (column + ".png"))
        plt.close()
    print("Plots saved to", folder)


def main():
    parser = argparse.ArgumentParser(description="Compare the crossword solver algorithms.")
    parser.add_argument("--puzzles", nargs="*", default=DEFAULT_PUZZLES,
                        help="puzzle names inside data/ (without .txt)")
    parser.add_argument("--sizes", nargs="*", default=["full"],
                        help="word-list sizes, e.g. 500 1000 full")
    parser.add_argument("--timeout", type=float, default=10.0, help="seconds per run")
    parser.add_argument("--plot", action="store_true", help="also save PNG plots")
    args = parser.parse_args()

    rows = run_benchmark(args.puzzles, args.sizes, args.timeout)
    save_csv(rows, FOLDER / "results" / "benchmark.csv")
    if args.plot:
        make_plots(rows, FOLDER / "results")


if __name__ == "__main__":
    main()
