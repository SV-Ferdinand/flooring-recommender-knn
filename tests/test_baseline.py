import gzip
import json
import re
import unittest

from tests.baseline_cases import BASELINE, build


def reword(text):
    """Map a baseline pros/cons sentence to its reviewed P2 wording (None = removed)."""
    text = re.sub(r"^(?:Sangat a|A)wet \(D=(\d+)\), ", r"Skor durabilitas D=\1, ", text)
    text = re.sub(r"^Perawatan harian mudah \(M=(\d+)\)\.", r"Skor kemudahan perawatan (M=\1).", text)
    text = re.sub(r"^Perawatan ekstra/berkala \(M=(\d+), .*", r"Skor kemudahan perawatan relatif rendah (M=\1).", text)
    if text.startswith("Material sintetis/resin"):
        return None
    if text == "Untuk outdoor wajib pakai sistem epoxy tahan UV.":
        return "Menurut dataset (belum diverifikasi): outdoor hanya untuk sistem tahan cuaca/UV."
    text = text.replace("kelembapan, genangan air, dan rayap.", "kelembapan dan genangan air.")
    for start in ("Sambungan nat", "Permukaan cenderung", "Batu alam", "Sensitif terhadap", "Rawan retak"):
        if text.startswith(start):
            return "Catatan umum kategori (belum terverifikasi): " + text[0].lower() + text[1:]
    return text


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
        for case in expected:
            for row in case["results"]:
                for key in ("pros", "cons"):
                    row[key] = [new for new in map(reword, row[key]) if new is not None]
        actual = normalise(build())
        self.assertEqual(len(actual), len(expected))
        for got, want in zip(actual, expected):
            with self.subTest(**want["params"]):
                self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
