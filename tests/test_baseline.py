import gzip
import json
import re
import unittest

from tests.baseline_cases import BASELINE, build


def normalise(data):
    """Ignore only the thousands separator in Rupiah text (Rp52,500 == Rp52.500)."""
    for case in data:
        for row in case["results"]:
            for key in ("pros", "cons"):
                row[key] = [re.sub(r"(?<=\d),(?=\d{3})", ".", text) for text in row[key]]
    return data


class BaselineTest(unittest.TestCase):
    def test_outputs_match_baseline(self):
        expected = normalise(json.loads(gzip.decompress(BASELINE.read_bytes())))
        actual = normalise(build())
        self.assertEqual(len(actual), len(expected))
        for got, want in zip(actual, expected):
            with self.subTest(**want["params"]):
                self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
