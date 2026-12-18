import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from assemble_u8_readback import assemble, BASES, SIZE
class ReadbackTest(unittest.TestCase):
    def setUp(self):
        self.base=BASES['flash'];self.data=bytes(i%256 for i in range(SIZE));self.lines=[f'Addr:0x{self.base+i:08X},U8:{b}' for i,b in enumerate(self.data)]
    def test_complete(self):self.assertEqual(assemble('\r\n'.join(reversed(self.lines)),self.base),self.data)
    def test_missing(self):
        with self.assertRaises(ValueError):assemble('\n'.join(self.lines[:-1]),self.base)
    def test_conflict(self):
        with self.assertRaises(ValueError):assemble('\n'.join(self.lines+[f'Addr:0x{self.base:08X},U8:1']),self.base)
    def test_bad_value(self):
        with self.assertRaises(ValueError):assemble('\n'.join(self.lines+[f'Addr:0x{self.base:08X},U8:256']),self.base)
    def test_outside(self):
        with self.assertRaises(ValueError):assemble('\n'.join(self.lines+[f'Addr:0x{self.base+SIZE:08X},U8:0']),self.base)
if __name__=='__main__':unittest.main()
