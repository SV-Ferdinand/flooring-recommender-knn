import unittest

from src.recommender import (ROOM_REQUIREMENTS, ROOM_RULES, apply_hard_filter,
                             check_room, load_catalog)


class RoomRulesTest(unittest.TestCase):
    df = load_catalog()

    def test_check_room_agrees_with_filter(self):
        for room in ROOM_REQUIREMENTS:
            # no durability or budget limit, so only the room rules apply
            allowed = set(apply_hard_filter(self.df, room, 0, 10**9, 0)["Nama_Material"])
            for _, row in self.df.iterrows():
                with self.subTest(room=room, material=row["Nama_Material"]):
                    self.assertEqual(check_room(row, room) == [], row["Nama_Material"] in allowed)

    def test_room_order_and_text_unchanged(self):
        self.assertEqual(list(ROOM_RULES.items()), [
            ("Kamar Mandi", "WR >= 8 and SR >= 8"),
            ("Dapur", "WR >= 7"),
            ("Garasi", "TR >= 8 and D >= 8"),
            ("Teras", "WR >= 7 and SR >= 7 and Outdoor_OK == 1"),
            ("Kamar Utama", "Hanya syarat durabilitas minimum"),
            ("Ruang Tamu", "Hanya syarat durabilitas minimum"),
        ])

    def test_reasons(self):
        material = {"WR": 6, "SR": 8, "TR": 9, "D": 9, "Outdoor_OK": 0}
        self.assertEqual(check_room(material, "Kamar Mandi"), ["WR 6, perlu ≥ 8"])
        self.assertEqual(check_room(material, "Teras"),
                         ["WR 6, perlu ≥ 7", "Tidak untuk area outdoor"])
        self.assertEqual(check_room(material, "Ruang Tamu"), [])

    def test_unknown_room_is_rejected(self):
        with self.assertRaises(KeyError):
            check_room(self.df.iloc[0], "Gudang")


if __name__ == "__main__":
    unittest.main()
