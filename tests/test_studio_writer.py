from __future__ import annotations
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from studio.validate_script import load_lexicon,normalize_arabic,repeated_segment_blocks,validate_script_document

class WriterScriptTests(unittest.TestCase):
    def load(self,name): return json.loads((ROOT/"studio"/"writer"/name).read_text(encoding="utf-8"))
    def test_b_and_mini_pass_and_mini_matches_first_24(self):
        full,mini=self.load("letter-b.json"),self.load("letter-b-mini.json")
        self.assertEqual(validate_script_document(full),[])
        self.assertEqual(validate_script_document(mini),[])
        self.assertEqual(len(full["segments"]),48)
        self.assertEqual(len(mini["segments"]),24)
        self.assertEqual(mini["segments"],full["segments"][:24])
        seconds=sum(x["durationSeconds"]+x["pauseAfterSeconds"] for x in mini["segments"])
        self.assertAlmostEqual(seconds,60,delta=4)
        self.assertTrue({"listen","distinguish","pronounce","compose"}.issubset({x["learningStage"] for x in mini["segments"]}))
    def test_legacy_t_and_th_are_rejected_for_one_duplicate_block(self):
        for name in ("letter-t.json","letter-th.json"):
            with self.subTest(script=name):
                data=self.load(name)
                blocks=repeated_segment_blocks(data)
                self.assertEqual(len(blocks),1)
                self.assertEqual(blocks[0]["length"],48)
                self.assertIn("S017",validate_script_document(data))
    def test_story_templates_remain_valid(self):
        for name in ("template-story-6-8.json","template-story-9-12.json","template-comedy-9-12.json"):
            with self.subTest(script=name):self.assertEqual(validate_script_document(self.load(name)),[])
    def test_alif_words_are_in_lexicon(self):
        import re
        alif=json.loads((ROOT/"assets"/"episodes"/"letter-alif.json").read_text(encoding="utf-8"))
        lex=load_lexicon(ROOT)
        pattern=re.compile(r"[\u0621-\u064A\u066E-\u06D3][\u0621-\u064A\u066E-\u06D3\u064B-\u065F\u0670]*")
        words={normalize_arabic(w) for s in alif["scenes"] for w in pattern.findall(s["narrationText"])}
        self.assertTrue(words.issubset(lex))
    def test_missing_diacritics_rejected(self):
        script=self.load("letter-b.json");script["segments"][0]["diacritizedText"]=script["segments"][0]["rawText"]
        self.assertIn("S004",validate_script_document(script))
    def test_word_cap_rejected(self):
        script=self.load("letter-b.json");script["segments"][0]["rawText"]+=" اليوم يا";script["segments"][0]["diacritizedText"]+=" الْيَوْمَ يَا"
        self.assertIn("S002",validate_script_document(script))
    def test_duplicate_block_is_rejected(self):
        script=self.load("letter-b.json");script["segments"]=script["segments"][:24]+script["segments"][:24]
        for i,s in enumerate(script["segments"],1):s["order"]=i;s["segmentId"]=f"seg-{i:03d}"
        self.assertIn("S017",validate_script_document(script))
    def test_target_repetition_is_required(self):
        script=self.load("letter-b.json")
        for s in script["segments"]:
            s["rawText"]=s["rawText"].replace("بيت","بندق")
            s["diacritizedText"]=s["diacritizedText"].replace("بَيت","بُنْدُقُ")
        self.assertIn("S015",validate_script_document(script))
    def test_target_occurrence_requires_visual_or_sfx(self):
        script=self.load("letter-b.json")
        for s in script["segments"]:
            if "بيت" in s["rawText"].split():s.pop("interaction",None);break
        self.assertIn("S013",validate_script_document(script))
    def test_duration_model_mismatch_is_rejected(self):
        script=self.load("letter-b.json")
        script["segments"][0]["durationSeconds"]+=0.5
        script["segments"][1]["durationSeconds"]-=0.5
        self.assertIn("S008",validate_script_document(script))
    def test_cli_pass_and_fail_logs_are_ascii(self):
        good=ROOT/"studio"/"writer"/"letter-b.json"
        result=subprocess.run([sys.executable,str(ROOT/"scripts"/"studio"/"validate_script.py"),"--script",str(good)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0);self.assertTrue(result.stdout.isascii());self.assertTrue(result.stderr.isascii())
        with tempfile.TemporaryDirectory() as d:
            bad=Path(d)/"bad.json";doc=self.load("letter-b.json")
            doc["segments"][0]["diacritizedText"]=doc["segments"][0]["rawText"]
            bad.write_text(json.dumps(doc),encoding="utf-8")
            result=subprocess.run([sys.executable,str(ROOT/"scripts"/"studio"/"validate_script.py"),"--script",str(bad)],capture_output=True,text=True)
        self.assertEqual(result.returncode,2);self.assertTrue(result.stdout.isascii());self.assertTrue(result.stderr.isascii())

if __name__=="__main__":unittest.main()
