import sys, unittest, tempfile, json
from unittest.mock import patch
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from fetch_nict_fof2 import parse, candidate, safe_url, station_for, run
NOW=datetime(2026,12,14,tzinfo=timezone.utc)
class NICTAuto(unittest.TestCase):
    def test_utc(self):
        d=parse('station,time_utc,fof2_mhz\nKOKUBUNJI,2026-12-13T00:30:00Z,8.2\n','KOKUBUNJI',NOW)
        self.assertEqual(list(d.values()),[8.2])
    def test_jst(self):
        d=parse('date,jst,foF2(MHz)\n2026-12-13,09:30,7.3\n','WAKKANAI',NOW)
        self.assertEqual(next(iter(d)).hour,0)
    def test_wrong_station(self):
        with self.assertRaises(ValueError):parse('station,time_utc,fof2_mhz\nYAMAGAWA,2026-12-13T00:30:00Z,8.2','KOKUBUNJI',NOW)
    def test_unverified_format(self):
        for s in ['<html>foF2</html>','date,foF2\n2026-12-13,8.2','time_utc,fof2_mhz\n2027-01-01T00:00:00Z,8.2']:
            with self.assertRaises(ValueError):parse(s,'KOKUBUNJI',NOW)
    def test_url(self):
        self.assertTrue(safe_url('https://wdc.nict.go.jp/a'))
        self.assertFalse(safe_url('https://wdc.nict.go.jp.evil.com/a'))
        self.assertFalse(safe_url('http://wdc.nict.go.jp/a'))
    def test_candidate(self):
        self.assertEqual(candidate('https://wdc.nict.go.jp/Kokubunji/202612.txt','',{(2026,12)}),'KOKUBUNJI')
        self.assertIsNone(candidate('https://wdc.nict.go.jp/Kokubunji/202512.txt','',{(2026,12)}))
    def test_invalid_value(self):
        with self.assertRaises(ValueError):parse('time_utc,fof2_mhz\n2026-12-13T00:30:00Z,999','KOKUBUNJI',NOW)
    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);url='https://wdc.nict.go.jp/Kokubunji/202612.txt'
            with patch('fetch_nict_fof2.discover',return_value=({url:'KOKUBUNJI'},[])), patch('fetch_nict_fof2.download',return_value='time_utc,fof2_mhz\n2026-12-13T00:30:00Z,8.2'), patch('fetch_nict_fof2.time.sleep'):
                result=run(root/'import',root/'report.json',NOW,32)
            self.assertEqual(result['status'],'PARTIAL')
            self.assertIn('KOKUBUNJI,2026-12-13T00:30:00Z,8.2,NICT_auto_archive',(root/'import/NICT_auto_KOKUBUNJI.csv').read_text())
            self.assertFalse((root/'import/NICT_auto_OKINAWA.csv').exists())
            self.assertEqual(json.loads((root/'report.json').read_text())['stations']['KOKUBUNJI']['valid_rows'],1)
    def test_discovery_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with patch('fetch_nict_fof2.discover',side_effect=RuntimeError):
                result=run(root/'import',root/'report.json',NOW,32)
            self.assertEqual(result['status'],'AWAITING_VERIFIED_NUMERIC_SOURCE')
            self.assertEqual(list((root/'import').glob('*.csv')),[])
if __name__=='__main__':unittest.main()
