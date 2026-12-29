"""Offline checks for CAIN revision questions. No calls or metric re-scoring."""
from pathlib import Path
from collections import Counter, defaultdict
import csv, json, statistics
ROOT=Path(__file__).resolve().parents[1]
def csvs(p):
 with (ROOT/p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def jsonls(p):
 with (ROOT/p).open(encoding='utf-8') as f:return [json.loads(l) for l in f if l.strip()]
def check(name, got, expected):
 assert got==expected,(name,got,expected)
 print(f'{name}: {got} [OK]')
r=csvs('study2/reference/EMPIRICAL_GROUND_TRUTH.csv'); c=[x for x in r if x['conclusive']=='YES']
check('all case/project count',(len(r),len(set(x['repository'] for x in r))),(44,15))
check('core/extension/TGT/TGT2',Counter(x['source_cohort'] for x in r),{'CORE_18':16,'MINOR_EXTENSION_3':3,'TARGETED_BATCH1':11,'TARGETED_BATCH2':14})
check('conclusive cohort sizes',Counter(x['source_cohort'] for x in c),{'CORE_18':10,'MINOR_EXTENSION_3':2,'TARGETED_BATCH1':6,'TARGETED_BATCH2':13})
check('conclusive case/project count',(len(c),len(set(x['repository'] for x in c))),(31,12))
check('conclusive Cline and target prefix counts',(sum(x['repository']=='cline/cline' for x in c),sum(x['case_id'].startswith(('TGT-','TGT2-')) for x in c)),(14,19))
print('conclusive projects:',dict(Counter(x['repository'] for x in c)))
e=jsonls('study2/reference/EMPIRICAL_EVIDENCE.jsonl')
check('20 units planned',sum(x['repetitions_planned_per_arm']['L']+x['repetitions_planned_per_arm']['EX']==20 for x in e),29)
check('20 valid units per side',sum(x['valid_repetitions']['L_old']+x['valid_repetitions']['EX_old']==20 and x['valid_repetitions']['L_new']+x['valid_repetitions']['EX_new']==20 for x in e),27)
for name,n in [('trec',41),('dbpedia',41),('xsum',38),('schemabench',36)]:
 a=jsonls(f'study1/jobs/promptver_prediction_jobs_{name}.jsonl'); d={x['edit_id']:x['classifier_input'] for x in a};check(name+' edits',len(d),n);print('  components:',Counter(len(x['changed_components']) for x in d.values()))
variants={x['variant_id']:x['sha256'] for x in jsonls('study1/noise/rewordings/xsum_variants.jsonl')};check('XSum variant text count',len(variants),30)
for model in ['gemini-2.5-pro','gemini-2.5-flash','gemini-2.5-flash-lite','llama-3.1-8b-instant']:
 a=jsonls(f'study1/executor_outputs/XSum_large_{model}.jsonl'); d=defaultdict(set)
 for x in a:d[x['sample_id']].add(x['variant_id'])
 check(model+' matched variant hashes',sum(x['variant_prompt_sha256']==variants[x['variant_id']] for x in a),len(a))
 if model.startswith('gemini'):
  check(model+' complete error-free grid',(len(a),len(d),set(map(len,d.values())),sum(bool(x['error']) or not x['model_output_raw'] for x in a)),(1500,50,{30},0))
 else:check(model+' incomplete grid',(len(a),set(map(len,d.values())),sum(bool(x['error']) for x in a)),(31,{1},22))
raw=csvs('study1/metrics/xsum_semver_labels_bertscore_bleurt.csv'); ref={(x['edit_id'],x['executor_model']):x['empirical_semver'] for x in jsonls('study1/reference/unified_empirical_reference.jsonl') if x['dataset']=='XSum'}
check('XSum stored labels and unified reference',(len(raw),len(ref),sum(ref[(x['edit_id'],x['model_name'])]==x['label_stable'] for x in raw)),(114,114,114))
impact_labels = {(x['edit_id'],x['model_name']):('PATCH' if float(x['impact_combined'])<=0.5 else 'MINOR' if float(x['impact_combined'])<=1 else 'MAJOR') for x in raw}
mismatch = [(k,ref[k],v) for k,v in impact_labels.items() if ref[k]!=v]
print('Historical XSum label discrepancy (corrected in revised reference):',len(mismatch),'of 114 stored labels differ from the supplied impact rule', Counter((a,b) for _,a,b in mismatch))
check('observed impact-rule matches',114-len(mismatch),84)
for k,a,b in mismatch: print('   ',k,a,'->',b)
# This does not independently recompute the metric thresholds from the generations.
pilot={k:{x['case_id']:x['decision'] for x in csvs(f'human_labels/round1_pilot/{k}_round1.csv')} for k in ['A1','A2']}; valid={'MAJOR','MINOR','PATCH'}; both=[k for k,v in pilot['A1'].items() if v in valid and pilot['A2'].get(k) in valid];check('pilot pairs, matches, A1 blanks',(len(both),sum(pilot['A1'][k]==pilot['A2'][k] for k in both),sum(not x for x in pilot['A1'].values())),(20,7,11)); ca,cb=(Counter(pilot[a][k] for k in both) for a in ['A1','A2']); pe=sum(ca[k]*cb[k] for k in valid)/len(both)**2; check('pilot kappa rounded',round((7/20-pe)/(1-pe),3),0.015)
labels={x['case_id']:x['human_label'] for x in csvs('human_labels/results/final_human_labels.csv')}; pred={x['case_id']:x['predicted_label'] for x in jsonls('judge_outputs/study2/promptver/PROMPTVER_V4_PREDICTIONS.jsonl')};check('human discrepancies',{k:(v,pred[k]) for k,v in labels.items() if v in valid and v!=pred[k]},{'GAIA-01':('MAJOR','PATCH'),'QWEN-01':('MINOR','PATCH')})
# Replay sensitivity without mutating any reference or prediction files.
import rq3_drift as d
gold={d.key3(x):x['empirical_semver'] for x in d.load_jsonl(d.ORIGINAL_REF) if x.get('included_in_metrics') and x['empirical_semver'] in d.LABELS}; alternative=gold.copy()
for k,v in impact_labels.items():alternative[('XSum',*k)]=v
split={d.key2(x) for x in d.load_jsonl(d.SPLIT)}; drift=[k for k in gold if k[0]!='SchemaBench']; test=[k for k in gold if k[:2] in split]; td=[k for k in drift if k[:2] in split]
b1={}
for n in ('trec','dbpedia','xsum','schemabench'):b1.update(d.pred_map(d.B1_DIR/f'direct_llm_{n}.jsonl'))
b3={(x['dataset'],x['edit_id']):x['predicted_semver'] for x in csvs('baselines/b3/b3_predictions.csv')}
methods={'B1.5':d.pred_map(d.B15),'B3':{k:b3[k[:2]] for k in gold},'PromptVer':d.pred_map(d.V4),'B1':b1}
for name,ks in [('All drift',drift),('Mixed TEST',test),('Drift-only TEST',td)]:
 print(name,len(ks),'observations /',len(set(k[:2] for k in ks)),'edits. Stored / impact-only agreement:')
 for m,p in methods.items():print(f'  {m}: {d.accuracy(ks,gold,p):.3f} / {d.accuracy(ks,alternative,p):.3f}')
 for label,r in [('stored',gold),('impact only',alternative)]:
  by=defaultdict(set)
  for k in ks:by[k[:2]].add(r[k])
  print('  ',label,'cross-executor disagreement',sum(len(v)>1 for v in by.values()),'/',len(by))
  if name=='Drift-only TEST':
   for m,p in methods.items():
    tp=sum(r[k]=='MAJOR' and p[k]=='MAJOR' for k in ks); nmaj=sum(r[k]=='MAJOR' for k in ks); pmaj=sum(p[k]=='MAJOR' for k in ks); npa=sum(r[k]=='PATCH' for k in ks); fpa=sum(r[k]=='PATCH' and p[k]=='MAJOR' for k in ks)
    print(f'    {m}: MAJOR precision={tp/pmaj:.3f}, recall={tp/nmaj:.3f}, PATCH-to-MAJOR={fpa/npa:.3f}')
corrected=d.read_gold(d.REF)
check('corrected reference equals impact-rule reconstruction',corrected==alternative,True)
print('Evidence inventory and corrected replay verified. Original labels preserved. No raw metric recomputation or model calls.')
