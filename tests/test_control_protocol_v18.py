"""Offline models only; no instrument access."""
import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from analyze_control_protocol_v18 import nplc_count, encode_split

class TestControlProtocol(unittest.TestCase):
    def test_line_frequency(self):
        self.assertEqual(nplc_count(1000,50),600)
        self.assertEqual(nplc_count(1000,60),500)
        self.assertEqual(nplc_count(100000,50),60000)
    def test_short_aperture(self):
        self.assertEqual(nplc_count(6,50),3)
        self.assertEqual(nplc_count(6,60),3)
        self.assertEqual(nplc_count(20,60),10)
    def test_split(self):
        self.assertEqual(encode_split(0xF7654321,0x92,0x93),(0x92654321,0x93000007))
        self.assertEqual(encode_split(0,0x8f,0x90),(0x8f000000,0x90000000))
    def test_invalid(self):
        with self.assertRaises(ValueError): nplc_count(1,49)
        with self.assertRaises(ValueError): nplc_count(-1,50)

if __name__=='__main__': unittest.main()
