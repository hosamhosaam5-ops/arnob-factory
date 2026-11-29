from __future__ import annotations
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"scripts"))
from studio.validate_contracts import validate_document
def main()->int:
 p=argparse.ArgumentParser();p.add_argument("--brief",type=Path,required=True);p.add_argument("--script",type=Path,required=True);p.add_argument("--shot-list",type=Path,required=True);p.add_argument("--bundle-manifest",type=Path,required=True);p.add_argument("--approval",type=Path,required=True);p.add_argument("--licenses",type=Path,default=ROOT/"LICENSES.json");a=p.parse_args();e=[]
 for f,t,c in ((a.brief,"research-brief","L101"),(a.script,"script","L201"),(a.shot_list,"shot-list","L301")):
  if not f.is_file():e.append(c)
  elif validate_document(t,json.loads(f.read_text(encoding="utf-8"))):e.append(c+"-INVALID")
 if not a.licenses.is_file():e.append("L401")
 if not a.bundle_manifest.is_file():e.append("L501")
 else:
  bundle=json.loads(a.bundle_manifest.read_text(encoding="utf-8"));allowed=set(json.loads(a.licenses.read_text(encoding="utf-8"))["policy"]["allowed"])
  for item in bundle.get("assets",[]):
   f=ROOT/item["path"]
   if item.get("license") not in allowed:e.append("L402")
   if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=item.get("sha256"):e.append("L502")
 if not a.approval.is_file() or not any(x.get("approved_by_owner") is True and x.get("approvalId") and x.get("approvedAt") for x in json.loads(a.approval.read_text(encoding="utf-8")).get("records",[])):e.append("L601")
 print(f"LAUNCH_GATE_{'PASS' if not e else 'FAIL'} checks=6 reasons={len(set(e))}")
 for x in sorted(set(e)):print(f"LAUNCH_GATE_REASON code={x}")
 return 0 if e else 2
if __name__=="__main__":raise SystemExit(main())
