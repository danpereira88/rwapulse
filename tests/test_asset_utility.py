import unittest
from explore.asset_utility import decode_addresses,words,addr,decimal_amount,ratio,timing,summarize
from decimal import Decimal
class UtilityTests(unittest.TestCase):
    def test_array(self):
        raw=b"".join(x.to_bytes(32,"big") for x in [32,2,1,2])
        self.assertEqual(decode_addresses(raw),["0x"+"0"*39+"1","0x"+"0"*39+"2"])
    def test_invalid_array(self):
        with self.assertRaises(ValueError): decode_addresses(bytes(32))
    def test_decimal(self):
        self.assertEqual(decimal_amount(1234567,6),Decimal("1.234567"))
        with self.assertRaises(ValueError): decimal_amount(1,37)
    def test_no_zero_division(self):
        self.assertIsNone(ratio(1,0))
    def test_partial(self):
        r=summarize([{"supplied_usd":10,"collateral_enabled":True,"debt_usd":0}], [{"asset":"x"}],2)
        self.assertFalse(r["coverage_complete"])
        self.assertEqual(r["observed_collateral_enabled_supply_usd"],10)
    def test_utc(self):
        self.assertEqual(timing(0),"weekday_utc")
        self.assertEqual(timing(172800),"weekend_utc")
if __name__=="__main__": unittest.main()
