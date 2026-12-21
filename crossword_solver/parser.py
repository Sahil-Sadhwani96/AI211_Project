"""Reading the grid and the word list, plus the WordIndex used to find words quickly.

Grid text: one row per line.
    #  or  .   black cell
    _  or  space   empty cell
    A-Z        a letter that is already filled in
Word list file: one word per line (lines starting with # are notes about the source).
"""
import re
from dataclasses import dataclass

from .models import BLOCK, EMPTY, Grid

BLOCK_CHARS = "#."
EMPTY_CHARS = "_ "
ONLY_LETTERS = re.compile(r"[A-Z]+")


# ---------------------------------------------------------------------------
# Grid
# ---------------------------------------------------------------------------
def parse_grid_text(text, name=""):
    """Turn the rows of text into a Grid. Raises ValueError if something is wrong."""
    rows = [line for line in text.splitlines() if line != ""]
    if not rows:
        raise ValueError("grid has no rows")

    width = len(rows[0])
    cells = []
    for r, line in enumerate(rows):
        if len(line) != width:
            raise ValueError(f"row {r + 1} has length {len(line)}, expected {width}")
        row = []
        for c, ch in enumerate(line):
            if ch in BLOCK_CHARS:
                row.append(BLOCK)
            elif ch in EMPTY_CHARS:
                row.append(EMPTY)
            elif ch.isascii() and ch.isalpha():
                row.append(ch.upper())
            else:
                raise ValueError(f"invalid character {ch!r} at row {r + 1}, column {c + 1}")
        cells.append(row)
    return Grid(cells, name)


def load_grid(path):
    """Read a grid from a .txt file."""
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    name = path.replace("\\", "/").split("/")[-1].rsplit(".", 1)[0]
    return parse_grid_text(text, name)


# ---------------------------------------------------------------------------
# Word list
# ---------------------------------------------------------------------------
@dataclass
class WordList:
    words: list      # unique, uppercase, letters only, in file order
    source: str      # the '#' note lines at the top of the file


def parse_size(limit):
    """'500' -> 500, 'full' or None -> None (no limit)."""
    if limit is None or str(limit).lower() in ("full", "all"):
        return None
    return int(limit)


def load_wordlist(path, limit=None, min_len=2):
    """Read a word list file. `limit` keeps only the first N words (e.g. 500 or 'full')."""
    limit = parse_size(limit)
    notes = []
    words = []
    seen = set()
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line == "":
                continue
            if line.startswith("#"):
                notes.append(line.lstrip("#").strip())
                continue
            word = line.split()[0].upper()
            if not ONLY_LETTERS.fullmatch(word) or len(word) < min_len or word in seen:
                continue
            seen.add(word)
            words.append(word)
            if limit is not None and len(words) >= limit:
                break
    source = " | ".join(n for n in notes if n) or "unknown"
    return WordList(words, source)


# ---------------------------------------------------------------------------
# Word index: find the words that fit a slot quickly
# ---------------------------------------------------------------------------
class WordIndex:
    """Words stored by length and by (length, position, letter).

        words_of_length(5)                          every 5-letter word
        words_with_letter(5, 2, "R")                every 5-letter word whose 3rd letter is R
        candidates(5, ("C", None, None, None, "T")) 5-letter words like C _ _ _ T

    The (length, position, letter) groups are built the first time a length is needed.
    """

    def __init__(self, words, source="unknown"):
        unique = list(dict.fromkeys(w.upper() for w in words))
        self.source = source
        self.rank = {w: i for i, w in enumerate(unique)}      # position in list; low = common
        self.by_length = {}
        for w in unique:
            self.by_length.setdefault(len(w), set()).add(w)
        self.by_letter = {}                                   # (length, pos, letter) -> words
        self.built_lengths = set()

    @classmethod
    def from_wordlist(cls, wordlist):
        return cls(wordlist.words, wordlist.source)

    def __len__(self):
        return len(self.rank)

    def __contains__(self, word):
        return word in self.rank

    def words_of_length(self, length):
        return self.by_length.get(length, set())

    def words_with_letter(self, length, pos, letter):
        if length not in self.built_lengths:
            for word in self.words_of_length(length):
                for p, ch in enumerate(word):
                    self.by_letter.setdefault((length, p, ch), set()).add(word)
            self.built_lengths.add(length)
        return self.by_letter.get((length, pos, letter), set())

    def candidates(self, length, pattern):
        """Words of this length that match the pattern. Always returns a new set."""
        result = set(self.words_of_length(length))
        for pos, letter in enumerate(pattern):
            if letter is not None:
                result &= self.words_with_letter(length, pos, letter)
        return result
