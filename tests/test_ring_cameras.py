import unittest
from itertools import combinations

from experiments.observers import ring_cameras as rc


class RingCameraTests(unittest.TestCase):
    def test_patterns_by_direct_motion(self):
        for m in (3, 5, 7):
            optimal = set()
            for ones in combinations(range(2 * m), m):
                w = tuple(int(i in ones) for i in range(2 * m))
                occupied = {(i + 2 * b - 1) % (2 * m) for i, b in enumerate(w)}
                self.assertGreaterEqual(len(occupied), m + 1)
                if len(occupied) == m + 1:
                    optimal.add(w)
            self.assertEqual(len(optimal), 2 * m * m)
            self.assertEqual(optimal, set(rc.patterns(m)))

    def test_fixed(self):
        self.assertEqual(rc.fixed(5), (8, {2, 3, 4}))
        for m in range(3, 20, 2):
            self.assertEqual(rc.fixed(m), rc.prediction(m))

    def test_all_short_walks(self):
        for m in (3, 5, 7):
            self.assertFalse(rc.small_route_exists(m))

    def test_detours(self):
        for m in range(9, 32, 2):
            route = rc.detours(m)
            self.assertEqual(len(route), m - 1)
            for path in zip(*route):
                self.assertTrue(all(abs(i - j) <= 1 for i, j in zip(path, path[1:])))
            self.assertEqual(len(rc.histories(rc.patterns(m), route)), 2 * m * m)

    def test_first_success_by_direct_motion(self):
        movies = set()
        for word in rc.patterns(9):
            positions = list(range(18))
            movie = []
            for pair in rc.detours(9):
                positions = [(i + 2 * b - 1) % 18 for i, b in zip(positions, word)]
                movie.extend(i % 18 not in positions for i in pair)
            self.assertEqual({tuple(movie)}, rc.histories([word], rc.detours(9)))
            movies.add(tuple(movie))
        self.assertEqual(len(movies), 162)
        self.assertEqual(movies, rc.histories(rc.patterns(9), rc.detours(9)))
