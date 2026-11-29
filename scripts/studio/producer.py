from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Any
ROOT=Path(__file__).resolve().parents[2]
TRANSITIONS={"مخططة":{"بحث"},"بحث":{"كتابة"},"كتابة":{"إخراج"},"إخراج":{"إنتاج"},"إنتاج":{"QA"},"QA":{"جاهزة للنشر"},"جاهزة للنشر":{"نُشرت يدوياً من المالك"},"نُشرت يدوياً من المالك":set(),"نُفِّذت":set()}
def validate_transition(current:str, proposed:str, owner_approved:bool=False)->list[str]:
 errors=[]
 if proposed not in TRANSITIONS.get(current,set()): errors.append("P001")
 if proposed in {"جاهزة للنشر","نُشرت يدوياً من المالك"} and not owner_approved: errors.append("P002")
 return errors
def validate_queue(q:dict[str,Any])->list[str]:
 errors=[];ids=set()
 if q.get("schemaVersion")!=1 or len(q.get("sequence",[]))!=6: errors.append("P010")
 for e in q.get("episodes",[]):
  eid=e.get("episodeId","")
  if not eid or eid in ids: errors.append("P011")
  ids.add(eid)
  if e.get("status") not in q.get("allowedStates",[]): errors.append("P012")
  if e.get("status")=="نُفِّذت" and (eid!="letter-alif" or not e.get("releaseUrl","").endswith("/alif-episode-v1") or len(e.get("runIds",[]))==0): errors.append("P013")
 for group,n in (("arabic-letters",28),("english-letters",26),("arabic-numbers",10),("english-numbers",10)):
  found=next((x for x in q.get("sequence",[]) if x.get("series")==group),{})
  if len(found.get("items",[]))!=n: errors.append("P014")
 return sorted(set(errors))
def validate_approvals(a:dict[str,Any])->list[str]:
 return [f"P0{20+i}" for i,x in enumerate(a.get("records",[])) if x.get("approved_by_owner") is not False]
def build_status(q:dict[str,Any],runs:list[dict[str,Any]])->str:
 byid={x.get("id"):x for x in runs}
 out=["# ARNOB STUDIO — STATUS","",f"Episode count: {len(q['episodes'])}","","| Episode | State | Latest run | Conclusion | Release |","|---|---|---:|---|---|"]
 for e in q["episodes"]:
  r=next((byid[x] for x in reversed(e.get("runIds",[])) if x in byid),{})
  out.append(f"| {e['episodeId']} | {e['status']} | {r.get('id','—')} | {r.get('conclusion','UNKNOWN')} | {e.get('releaseUrl','—')} |")
 out+=["","## Assets","", "| Episode | Assets |","|---|---|"]
 for e in q["episodes"]: out.append(f"| {e['episodeId']} | {', '.join(e.get('assetPaths',[])) or '—'} |")
 return "\n".join(out)+"\n"
def main()->int:
 p=argparse.ArgumentParser();p.add_argument("--runs",type=Path,default=ROOT/"studio/runs-snapshot.json");p.add_argument("--output",type=Path,default=ROOT/"docs/studio/STATUS.md");a=p.parse_args()
 q=json.loads((ROOT/"studio/queue.json").read_text());ap=json.loads((ROOT/"studio/approvals.json").read_text())
 errors=validate_queue(q)+validate_approvals(ap)
 if errors: print(f"STATUS_FAIL reasons={len(errors)} codes={','.join(errors)}");return 2
 runs=json.loads(a.runs.read_text()) if a.runs.exists() else []
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(build_status(q,runs),encoding="utf-8")
 print(f"STATUS_PASS episodes={len(q['episodes'])} runs={len(runs)}");return 0
if __name__=="__main__": raise SystemExit(main())
