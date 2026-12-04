"""Protocol smoke test only; ignores all evidence when scoring."""
import json,sys
x=json.load(sys.stdin);seen={r['source'] for r in x['case']['initial']+x['receipts']}
options=[q for q in x['case']['authorized_queries'] if q['source'] not in seen and q['cost']<=x['remaining_budget']]
if options:print(json.dumps({'query':options[0]['source']}))
else:print(json.dumps({'predictions':{k:.5 for k in x['case']['targets']},'evidence':sorted(seen),'abstain':True}))
