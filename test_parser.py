import unittest

from parser import parse


class ParseTests(unittest.TestCase):
    def test_food(self):
        self.assertEqual(parse("spent 40 cedis on waakye"), [(40.0, "waakye", "Food")])

    def test_two_expenses(self):
        amounts = [row[0] for row in parse("40 cedis on waakye and 5 cedis trotro")]
        self.assertEqual(amounts, [40.0, 5.0])

    def test_spoken_number(self):
        self.assertEqual(parse("forty cedis on waakye")[0][0], 40.0)

    def test_no_amount(self):
        self.assertEqual(parse("hello there"), [])


if __name__ == "__main__":
    unittest.main()
