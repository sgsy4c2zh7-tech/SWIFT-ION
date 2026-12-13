"""SWIFT-ION foF2 I-scale research extension; no fabricated or forecast reference observations."""
from __future__ import annotations
import argparse, csv, gzip, json, math, statistics as stats
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATIONS=('WAKKANAI','KOKUBUNJI','YAMAGAWA','OKINAWA')
DAY=timedelta(days=1); STEP=timedelta(minutes=30)
MIN_REF=20; MIN_CLIMATE=30

def dt(s):
    v=datetime.fromisoformat(str(s).replace('Z','+00:00'))
    if v.tzinfo is None: raise ValueError('timezone required')
    return v.astimezone(timezone.utc)
def iso(t): return t.isoformat().replace('+00:00','Z')
def num(x): return type(x) in (int,float) and math.isfinite(x)
def season(t): return ('NDJ','FMA','MJJ','ASO')[((t+timedelta(hours=9)).month+1)%12//3]
def hour(t): return (t+timedelta(hours=9)).hour

def scale(z):
    if not num(z): return None
    return 3 if z>5 else 2 if z>3 else 1 if z>1 else -3 if z<-3 else -2 if z<-2 else -1 if z<-1 else 0

def classify(v,ref,mu,sigma):
    p=(v/ref-1) if num(v) and v>0 and num(ref) and ref>0 else None
    z=(p-mu)/sigma if p is not None and num(mu) and num(sigma) and sigma>0 else None
    return {'deviation_pct': round(p*100,4) if p is not None else None,'z':round(z,5) if z is not None else None,'scale':scale(z)}

def read_day(folder, day):
    p=folder/(day.isoformat()+'.jsonl.gz')
    if not p.exists():return []
    with gzip.open(p,'rt',encoding='utf-8') as f:return [json.loads(l) for l in f if l.strip()]
def write_day(folder,day,rows):
    folder.mkdir(parents=True,exist_ok=True);p=folder/(day.isoformat()+'.jsonl.gz');tmp=p.with_suffix('.tmp')
    tmp.write_bytes(gzip.compress((''.join(json.dumps(r,allow_nan=False,separators=(',',':'))+'\n' for r in rows)).encode(),mtime=0));tmp.replace(p)
def days(a,b):
    for i in range((b-a).days+1): yield a+timedelta(days=i)

def obs_index(rows,cutoff):
    out={}
    for r in rows:
        try:
            t=dt(r['observed_at']);v=r['fof2_mhz'];s=r['station']
            if s in STATIONS and t<=cutoff and num(v) and .5<=v<=25:out[s,t]=v
        except (KeyError,TypeError,ValueError):continue
    return out

def reference(index,s,target,cutoff):
    # 27 most recent occurrences of the target UTC slot strictly before both target and issue.
    end=min(target,cutoff); t=end.replace(hour=target.hour,minute=target.minute,second=0,microsecond=0)
    if t>=end:t-=DAY
    vals=[index.get((s,t-i*DAY)) for i in range(27)]; vals=[v for v in vals if v is not None]
    return (stats.median(vals) if len(vals)>=MIN_REF else None,len(vals))

def climatology(index,cutoff):
    # Provisional distribution of rolling relative deviations, hourly JST, season & station.
    groups=defaultdict(list)
    for (s,t),v in index.items():
        if t>=cutoff or t.minute or t.second or t.microsecond:continue
        ref,n=reference(index,s,t,t)
        if ref is not None:groups[s,season(t),hour(t)].append(v/ref-1)
    return {k:(stats.mean(v),stats.pstdev(v),len(v),'SWIFT_ION_PROVISIONAL') for k,v in groups.items() if len(v)>=MIN_CLIMATE and stats.pstdev(v)>1e-6}

def load_coefficients(path):
    # Operator-supplied externally verified statistics; no assumption that they are official.
    if not path or not path.exists():return {}
    out={}
    with path.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            k=(r['station'],r['season'],int(r['hour_jst']));mu=float(r['mu']);sd=float(r['sigma']);n=int(r['n']);source=r['source'].strip()
            if k[0] not in STATIONS or k[1] not in ('NDJ','FMA','MJJ','ASO') or not 0<=k[2]<24 or not num(mu) or not num(sd) or sd<=0 or n<MIN_CLIMATE or not source or k in out:raise ValueError('invalid coefficient row')
            out[k]=(mu,sd,n,'SUPPLIED: '+source[:120])
    return out

def events(rows):
    result=[]
    for s in STATIONS:
        station=sorted((r for r in rows if r['station']==s),key=lambda r:r['valid_at'])
        for sign in (1,-1):
            for level in (2,3):
                run=[]
                def finish():
                    if len(run)>=5:result.append({'station':s,'direction':'positive' if sign==1 else 'negative','level':level,'start':run[0]['valid_at'],'end':run[-1]['valid_at'],'duration_h':(dt(run[-1]['valid_at'])-dt(run[0]['valid_at'])).total_seconds()/3600})
                for r in station:
                    z=r['forecast_scale']
                    if z is None or sign*z<level:
                        finish();run=[];continue
                    if run and dt(r['valid_at'])-dt(run[-1]['valid_at'])!=STEP:finish();run=[]
                    run.append(r)
                finish()
    return result

def metrics(rows):
    n=len(rows)
    def pct(a,b):return round(100*a/b,2) if b else None
    out={'n':n,'exact_pct':pct(sum(r['forecast_scale']==r['observed_scale'] for r in rows),n),'within1_pct':pct(sum(abs(r['forecast_scale']-r['observed_scale'])<=1 for r in rows),n)}
    for name,sgn in [('positive',1),('negative',-1)]:
        hit=sum(sgn*r['forecast_scale']>=2 and sgn*r['observed_scale']>=2 for r in rows);pred=sum(sgn*r['forecast_scale']>=2 for r in rows);obs=sum(sgn*r['observed_scale']>=2 for r in rows)
        out[name]={'hits':hit,'observed':obs,'forecast':pred,'detection_pct':pct(hit,obs),'false_alarm_pct':pct(pred-hit,pred)}
    return out

def run(history,docs,forecast_path,coeff_path=None,now=None):
    now=now or datetime.now(timezone.utc); source=json.loads(forecast_path.read_text());issued=dt(source['issued_at']);
    if issued>now:raise ValueError('future issue')
    cutoff=now.date()-364*DAY
    observations=[r for d in days(cutoff,now.date()) for r in read_day(history/'nict_observations',d)]
    idx=obs_index(observations,now); issue_idx={k:v for k,v in idx.items() if k[1]<issued}
    climate=climatology(issue_idx,issued);climate.update(load_coefficients(coeff_path));rows=[]
    for f in source['rows']:
        s=f['station'];t=dt(f['time_utc']);v=f['model_mhz']
        if s not in STATIONS or t.minute not in (0,30) or t.second:continue
        if t>issued+3*DAY:continue
        ref,n=reference(issue_idx,s,t,issued)
        mu,sd,cn,origin=climate.get((s,season(t),hour(t)),(None,None,0,'UNAVAILABLE'))
        future=issued<t<=issued+3*DAY and f.get('is_prospective') is True
        pred=classify(v if future else None,ref,mu,sd)
        actual=classify(idx.get((s,t)) if t<=now else None,ref,mu,sd)
        thresholds=[ref*(1+mu+k*sd) for k in (-3,-2,-1,1,3,5)] if ref is not None and sd is not None else None
        rows.append({'station':s,'valid_at':iso(t),'issued_at':iso(issued),'prospective':future,'model_mhz':v,'median_mhz':ref,'reference_n':n,'mu':mu,'sigma':sd,'climate_n':cn,'coefficient_source':origin,'thresholds_mhz':thresholds,'forecast_scale':pred['scale'],'forecast_z':pred['z'],'forecast_deviation_pct':pred['deviation_pct'],'observed_scale':actual['scale'],'observed_mhz':idx.get((s,t)) if t<=now else None})
    # Freeze original issue-time classification. One first issue per six-hour UTC bucket.
    folder=history/'i_scale_issues';old=read_day(folder,issued.date());bucket=issued.hour//6
    prospective=[r for r in rows if r['prospective'] and r['forecast_scale'] is not None and dt(r['valid_at'])>now]
    if prospective and not any(dt(x['issued_at']).hour//6==bucket for x in old):
        old.append({'issued_at':iso(issued),'published_at':iso(now),'rows':prospective});write_day(folder,issued.date(),old)
    # Score once per station/target/lead-day; first issued candidate is retained. No retrospective issue fabrication.
    scores=history/'i_scale_scores';byday={}
    try:
        from observed_kp_support import load_noaa_observed_kp,observed_kp_for_target
        kp_rows=load_noaa_observed_kp()
    except ImportError:kp_rows={};observed_kp_for_target=lambda *a:(None,None)
    for d in days(max(cutoff,now.date()-9*DAY),now.date()):
        for snap in read_day(folder,d):
            for r in snap['rows']:
                t=dt(r['valid_at']);s=r['station'];v=idx.get((s,t))
                if t>now or t<=dt(snap['published_at']) or v is None:continue
                obs=classify(v,r['median_mhz'],r['mu'],r['sigma'])['scale']
                if obs is None:continue
                h=math.ceil((t-dt(r['issued_at'])).total_seconds()/86400)
                if h not in (1,2,3):continue
                day=t.date()
                if day not in byday:byday[day]={(a['station'],a['valid_at'],a['lead_day']):a for a in read_day(scores,day)}
                k=s,r['valid_at'],h;kp,_=observed_kp_for_target(r['valid_at'],now,kp_rows)
                if k not in byday[day]:byday[day][k]={**r,'observed_scale':obs,'lead_day':h,'kp_observed':kp}
                elif byday[day][k].get('kp_observed') is None and kp is not None:byday[day][k]['kp_observed']=kp
    for d,a in byday.items():write_day(scores,d,list(a.values()))
    for folder0 in (folder,scores):
        for p in folder0.glob('*.jsonl.gz'):
            if p.name[:10]<cutoff.isoformat():p.unlink()
    pairs=[r for d in days(cutoff,now.date()) for r in read_day(scores,d)]
    # Keep provisional and supplied normalization cohorts separate.
    skill={}
    for name,subset in [('provisional',[r for r in pairs if r['coefficient_source']=='SWIFT_ION_PROVISIONAL']),('supplied',[r for r in pairs if r['coefficient_source'].startswith('SUPPLIED:')])]:
        skill[name]={'overall':metrics(subset),'by_day':{str(i):metrics([r for r in subset if r['lead_day']==i]) for i in (1,2,3)},'by_kp':{label:metrics([r for r in subset if pred(r.get('kp_observed'))]) for label,pred in [('Kp<4',lambda k:num(k) and k<4),('4<=Kp<5',lambda k:num(k) and 4<=k<5),('Kp>=5',lambda k:num(k) and k>=5),('unknown',lambda k:k is None)]}}
    payload={'schema':'swift-ion-fof2-i-scale-v1','issued_at':iso(issued),'generated_at':iso(now),'reference_min_days':MIN_REF,'observations_n':len(idx),'rows':rows,'events':events([r for r in rows if r['prospective']]),'skill':skill,'notes':'Forecast and verified observations use frozen issue-time reference and coefficients. Provisional climate is NOT NICT 1997–2014. Observation exact 30min only; missing is null. No official NICT alert reproduction.'}
    docs.mkdir(parents=True,exist_ok=True);(docs/'i_scale.json').write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False),encoding='utf-8');print('I-scale:',len(rows),'points;',len(prospective),'eligible future points;',len(pairs),'verified pairs')
    return payload

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--history',type=Path,required=True);p.add_argument('--docs',type=Path,required=True);p.add_argument('--forecast',type=Path,required=True);p.add_argument('--coefficients',type=Path);a=p.parse_args();run(a.history,a.docs,a.forecast,a.coefficients)
