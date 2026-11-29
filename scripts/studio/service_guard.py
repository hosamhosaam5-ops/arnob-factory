from __future__ import annotations
import argparse,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def validate(paths:list[Path],policy:dict)->list[str]:
 allowed=set(policy["allowedActions"])|set(policy.get("allowedLocalActions",[])); runners=set(policy["allowedRunnerLabels"]);blocked=policy.get("blockedTokens",[])
 errors=[]
 for p in paths:
  s=p.read_text(encoding="utf-8")
  if re.search(r"(?m)^\s*schedule\s*:",s):errors.append("C001")
  if any(x not in allowed for x in re.findall(r"(?m)^\s*uses:\s*([^\s#]+)",s)):errors.append("C002")
  if any(x not in runners for x in re.findall(r"(?m)^\s*runs-on:\s*([^\s]+)",s)):errors.append("C003")
  if any(x in s for x in blocked):errors.append("C004")
 return sorted(set(errors))
def main()->int:
 p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=ROOT);a=p.parse_args()
 policy=json.loads((a.root/"studio/free-services.json").read_text());paths=sorted((a.root/".github/workflows").glob("*.yml"));e=validate(paths,policy)
 print(f"SERVICE_GUARD_{'PASS' if not e else 'FAIL'} workflows={len(paths)} reasons={len(e)}")
 for x in e:print(f"SERVICE_GUARD_REASON code={x}")
 return 0 if not e else 2
if __name__=="__main__":raise SystemExit(main())
