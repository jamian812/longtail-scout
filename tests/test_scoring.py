import os
import sys
import unittest
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from longtail.scoring import score_pool, authority_flags, verdict  # noqa: E402


def pool(liq=200_000, vol=150_000, buys=400, sells=350, fdv=1_000_000, chg=12.0, age_h=30):
    created = (datetime.now(timezone.utc) - timedelta(hours=age_h)).isoformat()
    return {"reserve_in_usd": str(liq), "volume_usd": {"h24": str(vol)},
            "transactions": {"h24": {"buys": buys, "sells": sells, "buyers": 120, "sellers": 100}},
            "fdv_usd": str(fdv), "price_change_percentage": {"h24": str(chg)},
            "pool_created_at": created}


class TestScoring(unittest.TestCase):
    def test_healthy_pool_scores_high(self):
        s, flags, _ = score_pool(pool())
        self.assertGreaterEqual(s, 65)
        self.assertEqual(verdict(s, []), "WATCHLIST")

    def test_thin_parabolic_pool_flagged(self):
        s, flags, _ = score_pool(pool(liq=500, vol=200, buys=9, sells=0, fdv=5_000_000, chg=900))
        self.assertTrue(any("thin" in f for f in flags))
        self.assertTrue(any("parabolic" in f for f in flags))
        self.assertEqual(verdict(s, []), "AVOID")

    def test_live_mint_authority_is_hard_flag(self):
        flags, _ = authority_flags({"is_mint": True, "mint_authority": "ABC", "freeze_authority": None})
        self.assertTrue(any("mint authority" in f for f in flags))
        self.assertEqual(verdict(90, flags), "AVOID")

    def test_renounced_authorities_are_clean(self):
        flags, notes = authority_flags({"is_mint": True, "mint_authority": None, "freeze_authority": None})
        self.assertEqual(flags, [])
        self.assertEqual(len(notes), 2)

    def test_missing_mint_flagged(self):
        flags, _ = authority_flags(None)
        self.assertTrue(flags)


if __name__ == "__main__":
    unittest.main()
