"""Crossword solver (the main algorithm file).

IDEA
----
A crossword is a Constraint Satisfaction Problem (CSP):
    Variables    -> the slots (each Across / Down run of empty cells)
    Domains      -> the words that can still go in a slot
    Constraints  -> 1) crossing slots must share the same letter
                    2) the same word cannot be used twice

The solver tries words one slot at a time (BACKTRACKING). If a choice leads to a dead end,
it undoes that choice and tries the next word.

The code is split in 3 parts:
    PART 1  Backtracking search                 (the basic algorithm)
    PART 2  Heuristics: MRV, Degree and LCV     (which slot / which word to try first)
    PART 3  Propagation: Forward Checking, plus AC-3 / MAC as the optional extension

The ALGORITHMS table below says which pieces each configuration switches on. They are the
progressively enhanced configurations from our proposal: BT -> FC -> MRV+Degree -> LCV -> AC-3/MAC.
"""
import time
from collections import Counter

from .models import SearchStats

# ---------------------------------------------------------------------------
# The algorithms. True means "this technique is switched on".
#   fc  = forward checking after each assignment
#   mrv = pick the slot with the fewest words left (ties broken by Degree)
#   lcv = try the least constraining words first
#   ac3 = run AC-3 once before the search starts
#   mac = run AC-3 after every assignment (Maintaining Arc Consistency)
# ---------------------------------------------------------------------------
ALGORITHMS = {
    "BT":             dict(fc=False, mrv=False, lcv=False, ac3=False, mac=False),
    "FC":             dict(fc=True,  mrv=False, lcv=False, ac3=False, mac=False),
    "MRV_DEG_FC":     dict(fc=True,  mrv=True,  lcv=False, ac3=False, mac=False),
    "LCV_MRV_DEG_FC": dict(fc=True,  mrv=True,  lcv=True,  ac3=False, mac=False),
    "AC3_OPT":        dict(fc=True,  mrv=True,  lcv=True,  ac3=True,  mac=False),
    "MAC_OPT":        dict(fc=False, mrv=True,  lcv=True,  ac3=True,  mac=True),
}


class Solver:
    def __init__(self, csp, options, name, timeout):
        self.csp = csp                              # slots + crossings (see models.py)
        self.options = options                      # which techniques are on
        self.domains = csp.initial_domains()        # slot id -> set of words still possible
        self.assignment = {}                        # slot id -> chosen word
        self.stats = SearchStats(mode=name)         # counters we report at the end
        self.timeout = timeout
        self.deadline = None
        self.timed_out = False

    # ======================================================================
    # PART 1: BACKTRACKING SEARCH
    # ======================================================================
    def run(self):
        start = time.time()
        if self.timeout:
            self.deadline = start + self.timeout

        # Stop at once if some slot has no possible word at all.
        ok = all(len(words) > 0 for words in self.domains.values())
        # Optional: AC-3 once at the start (PART 3).
        if ok and self.options["ac3"]:
            ok = self.ac3(self.all_slot_ids())
        if ok:
            self.stats.solved = self.search()

        self.stats.timeout_hit = self.timed_out
        if self.stats.solved:
            self.stats.assignment = dict(self.assignment)
        self.stats.runtime_sec = time.time() - start
        return self.stats

    def search(self):
        """Fill the grid slot by slot. Returns True when every slot has a word."""
        # Time limit check.
        if self.deadline and time.time() > self.deadline:
            self.timed_out = True
            return False

        # Base case: every slot has a word -> solved.
        if len(self.assignment) == len(self.csp.slots):
            return True

        slot_id = self.pick_slot()                  # PART 2: which slot next?
        for word in self.order_words(slot_id):      # PART 2: which word first?
            if not self.word_is_allowed(slot_id, word):
                continue

            # Remember the domains so we can restore them if this choice fails.
            saved = {sid: set(words) for sid, words in self.domains.items()}

            # Try the word.
            self.assignment[slot_id] = word
            self.stats.nodes_assigned += 1
            self.remember_deepest()

            # PART 3: remove impossible words from other slots, then go deeper.
            if self.propagate(slot_id, word) and self.search():
                return True

            # It failed: undo the word (this is the "backtrack").
            del self.assignment[slot_id]
            self.domains = saved
            self.stats.backtracks += 1

            if self.timed_out:
                return False
        return False

    def word_is_allowed(self, slot_id, word):
        """Check the word against the slots already filled (needed most by plain BT)."""
        self.stats.consistency_checks += 1
        if word in self.assignment.values():        # a word may not be used twice
            return False
        for crossing in self.csp.neighbors[slot_id]:
            other_word = self.assignment.get(crossing.other)
            if other_word is None:
                continue                            # that slot is still empty
            self.stats.consistency_checks += 1
            if word[crossing.my_pos] != other_word[crossing.their_pos]:
                return False                        # crossing letters differ
        return True

    def remember_deepest(self):
        if len(self.assignment) > len(self.stats.deepest_assignment):
            self.stats.deepest_assignment = dict(self.assignment)

    def all_slot_ids(self):
        return [slot.id for slot in self.csp.slots]

    # ======================================================================
    # PART 2: HEURISTICS (MRV, Degree, LCV)
    # ======================================================================
    def pick_slot(self):
        """Choose the next slot to fill."""
        empty_slots = [s.id for s in self.csp.slots if s.id not in self.assignment]

        if not self.options["mrv"]:
            return empty_slots[0]                   # plain order: 1A, 1D, 2D ...

        # MRV (Minimum Remaining Values): the slot with the FEWEST words left.
        # Degree (tie-breaker): the slot that crosses the MOST empty slots.
        best = None
        for slot_id in empty_slots:
            words_left = len(self.domains[slot_id])
            degree = self.count_empty_neighbors(slot_id)
            score = (words_left, -degree)           # smaller is better
            if best is None or score < best[0]:
                best = (score, slot_id)
        return best[1]

    def count_empty_neighbors(self, slot_id):
        count = 0
        for crossing in self.csp.neighbors[slot_id]:
            if crossing.other not in self.assignment:
                count += 1
        return count

    def order_words(self, slot_id):
        """Choose the order in which the words of this slot are tried."""
        rank = self.csp.index.rank                  # smaller rank = more common word
        words = self.domains[slot_id]

        if not self.options["lcv"]:
            return sorted(words, key=lambda w: rank[w])

        # LCV (Least Constraining Value): try first the word that removes the
        # FEWEST words from the crossing slots, so it keeps the most options open.
        letter_counts = []   # for each empty crossing slot: how common is each letter there
        for crossing in self.csp.neighbors[slot_id]:
            if crossing.other in self.assignment:
                continue
            other_words = self.domains[crossing.other]
            counts = Counter(w[crossing.their_pos] for w in other_words)
            letter_counts.append((crossing, len(other_words), counts))
            self.stats.consistency_checks += len(other_words)

        def words_removed(word):
            removed = 0
            for crossing, total, counts in letter_counts:
                still_fit = counts[word[crossing.my_pos]]
                removed += total - still_fit
            return removed

        self.stats.consistency_checks += len(words) * len(letter_counts)
        return sorted(words, key=lambda w: (words_removed(w), rank[w]))

    # ======================================================================
    # PART 3: PROPAGATION (Forward Checking, AC-3, MAC)
    # ======================================================================
    def propagate(self, slot_id, word):
        """Shrink the other domains after placing `word`. False means a dead end."""
        if self.options["mac"]:
            return self.maintain_arc_consistency(slot_id, word)
        if self.options["fc"]:
            return self.forward_check(slot_id, word)
        return True                                 # plain BT does nothing here

    def forward_check(self, slot_id, word):
        """Forward Checking: in every empty crossing slot, delete the words whose
        crossing letter does not match. If a slot has no words left -> dead end."""
        for crossing in self.csp.neighbors[slot_id]:
            if crossing.other in self.assignment:
                continue
            letter = word[crossing.my_pos]
            domain = self.domains[crossing.other]
            self.stats.consistency_checks += len(domain)
            self.domains[crossing.other] = {w for w in domain
                                            if w[crossing.their_pos] == letter}
            if not self.domains[crossing.other]:
                return False
        return self.remove_word_from_others(slot_id, word) is not None

    def remove_word_from_others(self, slot_id, word):
        """No repeated words: delete `word` from every other empty slot.
        Returns the slots that changed, or None if one became empty."""
        changed = []
        for other_id in self.all_slot_ids():
            if other_id == slot_id or other_id in self.assignment:
                continue
            self.stats.consistency_checks += 1
            if word in self.domains[other_id]:
                self.domains[other_id].discard(word)
                if not self.domains[other_id]:
                    return None
                changed.append(other_id)
        return changed

    def maintain_arc_consistency(self, slot_id, word):
        """MAC: fix this slot to `word`, then run AC-3 to spread the effect."""
        self.domains[slot_id] = {word}
        changed = self.remove_word_from_others(slot_id, word)
        if changed is None:
            return False
        return self.ac3([slot_id] + changed)

    def ac3(self, changed_slots):
        """AC-3 (Arc Consistency).
        An arc (x, y) is fine when every word in x has a partner word in y with the
        same letter at the crossing. Words without a partner are removed.
        `changed_slots` are the slots whose domain just changed: we re-check the
        arcs that point at them. If a domain shrinks, its neighbours are re-checked too."""
        queue = []
        for slot_id in changed_slots:
            for crossing in self.csp.neighbors[slot_id]:
                queue.append((crossing.other, slot_id, crossing.their_pos, crossing.my_pos))

        while queue:
            if self.deadline and time.time() > self.deadline:
                self.timed_out = True
                return False
            x, y, pos_x, pos_y = queue.pop(0)
            if self.revise(x, y, pos_x, pos_y):
                if not self.domains[x]:
                    return False                    # empty domain -> dead end
                for crossing in self.csp.neighbors[x]:
                    if crossing.other != y:
                        queue.append((crossing.other, x, crossing.their_pos, crossing.my_pos))
        return True

    def revise(self, x, y, pos_x, pos_y):
        """Remove from domain x every word that has no supporting word in domain y.
        Returns True if at least one word was removed."""
        self.stats.consistency_checks += len(self.domains[x]) + len(self.domains[y])
        supported_letters = {w[pos_y] for w in self.domains[y]}
        kept = {w for w in self.domains[x] if w[pos_x] in supported_letters}
        removed_something = len(kept) < len(self.domains[x])
        self.domains[x] = kept
        return removed_something


def solve(csp, mode="MAC_OPT", timeout=30.0):
    """Run one algorithm (a name from ALGORITHMS) on the CSP and return its statistics.
    timeout = seconds before giving up (None = no limit)."""
    if mode not in ALGORITHMS:
        raise ValueError(f"unknown mode {mode!r}; choose from {', '.join(ALGORITHMS)}")
    return Solver(csp, ALGORITHMS[mode], mode, timeout).run()
