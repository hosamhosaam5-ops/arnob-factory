# Arabic visemes for ARNOB 3D

How Arabic speech maps onto the five mouth shape keys used by
`scripts/studio/arnob3d/lipsync.py` — `A` (wide open), `E` (spread,
teeth showing), `O` (mid rounded), `U` (puckered/rounded), `MBP`
(lips closed), plus implicit rest (all weights 0) — and what Rhubarb
Lip Sync can and cannot tell us about Arabic audio.

Weights below are the targets in `RHUBARB_TO_VISEME`; the pipeline then
blends neighbouring shapes (co-articulation with anticipation) and
re-imposes the holds that must not be smoothed away: full `MBP`
closure inside a bilabial cue, rounded `U` inside a و cue, wide
`A`+`E` inside an ا cue.

## Phoneme → viseme mapping

### Consonants

| Arabic | Sound | Visible articulation | Shape keys | Rhubarb shape | Notes |
|---|---|---|---|---|---|
| ب | /b/ | both lips close, then burst open | `MBP` 1.0, held | A | The closure **must** be visible; smoothing must never leave lips parted. Short closure, fast release into the vowel. |
| م | /m/ | both lips close, nasal hum | `MBP` 1.0, held | A | Visually identical to ب; usually a longer hold. ب vs م cannot be told apart by the mouth — only by timing/context. |
| ف | /f/ | upper teeth rest on lower lip | `MBP` 0.45 + `E` 0.35 + `A` 0.1 | G | Labiodental, **not** a bilabial closure. Partial `MBP` approximates the lower lip rising; do not fully close. |
| ت، د | /t, d/ | tongue tip on teeth ridge, lips follow vowel | `E` ~0.6 + `A` ~0.15 | B | Mostly invisible articulation; mouth shape is the surrounding vowel's. |
| ن | /n/ | tongue tip up, nasal | `E` ~0.6 + `A` ~0.15 | B | As ت/د. In تنوين (-an/-in/-un) the vowel before it carries the shape. |
| ل | /l/ | tongue tip up behind teeth | `E` 0.65 + `A` 0.3 | H | The one alveolar with a hint of visible tongue; `E`+`A` is the approximation. |
| ر | /r/ | tongue tip tap/trill | `E` ~0.6, brief | B/H | Very short; do not hold a special shape, let co-articulation pass through it. |
| س، ز | /s, z/ | teeth nearly closed, lips spread | `E` ~0.6 + `A` ~0.15 | B | Spread, narrow opening. |
| ث، ذ | /θ, ð/ | tongue tip between the teeth | `E` ~0.6 + `A` ~0.2 | B (approx.) | Tongue tip is genuinely visible in close-up; no shape key for it — `E` is the honest approximation. Merged with س/ز or ت/د in many dialects. |
| ش | /ʃ/ | lips protruded and slightly rounded | `O`/`U` ~0.3 + `E` ~0.3 | E/B (approx.) | The rounding is real but weaker than و; full `U` would over-round. |
| ج | /dʒ/ (Levantine /ʒ/, Egyptian /g/) | affricate/fricative, lips slightly protruded | `E` ~0.5 + `A` ~0.2 | B/C | Pronunciation is dialect-dependent; the mouth follows the dialect, so no single mapping is "correct". |
| ك | /k/ | back of tongue, lips follow vowel | vowel's shape | B/C | Invisible; never give it a lip shape of its own. |
| ق | /q/ (often /ʔ/ in Levantine/Egyptian cities) | deep back closure, or glottal stop | vowel's shape, slight `A` | B/C | Guttural: nothing for the lips to do. As /ʔ/ it is a throat closure — do **not** close the lips (`MBP` would be wrong). |
| خ، غ | /x, ɣ/ | back fricatives | vowel's shape, slight `O` | B/E | Guttural; at most a hint of rounding from the backed tongue. |
| ح، ع | /ħ, ʕ/ | pharyngeal constriction | vowel's shape; ع often with more `A` | B/C/D | The constriction is in the throat and invisible. ع frequently co-occurs with an open jaw, hence the wider `A`. |
| هـ | /h/ | breath, mouth pre-forms the next vowel | next vowel's shape | B/C | Pure anticipation — a case where co-articulation blending is exactly right. |
| ء | /ʔ/ | glottal stop | brief rest / vowel's shape | X/B | Throat closure, lips stay as they are. Never `MBP`. |

### Emphatics (المفخّمة)

| Arabic | Sound | Shape keys | Notes |
|---|---|---|---|
| ص، ض، ط، ظ | /sˤ, dˤ, tˤ, ðˤ/ | as س/د/ت/ذ, plus slight `A`/`O` colouring | Pharyngealisation retracts the tongue root; the lips barely change. What the audience actually sees is the neighbouring vowel becoming more open/back — a small `A` or `O` bias on the vowel, not a consonant shape. ض is a stop in most modern dialects (not the classical lateral), so treat it like an emphatic د. There is no dedicated emphatic viseme and inventing one would look wrong. |

### Vowels and glides — where the mouth shape really lives

| Arabic | Sound | Shape keys | Rhubarb shape | Notes |
|---|---|---|---|---|
| فتحة / ا | /a, aː/ | `A` 1.0 + `E` 0.35, held | D | Wide open **and** corners spread. The alif hold in the code keeps both. Long ا holds longer, same shape. |
| كسرة / ي (vowel) | /i, iː/ | `E` 0.6–0.65 + `A` 0.15–0.3 | B/H | Spread lips, teeth showing. |
| ضمة / و (vowel) | /u, uː/ | `U` 1.0 + `O` 0.15, held | F | Rounded/puckered. The و hold in the code keeps the rounding through the cue and pre-rounds one frame early. |
| و (consonant) | /w/ | `U` 1.0, held | F | Same rounding as /uː/, usually shorter and moving into the next vowel (وَا = round → wide is a big, readable gesture — anticipation matters). |
| ي (consonant) | /j/ | `E` ~0.65 | B/H | Spread, like كسرة. |
| سكون | no vowel | consonant's shape, then rest/closure | X or consonant's | A final consonant with سكون often ends on its closure (e.g. final م/ب stays `MBP`). |
| شدّة | geminated consonant | consonant's shape, held ~2× | consonant's | Most visible on ب/م (longer `MBP` hold) and on ف. Timing, not a new shape. |
| تنوين | /-an, -in, -un/ | vowel shape → `E` (ن) | D/B/F → B | The vowel carries the shape; the final ن is a light spread. |
| ة | /a/ or /at/ | `A` (+`E`), or `A` → B | D (→B) | Pronounced /a/ in pause, /at/ in construct; follow the recording, not the spelling. |

Diphthongs (ـَوْ /aw/, ـَيْ /aj/) are glides between the vowel shapes
above; the co-articulation blend already produces that motion if the
cues on both sides are right.

## Rhubarb on Arabic: honest limits

Rhubarb's phonetic recognizer is language-independent by design, which
is why it is usable on Arabic at all — but "language-independent" does
not mean "Arabic-aware":

- **It outputs mouth shapes, not phonemes.** The A–H/X set comes from
  English-oriented animation practice (Preston Blair). There is no
  shape for interdentals (ث/ذ/ظ), emphatics (ص/ض/ط/ظ), gutturals
  (ح/ع/خ/غ/ق), or the glottal stop (ء), and no way to ask for one.
  For those sounds the table above is an approximation layered on top
  of whatever shape Rhubarb guessed.
- **It cannot distinguish sounds that look alike** — ب vs م (both
  closure), و as /w/ vs /uː/, ي as /j/ vs /iː/, short vs long vowels.
  Visually that is mostly fine (the mouth genuinely does the same
  thing), but it means cue *durations* carry all the information, and
  a mis-timed closure is very noticeable.
- **It can miss or shorten bilabial closures**, especially a quick ب
  between vowels. That is the single most readable error in lip-sync,
  which is why the code holds `MBP` for the whole cue and starts
  closing early — but it cannot invent a closure Rhubarb never
  reported. When the dialogue text is known (it is, for our scripts),
  a script-aware pass that forces an `MBP` cue at every ب/م — and a
  rounded cue at every و/ضمة — is the correct fix, with Rhubarb
  providing the timing scaffold.
- **Emphasis and vowel colouring are lost.** A vowel next to ص/ط/ق is
  more open/back; Rhubarb reports the same shape as next to س/ت/ك.
  The small `A`/`O` bias in the table has to come from the script,
  not the recognizer.
- **Dialect changes the target.** ج, ق, ث/ذ and ة are pronounced
  differently across dialects; Rhubarb hears the recording, which is
  good, but the mapping table must be read with the voice actor's /
  TTS voice's dialect in mind.
- **Gemination (شدّة) and long vowels** show up only as longer cues;
  if Rhubarb merges them into the neighbours, holds get cut short.

Practical stance for ARNOB: use Rhubarb cues as the timing scaffold,
apply the holds and co-articulation in `lipsync.py`, and — before
publishing — watch the full piece frame-and-audio, checking closures
for ب/م, rounding for و, and wide ا against the known script. Where
the script and the cues disagree on a ب/م/و, trust the script and fix
the cue; do not ship a visibly open mouth on a "ba"/"ma".

## Track format (Proof 1.5 additions)

`build_cue_track` keeps every Proof 1 key (`fps`, `durationSeconds`,
`frameCount`, `envelope`, `blink`, `amplitude`, `viseme`) and adds,
at the same frame length:

- `saccade`: `[{"x": …, "y": …}, …]` small look offsets
  (|x| ≲ 0.4, |y| ≲ 0.25) — fixations with slow drift, separated by
  quick 1–2 frame jumps.
- `emphasis`: `[float, …]` in [0, 1] from envelope peaks/onsets, for
  brow raise, head nod, or camera push on stressed syllables.

Blinks keep the Proof 1 per-frame `blink` weights but now vary in
length (0.14–0.32 s) and amplitude, close faster than they open, and
occasionally come as a double blink; `blink_events()` exposes the
underlying events.
