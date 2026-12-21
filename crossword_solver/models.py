"""Data structures for the crossword puzzle.

Grid         the puzzle board: black cells, empty cells and optional fixed letters
Slot         one Across or Down word space (a CSP "variable")
Crossing     a spot where two slots share a cell (a CSP "constraint")
CSP          all slots + crossings + the starting word list of each slot
SearchStats  the numbers we report after a run (time, nodes, backtracks ...)
"""
from collections import Counter
from dataclasses import dataclass, field
from typing import NamedTuple

BLOCK = "#"     # black cell
EMPTY = "_"     # empty cell
ACROSS = "A"
DOWN = "D"


@dataclass(frozen=True)
class Slot:
    """One word space: a run of 2 or more open cells, going Across or Down."""
    id: int          # position in CSP.slots
    number: int      # crossword clue number, e.g. the 1 in "1A"
    direction: str   # ACROSS or DOWN
    cells: tuple     # the (row, col) of each cell, in reading order

    @property
    def length(self):
        return len(self.cells)

    @property
    def label(self):
        return f"{self.number}{self.direction}"      # e.g. "1A", "7D"


class Crossing(NamedTuple):
    """Rule: letter number my_pos of this slot == letter number their_pos of the other slot."""
    other: int       # id of the crossing slot
    my_pos: int
    their_pos: int


@dataclass
class Grid:
    """cells[row][col] is BLOCK, EMPTY, or an uppercase letter that is already filled in."""
    cells: list
    name: str = ""

    @property
    def rows(self):
        return len(self.cells)

    @property
    def cols(self):
        return len(self.cells[0])

    def is_open(self, r, c):
        """True if the cell is inside the grid and not black."""
        return 0 <= r < self.rows and 0 <= c < self.cols and self.cells[r][c] != BLOCK

    def run_of_cells(self, r, c, dr, dc):
        """Walk from (r, c) in one direction until a black cell or the edge."""
        cells = []
        while self.is_open(r, c):
            cells.append((r, c))
            r, c = r + dr, c + dc
        return tuple(cells)

    def extract_slots(self):
        """Find every Across and Down word space (2+ cells) and number them like a crossword."""
        slots = []
        number = 0
        for r in range(self.rows):
            for c in range(self.cols):
                if not self.is_open(r, c):
                    continue
                starts_across = not self.is_open(r, c - 1) and self.is_open(r, c + 1)
                starts_down = not self.is_open(r - 1, c) and self.is_open(r + 1, c)
                if not (starts_across or starts_down):
                    continue
                number += 1
                if starts_across:
                    slots.append(Slot(len(slots), number, ACROSS, self.run_of_cells(r, c, 0, 1)))
                if starts_down:
                    slots.append(Slot(len(slots), number, DOWN, self.run_of_cells(r, c, 1, 0)))
        return slots

    def pattern(self, slot):
        """The fixed letters of a slot, e.g. ('C', None, 'T') means C _ T."""
        return tuple(None if self.cells[r][c] == EMPTY else self.cells[r][c] for r, c in slot.cells)


class CSP:
    """Variables = slots.  Domains = words.  Constraints = crossings + no repeated word."""

    def __init__(self, grid, index):
        self.grid = grid
        self.index = index                           # a WordIndex (see parser.py)
        self.slots = grid.extract_slots()
        self.neighbors = self.find_crossings()       # slot id -> list of Crossing
        # Starting words of each slot: right length, and matching any fixed letters.
        self.start_domains = {s.id: index.candidates(s.length, grid.pattern(s)) for s in self.slots}

    def find_crossings(self):
        slots_at_cell = {}                           # cell -> [(slot id, position in slot), ...]
        for slot in self.slots:
            for pos, cell in enumerate(slot.cells):
                slots_at_cell.setdefault(cell, []).append((slot.id, pos))

        neighbors = {slot.id: [] for slot in self.slots}
        for entries in slots_at_cell.values():
            if len(entries) == 2:                    # an Across and a Down meet here
                (a, i), (b, j) = entries
                neighbors[a].append(Crossing(b, i, j))
                neighbors[b].append(Crossing(a, j, i))
        return neighbors

    def initial_domains(self):
        """A fresh copy of the starting words (the solver changes its own copy)."""
        return {slot_id: set(words) for slot_id, words in self.start_domains.items()}

    def cell_letters(self, assignment):
        """The grid with the chosen words written in."""
        cells = [row[:] for row in self.grid.cells]
        for slot_id, word in assignment.items():
            for (r, c), letter in zip(self.slots[slot_id].cells, word):
                cells[r][c] = letter
        return cells

    def violations(self, assignment):
        """Independent answer checker. Returns a list of problems; an empty list means valid."""
        problems = []
        for slot in self.slots:
            if slot.id not in assignment:
                problems.append(f"{slot.label} is unassigned")
        for slot_id, word in assignment.items():
            slot = self.slots[slot_id]
            if len(word) != slot.length:
                problems.append(f"{slot.label}: {word} has the wrong length")
                continue
            if word not in self.index:
                problems.append(f"{slot.label}: {word} is not in the word list")
            for letter, fixed in zip(word, self.grid.pattern(slot)):
                if fixed is not None and letter != fixed:
                    problems.append(f"{slot.label}: {word} contradicts a fixed letter")
                    break
            for crossing in self.neighbors[slot_id]:
                other = assignment.get(crossing.other)
                if other is None or crossing.other < slot_id:      # report each crossing once
                    continue
                if word[crossing.my_pos] != other[crossing.their_pos]:
                    problems.append(f"{slot.label} x {self.slots[crossing.other].label}: letters differ")
        for word, count in Counter(assignment.values()).items():
            if count > 1:
                problems.append(f"{word} is used {count} times")
        return problems


@dataclass
class SearchStats:
    """What we report after one solver run.

    nodes_assigned      how many times a word was placed in a slot
    backtracks          how many times a placed word had to be undone
    consistency_checks  how many words were tested against a rule
    timeout_hit         True if the time limit stopped the search
    (solved False and timeout_hit False means the search finished: no solution exists.)
    """
    mode: str = ""
    solved: bool = False
    runtime_sec: float = 0.0
    nodes_assigned: int = 0
    backtracks: int = 0
    consistency_checks: int = 0
    timeout_hit: bool = False
    assignment: dict = field(default_factory=dict)            # slot id -> word (if solved)
    deepest_assignment: dict = field(default_factory=dict)    # most slots filled at one time

    @property
    def status(self):
        if self.solved:
            return "solved"
        return "timeout" if self.timeout_hit else "unsatisfiable"
