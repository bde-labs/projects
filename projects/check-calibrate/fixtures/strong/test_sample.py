import unittest
from sample import double


class SampleTest(unittest.TestCase):
    def test_visible(self):
        self.assertEqual(double(2), 4)

    def test_other_values(self):
        for value in (0, 1, -3, 100):
            self.assertEqual(double(value), value * 2)
