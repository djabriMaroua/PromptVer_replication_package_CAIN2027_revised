#!/usr/bin/env python3
import csv, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PLAN=ROOT/'STUDY_MANIFEST.csv'
RUNS=ROOT/'RUN_SUMMARY.csv'
OUT=ROOT/'CASE_RESULTS.csv'

def yes(v): return str(v).strip().lower() in {'1','true','yes','y','pass'}

def rate(rows,key):
    if not rows: return None
    vals=[1 if yes(r.get(key)) else 0 for r in rows]
    return sum(vals)/len(vals)

if not RUNS.exists():
    print('Copy RUN_SUMMARY_TEMPLATE.csv to RUN_SUMMARY.csv and populate it first.', file=sys.stderr); sys.exit(2)
with PLAN.open(encoding='utf-8') as f: plan={r['case_id']:r for r in csv.DictReader(f) if r['included_primary']=='YES'}
with RUNS.open(encoding='utf-8') as f: rows=list(csv.DictReader(f))
out=[]
for cid,p in plan.items():
    rr=[r for r in rows if r.get('case_id')==cid]
    valid=[r for r in rr if yes(r.get('harness_valid'))]
    def arm(phase,var): return [r for r in valid if r.get('phase','').upper()==phase and r.get('variant','').upper()==var]
    lo,ln=arm('LEGACY','OLD'),arm('LEGACY','NEW')
    eo,en=arm('EXTENSION','OLD'),arm('EXTENSION','NEW')
    # deterministic core cases may use LEGACY rows only
    need_ext=(p['extension_predefined']=='YES')
    minL=max(1, int(int(p['planned_legacy_units_per_arm'] or 0)*0.8 + 0.9999))
    minE=max(1, int(int(p['planned_extension_units_per_arm'] or 0)*0.8 + 0.9999)) if need_ext else 0
    plo,pln=rate(lo,'legacy_success'),rate(ln,'legacy_success')
    peo,pen=rate(eo,'extension_success'),rate(en,'extension_success')
    clo,cln=rate(lo,'behavioral_contract_pass'),rate(ln,'behavioral_contract_pass')
    label='INCONCLUSIVE'; note=''
    if len(lo)<minL or len(ln)<minL:
        note='legacy coverage below 80% minimum'
    elif p['evidence_scope']=='DETERMINISTIC_CONTRACT':
        if plo==1.0 and pln==1.0: label='PATCH'
        elif plo==1.0 and pln==0.0: label='MAJOR'
        else: note='OLD did not establish deterministic legacy contract'
    elif plo is None or plo<0.70:
        note='OLD did not establish legacy behavior'
    else:
        contract_break=(clo is not None and cln is not None and clo>=0.90 and cln<=0.50 and (clo-cln)>=0.40)
        if (pln is not None and pln<=0.40 and (plo-pln)>=0.30) or contract_break:
            label='MAJOR'
        elif pln is None or pln<0.70:
            note='legacy outcome in ambiguity region'
        elif need_ext:
            if len(eo)<minE or len(en)<minE:
                note='extension coverage below 80% minimum'
            elif peo is None or pen is None:
                note='missing extension evidence'
            elif peo<=0.30 and pen>=0.70 and (pen-peo)>=0.40:
                label='MINOR'
            elif abs(pen-peo)<=0.20:
                label='PATCH'
            else:
                note='extension evidence ambiguous'
        else:
            label='PATCH'
    def isum(k):
        s=0
        for r in rr:
            try:s+=int(float(r.get(k) or 0))
            except:pass
        return s
    def fsum(k):
        s=0.0
        for r in rr:
            try:s+=float(r.get(k) or 0)
            except:pass
        return s
    out.append({'case_id':cid,'study_group':p['study_group'],'valid_legacy_old':len(lo),'valid_legacy_new':len(ln),'p_L_old':'' if plo is None else f'{plo:.4f}','p_L_new':'' if pln is None else f'{pln:.4f}','valid_extension_old':len(eo),'valid_extension_new':len(en),'p_E_old':'' if peo is None else f'{peo:.4f}','p_E_new':'' if pen is None else f'{pen:.4f}','empirical_label':label,'total_llm_calls':isum('llm_calls'),'total_input_tokens':isum('input_tokens'),'total_output_tokens':isum('output_tokens'),'total_reasoning_tokens':isum('reasoning_tokens'),'total_tokens':isum('total_tokens'),'total_latency_ms':fsum('latency_ms'),'notes':note})
fields=list(out[0].keys())
with OUT.open('w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(out)
print(f'Wrote {OUT}')
