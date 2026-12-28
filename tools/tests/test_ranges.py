import itertools
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from hearsay_ranges import (  # noqa: E402
    GRADES,
    SPAN,
    effective_offsets,
    grade_of,
    grade_range,
    range_text,
    range_words,
)

COMBOS = list(itertools.product(range(6), (1, 2, 2.5, 3, 3.5), range(3), range(2)))


class TestRanges(unittest.TestCase):
    def test_bands(self):
        cases = {0: 0, 4: 0, 5: 1, 8: 1, 9: 2, 12: 2, 13: 3, 16: 3, 17: 4, 20: 4, 21: 5, 100: 5}
        for value, grade in cases.items():
            self.assertEqual(grade_of(value), grade, value)

    def test_grades(self):
        self.assertEqual(GRADES, ["F", "D", "C", "B", "A", "S"])

    def test_truth(self):
        for g, c, o, b in COMBOS:
            low, high = grade_range(g, c, o, b)
            self.assertTrue(low <= g <= high, (g, c, o, b, low, high))

    def test_width(self):
        for g, c, o, b in COMBOS:
            low, high = grade_range(g, c, o, b)
            self.assertEqual(high - low + 1, SPAN[c], (g, c, o, b))

    def test_bounds(self):
        for g, c, o, b in COMBOS:
            low, high = grade_range(g, c, o, b)
            self.assertTrue(0 <= low <= high <= 5, (g, c, o, b))

    def test_nesting(self):
        for g, o, b in itertools.product(range(6), range(3), range(2)):
            r1, r2, r3 = (grade_range(g, c, o, b) for c in (1, 2, 3))
            self.assertTrue(r1[0] <= r2[0] and r2[1] <= r1[1], (g, o, b, r1, r2))
            self.assertTrue(r2[0] <= r3[0] and r3[1] <= r2[1], (g, o, b, r2, r3))

    def test_not_centered(self):
        for c in (1, 2):
            for g in range(1, 5):
                positions = {g - grade_range(g, c, o, b)[0] for o in range(3) for b in range(2)}
                self.assertGreater(len(positions), 1, (c, g, positions))

    def test_effective_offsets(self):
        self.assertEqual(effective_offsets(0, 0, 1), (1, 1))
        self.assertEqual(effective_offsets(2, 1, 4), (0, 1))
        for o, b, f in itertools.product(range(3), range(2), range(1, 8)):
            o3e, be = effective_offsets(o, b, f)
            self.assertIn(o3e, range(3))
            self.assertIn(be, range(2))

    def test_text(self):
        self.assertEqual(range_text(1, 3), "#DIE1 #weak D#!-#P B#!#!")
        self.assertEqual(range_text(2, 2), "#DIE1 C#!")
        self.assertEqual(range_text(4, 5), "#DIE1 #color_goldy_yellow A#!-#color_porple S#!#!")
        self.assertEqual(range_text(0, 0), "#DIE1 #weak F#!#!")

    def test_words(self):
        self.assertEqual(range_words(2, 3), "between Average and Good")
        self.assertEqual(range_words(3, 3), "Good")
        self.assertEqual(range_words(5, 5), "Exceptional")
        self.assertEqual(range_words(0, 2), "between Terrible and Average")


if __name__ == "__main__":
    unittest.main()
