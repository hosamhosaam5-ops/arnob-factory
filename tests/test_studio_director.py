from __future__ import annotations
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from director import MAX_FLASHES_PER_SECOND,build_shot_list,contrast_ratio,max_flash_events_per_second

class DirectorTests(unittest.TestCase):
    def script(self):return json.loads((ROOT/"studio"/"writer"/"letter-b.json").read_text(encoding="utf-8"))
    def test_deterministic_shots(self):
        script=self.script();a,ta=build_shot_list(script);b,tb=build_shot_list(script)
        self.assertEqual(a,b);self.assertEqual(ta,tb)
    def test_every_segment_has_a_shot_and_timing_row(self):
        script=self.script();shots,timing=build_shot_list(script)
        self.assertEqual(len(shots["shots"]),len(script["segments"]))
        self.assertEqual(len(timing),len(script["segments"]))
        self.assertEqual(len({x["segmentId"] for x in shots["shots"]}),len(script["segments"]))
    def test_landscape_and_portrait_dimensions(self):
        script=self.script();a,_=build_shot_list(script)
        self.assertEqual((a["width"],a["height"]),(1280,720))
        script["format"]="9:16";b,_=build_shot_list(script)
        self.assertEqual((b["width"],b["height"]),(1080,1920))
        self.assertTrue(all(max(x["safeArea"].values())<=0.2 for x in b["shots"]))
    def test_contrast_and_flash_limits_are_locked(self):
        self.assertGreaterEqual(contrast_ratio(),4.5)
        self.assertEqual(MAX_FLASHES_PER_SECOND,3)
        self.assertEqual(max_flash_events_per_second([0,0.5,0,0.5,0,0.5,0,0.5],4),4)
    def test_cli_pass_and_fail_logs_are_ascii(self):
        with tempfile.TemporaryDirectory() as d:
            ok=subprocess.run([sys.executable,str(ROOT/"scripts"/"director.py"),"--script",str(ROOT/"studio"/"writer"/"letter-b.json"),"--output-dir",d,"--no-storyboard"],capture_output=True,text=True)
            self.assertEqual(ok.returncode,0,ok.stderr);self.assertTrue(ok.stdout.isascii());self.assertTrue(ok.stderr.isascii())
            bad=Path(d)/"bad.json";bad.write_text("{",encoding="utf-8")
            fail=subprocess.run([sys.executable,str(ROOT/"scripts"/"director.py"),"--script",str(bad),"--output-dir",d],capture_output=True,text=True)
            self.assertEqual(fail.returncode,2);self.assertTrue(fail.stdout.isascii());self.assertTrue(fail.stderr.isascii())

if __name__=="__main__":unittest.main()
