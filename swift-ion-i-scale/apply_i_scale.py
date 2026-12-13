"""Apply only explicit, checked anchors to the existing SWIFT-ION checkout."""
from pathlib import Path
import argparse, shutil

PACKAGE=Path(__file__).resolve().parent
FILES=('scripts/build_i_scale.py','scripts/extract_i_scale.mjs','docs/shared/i-scale.mjs','tests/test_i_scale.py','tests/test-i-scale.mjs','data/input/i_scale_coefficients.template.txt')

def once(s,old,new):
    if s.count(old)!=1:raise ValueError('Expected one anchor: '+old[:120])
    return s.replace(old,new,1)

def patch_html(s):
    if 'import {rowIndex,medianSeries,appendStorm,stormSheets,appendStormSkill}' in s:return s
    s=once(s,"import {NICT_STATIONS,observationsFromCsv,extractForecast,matchForecast,stats} from './shared/nict-compare.mjs';", "import {NICT_STATIONS,observationsFromCsv,extractForecast,matchForecast,stats} from './shared/nict-compare.mjs';\nimport {rowIndex,medianSeries,appendStorm,stormSheets,appendStormSkill} from './shared/i-scale.mjs';\nlet stormData=null,stormIndex=new Map();")
    s=once(s,' const y=oneMhzBounds(series.flatMap(s=>s.points.map(p=>p.y)));'," series.push(medianSeries(rows,station,stormIndex));\n const y=oneMhzBounds(series.flatMap(s=>s.points.map(p=>p.y)));")
    s=once(s,'panel.appendChild(lg);', 'lg.insertAdjacentHTML(\'beforeend\',\'<span><i class="dot" style="background:#eee"></i>27日間中央値（観測由来）</span>\');panel.appendChild(lg);')
    s=once(s,'panel.appendChild(axisNote);','panel.appendChild(axisNote);appendStorm(panel,st.id,rows,stormIndex,stormData);')
    s=once(s," const obsTotal=q.observations.filter"," document.getElementById('iScaleSkill')?.remove();appendStormSkill($('graphs'),stormData);\n const obsTotal=q.observations.filter")
    s=once(s,"  render();}catch(e){$('status').textContent='予報を読み込めません: '+e.message;}}", "  try{const sr=await fetch('./i_scale.json',{cache:'no-store'});if(!sr.ok)throw Error('I-scale HTTP '+sr.status);const sd=await sr.json();if(sd.schema!=='swift-ion-fof2-i-scale-v1'||Date.parse(sd.issued_at)!==Date.parse(q.data.metadata?.issued_at))throw Error('I-scale issue mismatch');stormData=sd;stormIndex=rowIndex(sd);}catch(e){stormData=null;stormIndex=new Map();console.warn(e.message);}\n  render();}catch(e){$('status').textContent='予報を読み込めません: '+e.message;}}")
    s=once(s," downloadWorkbook('SWIFT-ION_NICT_4station_foF2.xlsx',sheets)"," sheets.push(...stormSheets(stormData));downloadWorkbook('SWIFT-ION_NICT_4station_foF2.xlsx',sheets)")
    return s

def patch_workflow(s):
    if 'name: Build foF2 I-scale research forecast' in s:return s
    s=once(s,'      - name: Commit 365-day history to dedicated branch', '''      - name: Build foF2 I-scale research forecast
        run: |
          node scripts/extract_i_scale.mjs docs/ion_forecast.json "$RUNNER_TEMP/fof2-i-scale-input.json"
          python scripts/build_i_scale.py --history _swift_ion_history --docs docs --forecast "$RUNNER_TEMP/fof2-i-scale-input.json" --coefficients data/input/i_scale_coefficients.csv
          node --test tests/test-i-scale.mjs

      - name: Commit 365-day history to dedicated branch''')
    return once(s,'            docs/nict_fof2_4station.csv\n','            docs/nict_fof2_4station.csv\n            docs/i_scale.json\n')

def apply(root):
    targets={root/'docs/nict_compare.html':patch_html,root/'.github/workflows/pages.yml':patch_workflow}
    updates={p:fn(p.read_text(encoding='utf-8')) for p,fn in targets.items()}
    for name in FILES:
        src=PACKAGE/name;dst=root/name
        if not src.is_file():raise ValueError('Package file missing: '+name)
        if dst.exists() and dst.resolve()!=src.resolve() and dst.read_bytes()!=src.read_bytes():raise ValueError('Refusing to overwrite existing '+name)
    for name in FILES:
        src=PACKAGE/name;dst=root/name;dst.parent.mkdir(parents=True,exist_ok=True)
        if src.resolve()!=dst.resolve():shutil.copyfile(src,dst)
    for p,s in updates.items():
        if p.read_text(encoding='utf-8')!=s:p.write_text(s,encoding='utf-8')
    print('I-scale patch applied; existing forecast model untouched. Review git diff before commit.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('repository',type=Path);apply(p.parse_args().repository.resolve())
