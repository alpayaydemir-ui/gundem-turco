"""yetki_al.py: GitHub'a yazılacak değerler (ağ/anahtar gerekmez)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "araclar"))
import yetki_al  # noqa: E402


class Secretlar(unittest.TestCase):
    def test_uc_deger_ve_eksikte_hata(self):
        ist = {"installed": {"client_id": "a", "client_secret": "b"}}
        self.assertEqual(yetki_al.secretlar(ist, "c"), {"YT_CLIENT_ID": "a", "YT_CLIENT_SECRET": "b", "YT_REFRESH_TOKEN": "c"})
        with self.assertRaisesRegex(RuntimeError, "YT_REFRESH_TOKEN"):
            yetki_al.secretlar(ist, None)


if __name__ == "__main__":
    unittest.main()
