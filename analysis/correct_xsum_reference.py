"""Derive revised drift labels from stored metric scores; never overwrite original files."""
from __future__ import annotations
import csv, json, math
from collections import Counter
from common import ROOT, key3, load_jsonl
M = ROOT / 'study1/metrics'
R = ROOT / 'study1/reference'
SOURCE = M / 'xsum_semver_labels_bertscore_bleurt.csv'
CORRECTED_CSV = M / 'xsum_semver_labels_corrected.csv'
CORRECTED_REF = R / 'unified_empirical_reference_corrected.jsonl'
CORRECTIONS = M / 'xsum_label_corrections.csv'

def label(impact):
    if not math.isfinite(impact): raise ValueError('Missing impact')
    return 'PATCH' if impact <= .5 else 'MINOR' if impact <= 1 else 'MAJOR'

def write_csv(path, rows, fields):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)

def main():
    with SOURCE.open(encoding='utf-8',newline='') as f:
        reader=csv.DictReader(f); fields=reader.fieldnames; raw=list(reader)
    ref=load_jsonl(R/'unified_empirical_reference.jsonl')
    xs=[x for x in ref if x['dataset']=='XSum']
    index={key3(x):x for x in xs}
    assert len(raw)==len(xs)==len(index)==114
    seen=set(); changes=[]
    for x in raw:
        k=('XSum',x['edit_id'],x['model_name'])
        assert k not in seen; seen.add(k)
        assert index[k]['empirical_semver']==x['label_stable']
        impact=float(x['impact_combined'])
        assert math.isclose(impact,(float(x['norm_delta_rougeL'])+float(x['norm_delta_bertscore']))/2,rel_tol=1e-12,abs_tol=1e-12)
        assert not x['norm_delta_bleurt']
        old=x['label_stable']; new=label(impact)
        if new!=old:
            changes.append(dict(dataset=k[0],edit_id=k[1],executor_model=k[2],impact_combined=x['impact_combined'],original_label=old,corrected_label=new))
        x['label_stable']=new
        index[k]['empirical_semver']=new
        index[k]['reference_version']='xsum_impact_rule_corrected_v1'
    assert seen==set(index)
    assert Counter((x['original_label'],x['corrected_label']) for x in changes)=={('MAJOR','PATCH'):18,('MAJOR','MINOR'):12}
    write_csv(CORRECTED_CSV,raw,fields)
    write_csv(CORRECTIONS,changes,['dataset','edit_id','executor_model','impact_combined','original_label','corrected_label'])
    CORRECTED_REF.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in ref),encoding='utf-8')
    print('XSum correction: 114 observations; 30 changed (18 MAJOR to PATCH; 12 MAJOR to MINOR); originals untouched.')
    return True
if __name__=='__main__': raise SystemExit(0 if main() else 1)
