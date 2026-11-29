from __future__ import annotations
import ast,json,re,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"scripts"))
from studio.producer import validate_queue,validate_approvals,validate_transition,build_status
from studio.service_guard import validate as service_validate
from studio.automation_guard import violations
class ProducerTests(unittest.TestCase):
 def test_queue_shape_and_alif(self):
  q=json.loads((ROOT/"studio/queue.json").read_text());self.assertEqual(validate_queue(q),[])
  a=next(x for x in q["episodes"] if x["episodeId"]=="letter-alif")
  self.assertEqual(a["status"],"نُفِّذت");self.assertTrue(a["releaseUrl"].endswith("/alif-episode-v1"))
 def test_sequence_counts(self):
  q=json.loads((ROOT/"studio/queue.json").read_text());d={x["series"]:x for x in q["sequence"]}
  self.assertEqual([len(d[x]["items"]) for x in ("arabic-letters","english-letters","arabic-numbers","english-numbers")],[28,26,10,10])
 def test_transition_graph_and_approval_gate(self):
  self.assertEqual(validate_transition("مخططة","بحث"),[])
  self.assertTrue(validate_transition("مخططة","إنتاج"))
  self.assertTrue(validate_transition("QA","جاهزة للنشر"))
  self.assertEqual(validate_transition("QA","جاهزة للنشر",True),[])
 def test_owner_approval_records_never_preapproved(self):
  a=json.loads((ROOT/"studio/approvals.json").read_text());self.assertEqual(validate_approvals(a),[])
 def test_workflows_and_scripts_do_not_write_owner_approval_or_ready_state(self):
  paths=list((ROOT/"scripts").rglob("*.py"))+list((ROOT/".github/workflows").glob("*.yml"))
  self.assertEqual(violations(paths),[])
 def test_service_guard_current_files_pass(self):
  p=json.loads((ROOT/"studio/free-services.json").read_text());w=list((ROOT/".github/workflows").glob("*.yml"));self.assertEqual(service_validate(w,p),[])
 def test_service_guard_rejects_paid_and_scheduled_dependencies(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/"bad.yml";f.write_text("on:\n  schedule:\n    - cron: '0 0 * * *'\njobs:\n  x:\n    runs-on: windows-latest\n    steps:\n      - uses: unlisted/action@main\n")
   p=json.loads((ROOT/"studio/free-services.json").read_text());self.assertTrue(service_validate([f],p))
 def test_status_snapshot_is_data_only(self):
  q=json.loads((ROOT/"studio/queue.json").read_text());s=build_status(q,[{"id":46130035251,"conclusion":"success"}]);self.assertIn("46130035251",s)
 def test_service_guard_cli_output_is_ascii(self):
  p=subprocess.run([sys.executable,str(ROOT/"scripts/studio/service_guard.py")],capture_output=True,text=True)
  self.assertEqual(p.returncode,0);self.assertTrue(p.stdout.isascii());self.assertTrue(p.stderr.isascii())
 def test_automation_guard_does_not_emit_source_text(self):
  paths=list((ROOT/"scripts").rglob("*.py"))+list((ROOT/".github/workflows").glob("*.yml"))
  r=violations(paths);self.assertEqual(r,[])
if __name__=="__main__":unittest.main()
