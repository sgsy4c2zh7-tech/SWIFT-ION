"""NICT public archive discovery + strictly typed foF2 ingestion.
No guessed data URL or unit conversion. Unrecognized formats are diagnostics,
not observations. Existing build_nict_fof2.py consumes generated normalized CSV.
"""
from __future__ import annotations
import argparse, csv, io, json, math, re, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urljoin, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler

UTC=timezone.utc
JST=timezone(timedelta(hours=9))
ARCHIVE='https://wdc.nict.go.jp/Ionosphere/en/archive/isdj_auto_txt.html'
HOSTS={'wdc.nict.go.jp','wdc-cloud.nict.go.jp'}
STATIONS=('WAKKANAI','KOKUBUNJI','YAMAGAWA','OKINAWA')
ALIASES={'WAKKANAI':('wakkanai','sarobetsu','wk546','稚内','サロベツ'),
 'KOKUBUNJI':('kokubunji','to536','to535','国分寺'), 'YAMAGAWA':('yamagawa','yg431','山川'),
 'OKINAWA':('okinawa','ogimi','ok426','沖縄','大宜味')}
MAX_BYTES=8_000_000

def safe_url(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.hostname in HOSTS and not p.username and not p.password and p.port in (None,443)

class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not safe_url(newurl):raise ValueError('non-NICT redirect refused')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download(url):
    if not safe_url(url):raise ValueError('non-NICT HTTPS URL refused')
    req=Request(url,headers={'User-Agent':'SWIFT-ION research data retrieval','Accept':'text/plain,text/csv,*/*;q=0.1'})
    with build_opener(OfficialRedirect()).open(req,timeout=20) as r:
        if not safe_url(r.url):raise ValueError('non-NICT response refused')
        raw=r.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('file exceeds 8 MB')
    for enc in ('utf-8-sig','cp932'):
        try:return raw.decode(enc)
        except UnicodeDecodeError:pass
    raise ValueError('unsupported text encoding')

def station_for(s):
    text=unquote(str(s)).lower()
    hits=[st for st,aliases in ALIASES.items() if any(x in text for x in aliases)]
    return hits[0] if len(hits)==1 else None

def col(x):return re.sub(r'[^a-z0-9]','',x.lower())

def parse(text,station,now,days=32):
    if station not in STATIONS:raise ValueError('unknown station')
    if re.search(r'<(?:html|!doctype|body|script)\b',text[:2000],re.I):raise ValueError('HTML is not a numeric table')
    lines=[x.strip() for x in text.splitlines() if x.strip()]
    # Only explicit column units + explicit time semantics are accepted.
    # No positional interpretation of undocumented NICT native tables.
    header=None
    for i,line in enumerate(lines[:100]):
        line=line.lstrip('#').strip()
        sep=',' if ',' in line else '\t' if '\t' in line else None
        split=lambda s: next(csv.reader([s],delimiter=sep)) if sep else re.split(r'\s+',s.strip())
        names=[col(x) for x in split(line)]
        val=next((j for j,x in enumerate(names) if x in ('fof2mhz','fof2frequency mhz'.replace(' ',''))),None)
        stamp=next((j for j,x in enumerate(names) if x in ('timeutc','datetimeutc','timestamputc','timejst','datetimejst','timestampjst','timeiso8601')),None)
        date=next((j for j,x in enumerate(names) if x in ('date','dateutc','datejst')),None)
        clock=next((j for j,x in enumerate(names) if x in ('ut','utc','jst','hourutc','hourjst','hhmmutc','hhmmjst')),None)
        if val is not None and (stamp is not None or (date is not None and clock is not None)):
            header=(i,split,names,val,stamp,date,clock);break
    if header is None:raise ValueError('no explicit foF2 MHz and UTC/JST time header; native format needs review')
    i,split,names,val,stamp,date,clock=header
    station_col=next((j for j,x in enumerate(names) if x in ('station','stationid','site','observatory')),None)
    out={};invalid=0
    for line in lines[i+1:]:
        if line.startswith(('#',';')):continue
        try:
            cells=split(line)
            if len(cells)!=len(names):raise ValueError('column count')
            if station_col is not None and station_for(cells[station_col])!=station:raise ValueError('station mismatch')
            if stamp is not None:
                raw=cells[stamp].strip();t=datetime.fromisoformat(raw.replace('Z','+00:00'))
                if t.tzinfo is None:
                    if names[stamp].endswith('jst'):t=t.replace(tzinfo=JST)
                    elif names[stamp].endswith('utc'):t=t.replace(tzinfo=UTC)
                    else:raise ValueError('missing offset')
                elif names[stamp].endswith('jst') and t.utcoffset()!=JST.utcoffset(None):raise ValueError('wrong JST offset')
                elif names[stamp].endswith('utc') and t.utcoffset()!=timedelta(0):raise ValueError('wrong UTC offset')
            else:
                day=cells[date].strip().replace('/','-');hr=cells[clock].strip();tz=JST if names[clock].endswith('jst') else UTC
                if names[date].endswith('jst') and tz!=JST or names[date].endswith('utc') and tz!=UTC:raise ValueError('date/time zone mismatch')
                d=datetime.strptime(day,'%Y%m%d' if re.fullmatch(r'\d{8}',day) else '%Y-%m-%d')
                if re.fullmatch(r'\d{4}',hr):hr=hr[:2]+':'+hr[2:]
                elif re.fullmatch(r'\d{1,2}',hr) and names[clock].startswith('hour'):hr=hr.zfill(2)+':00'
                t=datetime.fromisoformat(d.date().isoformat()+'T'+hr).replace(tzinfo=tz)
            t=t.astimezone(UTC)
            v=float(cells[val]);
            if not math.isfinite(v) or not .5<=v<=25 or t.second or t.microsecond:continue
            if not now-timedelta(days=days)<=t<=now:continue
            out[t]=v
        except (ValueError,IndexError,OverflowError):invalid+=1
    if not out:raise ValueError('no valid recent rows')
    if invalid>max(20,len(out)):raise ValueError('too many malformed rows')
    return out

def dates_in(text):
    # Explicit YYYYMM / YYYY-MM / YYYYMMDD / YYYY-MM-DD tokens only.
    return {(int(a),int(b)) for a,b in re.findall(r'(?<!\d)(20\d\d)[-_]?(0[1-9]|1[0-2])(?:[-_]?(?:0[1-9]|[12]\d|3[01]))?(?!\d)',text)}

def candidate(url,label,months):
    if not safe_url(url) or not re.search(r'\.(?:csv|txt|dat|tsv)$',urlsplit(url).path,re.I):return None
    text=unquote(urlsplit(url).path+' '+label);station=station_for(text)
    if not station or not dates_in(text)&months:return None
    return station

def discover(now,days):
    from playwright.sync_api import sync_playwright
    months={((now-timedelta(days=i)).year,(now-timedelta(days=i)).month) for i in range(days+1)}
    found={}; diagnostic=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(accept_downloads=False)
        # Read the publicly advertised archive only; don't automate unknown forms.
        page.goto(ARCHIVE,wait_until='domcontentloaded',timeout=25000)
        page.wait_for_timeout(2500)
        for frame in page.frames:
            if not safe_url(frame.url):continue
            try:
                data=frame.evaluate('''() => ({links: Array.from(document.querySelectorAll('a[href]')).map(a=>({url:a.href,label:a.innerText.slice(0,100)})), controls:Array.from(document.querySelectorAll('input,select,button')).slice(0,60).map(e=>({tag:e.tagName,type:e.type||'',name:e.name||'',id:e.id||'',label:(e.innerText||e.getAttribute('aria-label')||'').slice(0,80)}))})''')
                diagnostic.append({'frame':urlsplit(frame.url).path,'controls':data['controls'],'public_links':[{'path':urlsplit(x['url']).path,'label':x['label']} for x in data['links'] if safe_url(x['url'])][:120]})
                for x in data['links']:
                    st=candidate(x['url'],x['label'],months)
                    if st:found[x['url']]=st
            except Exception:continue
        browser.close()
    return found,diagnostic

def run(out,report,now,days,configured=None):
    result={'schema':'swift-ion-nict-auto-fetch-v1','generated_at':now.isoformat(),'archive':ARCHIVE,'lookback_days':days,'stations':{},'warnings':[],'discovery':[]}
    try:found,result['discovery']=discover(now,days)
    except Exception as e:found={};result['warnings'].append('Archive discovery failed: '+type(e).__name__)
    # Operator may supply official direct numeric file URLs, not HTML pages.
    for st,urls in (configured or {}).items():
        if st not in STATIONS:continue
        for url in ([urls] if isinstance(urls,str) else urls if isinstance(urls,list) else []):
            if isinstance(url,str) and safe_url(url):found[url]=st
    out.mkdir(parents=True,exist_ok=True);report.parent.mkdir(parents=True,exist_ok=True)
    deadline=time.monotonic()+150
    for st in STATIONS:
        urls=sorted((u for u,s in found.items() if s==st),reverse=True);rows={};errors=[]
        # Bounded requests per station; no mass scraping or retry storm.
        for url in urls[:8]:
            if time.monotonic()>deadline:
                errors.append('request time budget reached');break
            try:rows.update(parse(download(url),st,now,days))
            except Exception as e:errors.append(type(e).__name__+': '+str(e).split('\n')[0][:120] if isinstance(e,ValueError) else type(e).__name__)
            time.sleep(.6)
        if rows:
            path=out/f'NICT_auto_{st}.csv';tmp=path.with_suffix('.tmp')
            with tmp.open('w',encoding='utf-8',newline='') as f:
                w=csv.writer(f);w.writerow(['station','time_utc','fof2_mhz','source'])
                for t,v in sorted(rows.items()):w.writerow([st,t.isoformat().replace('+00:00','Z'),v,'NICT_auto_archive'])
            tmp.replace(path)
        result['stations'][st]={'candidate_files':len(urls),'valid_rows':len(rows),'days_with_data':len({t.date() for t in rows}),'first_utc':min(rows).isoformat() if rows else None,'last_utc':max(rows).isoformat() if rows else None,'errors':errors}
    result['status']='DATA_AVAILABLE' if all(x['valid_rows'] for x in result['stations'].values()) else 'PARTIAL' if any(x['valid_rows'] for x in result['stations'].values()) else 'AWAITING_VERIFIED_NUMERIC_SOURCE'
    report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print('NICT archive:',result['status'],{s:x['valid_rows'] for s,x in result['stations'].items()})
    return result

if __name__=='__main__':
    import os
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('nict_import'));p.add_argument('--report',type=Path,default=Path('docs/nict_auto_fetch_status.json'));p.add_argument('--days',type=int,default=32);a=p.parse_args()
    if not 27<=a.days<=90:p.error('--days must be 27–90')
    raw=os.getenv('NICT_AUTO_ARCHIVE_URLS','')
    try:
        configured=json.loads(raw) if raw else None
        if configured is not None and not isinstance(configured,dict):raise ValueError('expected object')
    except ValueError:
        print('NICT_AUTO_ARCHIVE_URLS ignored: invalid JSON object')
        configured=None
    run(a.out,a.report,datetime.now(UTC),a.days,configured)
