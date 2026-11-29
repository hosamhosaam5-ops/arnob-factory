# Research notes and normalization rules

Structured Lexeme data from Wikidata is CC0. The read date, source URL, lexical category and license are stored with each entry. Age-band assignment is an ARNOB editorial choice, not a Wikidata attribute.

## Sources and scope
- Wikidata licensing states that structured data in the main, Property, Lexeme and EntitySchema namespaces is CC0; ordinary prose in other namespaces is not covered by this same grant: https://www.wikidata.org/wiki/Wikidata:Licensing
- The contextual glyph tables were read from python-arabic-reshaper `letters.py` at commit `934ef0898e5bafc59365bf2f299460ddde1f1883`. The repository license file read on 2026-11-29 is MIT: https://github.com/mpcabd/python-arabic-reshaper/blob/934ef0898e5bafc59365bf2f299460ddde1f1883/arabic_reshaper/letters.py
- This mapping is a software implementation reference, not a comprehensive linguistic authority.

## Vocabulary scope
- Age 3–5: 4 entries; the source identifies بيت as Palestinian Arabic (apc), not MSA.
- Age 6–8: 5 entries; editorial age placement.
- Age 9–12: 5 entries; entries with meaningStatus=unverified are catalogued only and must not appear in scripts until checked.
- Only the three age 3–5 example words appear in the current briefs.

## Initial-letter normalization
For initial-letter comparison only: remove harakat U+064B–U+065F and U+0670; remove tatweel U+0640; map أ/إ/آ/ٱ to ا, ؤ to و, ئ to ي and ى to ي. This only creates a comparison key and never changes display text.

## Editorial exclusions
The automated blocked-term list checks exact lexical hits. It cannot fully infer brand names, political references or sectarian context; a human researcher must still review those semantic classes. Any uncertain fact is excluded from episode text.


## Manifest identifier integrity
The lexicon field `sourceBlobSha` stores the Git blob identifier returned by the GitHub Contents API for `assets/audio/manifest.json` (40 hexadecimal characters). It is a Git blob SHA-1 identifier, not a SHA-256 checksum of the file bytes; no SHA-256 claim is made for that source field.


## Writer-linked sources
- Alif example: Wikidata Lexeme L7883 records the Arabic personal pronoun and first-person singular sense (CC0 structured data), read 2026-11-29: https://www.wikidata.org/wiki/Lexeme:L7883.
- The age 6–8 and 9–12 story briefs reuse the verified بيت Lexeme as a vocabulary prompt. It is explicitly tagged Palestinian Arabic (apc); it must not be described as MSA.
- The Alif regression brief and the two story briefs are sources for script examples, not a claim that every sentence in an original fictional story is a sourced real-world fact.
