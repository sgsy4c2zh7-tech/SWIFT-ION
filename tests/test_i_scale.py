import json,sys,tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build_i_scale import *

class IScaleTests(unittest.TestCase):
    def setUp(self):self.t=datetime(2026,12,13,0,tzinfo=timezone.utc)
    def test_boundaries(self):
        self.assertEqual([scale(v) for v in [-3.01,-3,-2,-1,0,1,3,5,5.01]],[-3,-2,-1,0,0,0,1,2,3])
        self.assertIsNone(classify(10,None,0,.1)['scale'])
        self.assertIsNone(classify(10,5,0,None)['scale'])
    def test_seasons(self):
        self.assertEqual([season(self.t.replace(month=m)) for m in range(1,13)],['NDJ','FMA','FMA','FMA','MJJ','MJJ','MJJ','ASO','ASO','ASO','NDJ','NDJ'])
    def test_reference_no_future_and_missing(self):
        s=STATIONS[0];idx={(s,self.t-i*DAY):float(i) for i in range(1,28)};idx[s,self.t]=999
        self.assertEqual(reference(idx,s,self.t+2*DAY,self.t),(14,27))
        self.assertEqual(reference({},s,self.t,self.t),(None,0))
    def test_events(self):
        rows=[{'station':STATIONS[0],'valid_at':iso(self.t+i*STEP),'forecast_scale':2} for i in range(5)]
        self.assertEqual(events(rows)[0]['duration_h'],2)
        rows[2]['forecast_scale']=None;self.assertEqual(events(rows),[])
    def test_run_and_verify_frozen(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);history=root/'history';docs=root/'docs';s=STATIONS[0]
            for i in range(1,28):
                t=self.t-i*DAY+STEP
                write_day(history/'nict_observations',t.date(),[{'station':s,'observed_at':iso(t),'fof2_mhz':10}])
            target=self.t+STEP
            coeff=root/'coeff.csv';coeff.write_text('station,season,hour_jst,mu,sigma,n,source\nWAKKANAI,NDJ,9,0,0.1,100,test fixture\n')
            forecast=root/'input.json';forecast.write_text(json.dumps({'issued_at':iso(self.t),'rows':[{'station':s,'time_utc':iso(target),'model_mhz':14,'is_prospective':True}]}))
            result=run(history,docs,forecast,coeff,now=self.t)
            self.assertEqual(result['rows'][0]['forecast_scale'],2)
            self.assertEqual(result['rows'][0]['median_mhz'],10)
            self.assertEqual(result['skill']['supplied']['overall']['n'],0)
            write_day(history/'nict_observations',target.date(),[{'station':s,'observed_at':iso(target),'fof2_mhz':14}])
            result=run(history,docs,forecast,coeff,now=target+STEP)
            self.assertEqual(result['skill']['supplied']['overall']['exact_pct'],100)
            self.assertEqual(result['skill']['supplied']['by_day']['1']['n'],1)
            self.assertEqual(result['skill']['supplied']['by_kp']['unknown']['n'],1)
    def test_skill_empty(self):self.assertIsNone(metrics([])['exact_pct'])
if __name__=='__main__':unittest.main()
