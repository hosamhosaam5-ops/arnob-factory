# Writer / Author workflow

## Inputs and sources
- Use a current `studio/research/letter-*.json` and matching age list in `studio/vocab/`.
- Every source has URL, read date, license and ID. Facts marked uncertain or excluded are not carried into episode text.
- Lexicon entries retain source IDs. Pilot-derived entries are copied from the fixed pilot manifest; the new ب، ت، ث entries retain Wikidata Lexeme provenance. The source for «بَيت» is explicitly labelled Palestinian Arabic (apc), not MSA.

## Per-episode sequence
1. Re-read live `main`, `PROGRESS.md`, queue state, run evidence and approvals.
2. Researcher manually authors a brief and records exactly which claim each source supports; exclude material that is not independently verified.
3. Writer manually authors raw and marked text from the brief and Series Bible. No free LLM API/key is configured or assumed; this is an authored task, not an external model call.
4. Run `python scripts/studio/validate_research_brief.py --brief <path>` then `python scripts/studio/validate_script.py --script <path>`. Both emit ASCII IDs, counts and reason codes only.
5. Human proofreading checks dialect, vocalization, pronunciation and age suitability. Structural PASS is not linguistic certification.
6. Submit the validated script/request for the owner's separate decision. No validator, PR or workflow may populate `approved_by_owner`.
7. Generation belongs to a later stage; this writing task does not run SILMA, the production pipeline or rendering.

## Writing limits
- ALIF post-trim is the duration-estimator default; pilot source measurements remain separate.
- Maximum words per segment: five (3–5), eight (6–8), twelve (9–12).
- Every token maps to a marked lexicon entry, including all distinct words in the approved Alif episode; expected pause <=0.35 s. Segments target 2–4 s and retain the existing hard maximum of 6 s.
- Interactive prompts have a visible cue or licensed SFX. Silence is not an interaction cue.
- Target-letter examples repeat at least twice and receive a visual cue at each occurrence.


## Repetition guard and mini cut

The validator rejects duplicated contiguous blocks of four or more segments. It canonicalizes the target word so repeated learning vocabulary cannot disguise a copied block. Local target-word repetition and Bible catchphrases remain permitted.

The rewritten B script progresses through listening, distinguishing, pronunciation and composition. Its first 24 segments are stored separately in letter-b-mini.json as a self-contained vertical mini cut. T and TH remain unchanged in this PR and are expected to fail the new duplicate-block validation until they are rewritten.
