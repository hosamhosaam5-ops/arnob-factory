# Lexicon source register

Read date: 2026-11-29.

## Coverage
The manual Arabic pronunciation lexicon has 115 unique normalized word keys. Every distinct token in the approved eight-scene Alif script is represented. Reviewed age 3–5 examples for ب، ت، ث remain present.

## Sources
- `pilot-manifest`: fixed `assets/audio/manifest.json`, blob SHA `dab24858548492a981d5a953ef7de9711150cfb0`, retained for the existing pilot vocabulary.
- `wd-lexeme-l1551422`, `wd-lexeme-l2290`, `wd-lexeme-l2293`: Wikidata Lexeme CC0-1.0 entries for بَيت, تُفَّاح and ثَلْج. The first Lexeme is marked Palestinian Arabic (apc), not MSA.
- `alif-v1-approved-script`: existing approved original `assets/episodes/letter-alif.json`, blob SHA `49553cc0215afabcb6ac39b1d0fff2537d860709`. The 23 added entries are copied verbatim from this internal script and include source segment IDs. This is an internal provenance source, not an open-license external dictionary or independent linguistic endorsement.

## Normalization
The validator strips harakat U+064B–U+065F and U+0670 plus tatweel U+0640; maps أ/إ/آ/ٱ to ا, ؤ to و, and ئ/ى/ي to ي. It does not strip letters or infer roots. Multiple vocalized forms for the same normalized form are preserved in `diacritizedAlternatives`; this retains inflectional variants instead of silently overwriting one.

## Limitations
Lexical traceability does not certify MSA pronunciation, child-speech naturalness, dialect suitability or human-reviewed vocalization. Entries copied from Alif inherit that authored script's vocalization and have not received a new expert review.
