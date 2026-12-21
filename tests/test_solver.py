import unittest
from pathlib import Path

from crossword_solver.models import CSP
from crossword_solver.parser import WordIndex, load_grid, load_wordlist, parse_grid_text
from crossword_solver.solver import ALGORITHMS, solve

ROOT = Path(__file__).resolve().parents[1]


class DemoSolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = load_grid(str(ROOT / "data" / "demo_puzzle.txt"))
        words = load_wordlist(str(ROOT / "data" / "demo_wordlist.txt"), limit="full")
        cls.index = WordIndex.from_wordlist(words)
        cls.csp = CSP(cls.grid, cls.index)

    def test_demo_has_four_slots(self):
        self.assertEqual(len(self.csp.slots), 4)

    def test_every_mode_finds_valid_solution(self):
        for mode in ALGORITHMS:
            with self.subTest(mode=mode):
                stats = solve(self.csp, mode=mode, timeout=5)
                self.assertTrue(stats.solved, f"{mode} returned {stats.status}")
                self.assertEqual(self.csp.violations(stats.assignment), [])

    def test_prefilled_letters_are_kept(self):
        grid = load_grid(str(ROOT / "data" / "prefilled_puzzle_5x5.txt"))
        csp = CSP(grid, self.index)
        stats = solve(csp, mode="LCV_MRV_DEG_FC", timeout=5)
        self.assertTrue(stats.solved)
        self.assertEqual(csp.violations(stats.assignment), [])

    def test_no_solution_is_reported(self):
        # Two crossing 3-letter slots but only words that cannot share a letter.
        grid = parse_grid_text("___\n_##\n_##")
        csp = CSP(grid, WordIndex(["CAT", "DOG"]))
        for mode in ALGORITHMS:
            with self.subTest(mode=mode):
                stats = solve(csp, mode=mode, timeout=5)
                self.assertFalse(stats.solved)
                self.assertEqual(stats.status, "unsatisfiable")

    def test_same_word_is_not_used_twice(self):
        # Two separate 2-letter slots but only one word available.
        grid = parse_grid_text("__\n##\n__")
        csp = CSP(grid, WordIndex(["AM"]))
        stats = solve(csp, mode="BT", timeout=5)
        self.assertFalse(stats.solved)


if __name__ == "__main__":
    unittest.main()
