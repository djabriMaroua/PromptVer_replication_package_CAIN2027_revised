"""Revised RQ3 replay: pure free-text drift, corrected stored XSum impact labels."""
from __future__ import annotations
import csv
from collections import defaultdict,Counter
from common import LABELS, ROOT, check, key2, key3, load_jsonl
from repository_scores import clustered_gain
from correct_xsum_reference import CORRECTED_REF
REF=CORRECTED_REF
ORIGINAL_REF=ROOT/'study1/reference/unified_empirical_reference.jsonl'
SPLIT=ROOT/'study1/split/test_keys.jsonl'
V4=ROOT/'judge_outputs/study1/promptver/PROMPTVER_V4_SYNTHETIC_PREDICTIONS.jsonl'
B15=ROOT/'baselines/b15/b15_predictions.jsonl'
B1_DIR=ROOT/'baselines/b1'
B3=ROOT/'baselines/b3/b3_predictions.csv'
def pred_map(path):
    return {key3(x):x['predicted_semver'] for x in load_jsonl(path) if x.get('predicted_semver') in LABELS}
def accuracy(keys,gold,preds): return sum(preds[k]==gold[k] for k in keys)/len(keys)
def read_gold(path):
    return {key3(x):x['empirical_semver'] for x in load_jsonl(path) if x.get('included_in_metrics') and x.get('empirical_semver') in LABELS}
def methods_for(gold):
    b1={}
    for name in ('trec','dbpedia','xsum','schemabench'): b1.update(pred_map(B1_DIR/f'direct_llm_{name}.jsonl'))
    with B3.open(encoding='utf-8',newline='') as f:
        b3={(x['dataset'],x['edit_id']):x['predicted_semver'] for x in csv.DictReader(f)}
    return {'B1.5':pred_map(B15),'B3':{k:b3[k[:2]] for k in gold},'PromptVer':pred_map(V4),'B1':b1}
def stats(keys,gold,p):
    tp=sum(gold[k]=='MAJOR' and p[k]=='MAJOR' for k in keys)
    return (accuracy(keys,gold,p),tp/sum(p[k]=='MAJOR' for k in keys),tp/sum(gold[k]=='MAJOR' for k in keys),sum(gold[k]=='PATCH' and p[k]=='MAJOR' for k in keys)/sum(gold[k]=='PATCH' for k in keys))
def main():
    gold=read_gold(REF); old=read_gold(ORIGINAL_REF); assert gold.keys()==old.keys()
    changed=[k for k in gold if gold[k]!=old[k]]
    assert len(changed)==30 and all(k[0]=='XSum' for k in changed)
    drift=[k for k in gold if k[0] in {'TREC','DBPedia','XSum'}]
    split={key2(x) for x in load_jsonl(SPLIT)}
    test=[k for k in drift if k[:2] in split]
    methods=methods_for(gold)
    by_edit=defaultdict(set)
    for k in drift: by_edit[k[:2]].add(gold[k])
    disagree=sum(len(v)>1 for v in by_edit.values())
    ok=check('rq3_drift_rows',len(drift),417)
    for name,expected in {'B1.5':.686,'B3':.645,'PromptVer':.612,'B1':.489}.items():
        ok &= check('rq3_all_'+name,round(accuracy(drift,gold,methods[name]),3),expected)
    ok &= check('rq3_test_observations_edits',(len(test),len(set(k[:2] for k in test))),(77,24))
    ok &= check('rq3_test_reference_counts',Counter(gold[k] for k in test),{'PATCH':45,'MINOR':6,'MAJOR':26})
    # Accuracy, MAJOR precision, MAJOR recall, false MAJOR rate among no-drift observations.
    expected={'B1':(.571,.630,.654,.222),'B1.5':(.714,.621,.692,.178),'PromptVer':(.714,.824,.538,.067)}
    for name,vals in expected.items():
        ok &= check('rq3_test_'+name,tuple(round(v,3) for v in stats(test,gold,methods[name])),vals)
    ok &= check('rq3_edits_with_label',len(by_edit),120)
    ok &= check('rq3_executor_disagreement',disagree,43)
    ok &= check('rq3_executor_disagreement_pct',round(100*disagree/len(by_edit),1),35.8)
    # Same bootstrap settings as repository_scores: seed 42, 10,000 resamples; cluster by dataset/edit.
    rows=[dict(project=k[:2],gold=gold[k],a=methods['PromptVer'][k],b=methods['B1.5'][k]) for k in drift]
    pt,lo,hi=clustered_gain(rows,'a','b')
    ok &= check('rq3_edit_clustered_gain',tuple(round(v,3) for v in (pt,lo,hi)),(-.074,-.145,-.005))
    print('Historical original-label results (not the revised paper):')
    for name,p in methods.items():
        print(f'  {name}: all drift {accuracy(drift,old,p):.3f}, pure drift TEST {accuracy(test,old,p):.3f}')
    return ok
if __name__=='__main__': raise SystemExit(0 if main() else 1)
