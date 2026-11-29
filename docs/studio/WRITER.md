# Writer deliverables and validation

The three age 3–5 letter scripts are authored as 16:9, 300-second outlines with 75 ordered 4-second segments each. The examples for age 6–8, age 9–12 and short comedy are 9:16, 60-second sample templates (15 × 4 seconds), not release-ready render packages.

Run the read-only validators locally or in CI:

```bash
python scripts/studio/validate_research_brief.py --brief studio/research/letter-b.json
python scripts/studio/validate_script.py --file studio/scripts/letter-b.json
python scripts/duration_estimator.py --script studio/scripts/letter-alif-regression.json
```

The script validator enforces the schema, 2–4 second target per segment (hard maximum remains 6 seconds in the shared schema), no expected pause over 0.35 seconds, eight words maximum, source-backed lexicon membership, exact manual diacritization form, repeated age 3–5 teaching words, confirmed fact references, and a valid licensed asset for every SFX interaction. It emits ASCII IDs, reason codes and numeric counts only.

No model or external writing service is configured. Texts were manually authored from the reviewed lexicon/briefs. The script examples are not generated media, do not imply audio/render QA, and are not owner approval for production or publishing.
