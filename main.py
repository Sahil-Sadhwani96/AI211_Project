"""Crossword Solver - main program (Constraint Satisfaction Problem project).

What this program does:
    1. Asks the user to type a crossword puzzle.   (press Enter = use data/demo_puzzle.txt)
    2. Asks the user to type the words to use.     (press Enter = use data/demo_wordlist.txt)
    3. Solves the puzzle and prints the filled grid.

Run it with:   python main.py
"""
from pathlib import Path

from crossword_solver.models import CSP
from crossword_solver.parser import WordIndex, load_grid, load_wordlist, parse_grid_text
from crossword_solver.solver import solve

# Folder where this file lives, so the default files are found from anywhere.
FOLDER = Path(__file__).resolve().parent
DEFAULT_PUZZLE = FOLDER / "data" / "demo_puzzle.txt"
DEFAULT_WORDS = FOLDER / "data" / "demo_wordlist.txt"

# The solver we use: backtracking + MRV + Degree + LCV + AC-3 + MAC (the strongest one).
ALGORITHM = "MAC_OPT"


def get_puzzle():
    print("STEP 1: PUZZLE")
    print("  Type the grid one row per line.")
    print("  Use  _  for an empty cell,  #  for a black cell, or a letter for a fixed letter.")
    print("  Example:   __#")
    print("             ___")
    print("  Press Enter on an empty line when you are done.")
    print("  Or type the path of a grid file, e.g.  data/puzzle_5x5.txt")
    print("  (Press Enter right away to use the saved puzzle.)")

    while True:
        rows = []
        while True:
            line = input("  Row: ").strip()
            if line == "":
                break
            # The first line is a file name -> load the grid from that file.
            if len(rows) == 0 and Path(line).is_file():
                try:
                    return load_grid(line)
                except ValueError as error:
                    print("  Problem with the file:", error)
                    rows = ["ERROR"]
                    break
            rows.append(line)

        if rows == ["ERROR"]:
            continue                      # ask again

        # Nothing typed -> use the puzzle stored in our file.
        if len(rows) == 0:
            print("  Using the saved puzzle from", DEFAULT_PUZZLE.name)
            return load_grid(str(DEFAULT_PUZZLE))

        # Check what the user typed (all rows must have the same length, etc.).
        try:
            return parse_grid_text("\n".join(rows), name="Your puzzle")
        except ValueError as error:
            print("  Problem with your puzzle:", error)
            print("  Please type it again.")


def get_words():
    print("\nSTEP 2: WORDS")
    print("  Type the words separated by spaces or commas, for example:  CAT DOG SUN")
    print("  Or type the path of a word-list file (one word per line).")
    print("  (Press Enter right away to use the saved word list.)")
    text = input("  Words: ").strip()

    # Nothing typed -> use the words stored in our file.
    if text == "":
        print("  Using the saved word list from", DEFAULT_WORDS.name)
        return WordIndex.from_wordlist(load_wordlist(str(DEFAULT_WORDS)))

    # A file name -> load the words from that file.
    if Path(text).is_file():
        return WordIndex.from_wordlist(load_wordlist(text))

    # Otherwise use the typed words: letters only, at least 2 letters.
    words = []
    for word in text.replace(",", " ").split():
        if word.isalpha() and len(word) >= 2:
            words.append(word.upper())
        else:
            print("  Skipping", word, "(use letters only, at least 2 letters)")
    return WordIndex(words)


def show_grid(cells):
    for row in cells:
        line = ""
        for ch in row:
            line += ("■" if ch == "#" else ch) + " "
        print("  " + line)


def main():
    print("=" * 40)
    print("      CROSSWORD SOLVER (CSP)")
    print("=" * 40)

    grid = get_puzzle()
    index = get_words()

    # Build the CSP: slots are the variables, words are the values.
    csp = CSP(grid, index)
    print("\nGrid size:", grid.rows, "x", grid.cols)
    print("Slots (words to fill):", len(csp.slots))
    print("Words available:", len(index))

    # Solve it (give up after 30 seconds).
    stats = solve(csp, mode=ALGORITHM, timeout=30)

    print("\nRESULT:", stats.status)
    print("  Time:", round(stats.runtime_sec, 4), "seconds")
    print("  Words placed (nodes):", stats.nodes_assigned)
    print("  Backtracks:", stats.backtracks)
    print("  Consistency checks:", stats.consistency_checks)

    if stats.solved:
        print("\nFilled grid:")
        show_grid(csp.cell_letters(stats.assignment))
        print("\nWords:")
        for slot_id, word in sorted(stats.assignment.items()):
            print("  ", csp.slots[slot_id].label, "=", word)
        problems = csp.violations(stats.assignment)
        print("\nCheck:", "PASSED" if not problems else "FAILED")
    elif stats.timeout_hit:
        print("\nTime ran out before an answer was found.")
    else:
        print("\nNo solution exists with these words. Try adding more words.")


# Start the program only when this file is run directly.
if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
