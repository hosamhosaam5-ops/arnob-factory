from __future__ import annotations
import ast,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def violations(paths:list[Path])->list[str]:
 errors=[]
 for p in paths:
  s=p.read_text(encoding="utf-8")
  if p.suffix==".py":
   try: tree=ast.parse(s)
   except SyntaxError: errors.append("A001");continue
   for n in ast.walk(tree):
    if isinstance(n,(ast.Assign,ast.AnnAssign,ast.AugAssign)):
     targets=n.targets if isinstance(n,ast.Assign) else [n.target]
     for t in targets:
      if isinstance(t,ast.Subscript) and isinstance(t.slice,ast.Constant) and t.slice.value=="approved_by_owner":errors.append("A002")
    if isinstance(n,ast.Dict):
     for k,v in zip(n.keys,n.values):
      if isinstance(k,ast.Constant) and k.value=="status" and isinstance(v,ast.Constant) and v.value=="جاهزة للنشر":errors.append("A003")
  else:
   if re.search(r"approved_by_owner\s*(?:=|:)\s*(?:true|false|True|False)",s):errors.append("A004")
   if re.search(r"status\s*:\s*['\"]جاهزة للنشر['\"]",s):errors.append("A005")
 return sorted(set(errors))
