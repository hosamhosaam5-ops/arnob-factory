# ARNOB STUDIO — Series Bible

## Character canon

### Fistak / فستق
- Role: curious, energetic cat who opens lessons, introduces the target word, models a clear pronunciation and invites the audience to repeat.
- Delivery: encouraging, upbeat, patient; curiosity rather than loud excitement.
- Voice profile: eSpeak NG Arabic female profile `ar+f3`, speed 160, pitch 68.
- Approved conversational patterns: short greetings, “فكرة جميلة”, and inclusive prompts. Do not improvise unreviewed catchphrases into a production script.

### Bondoq / بندق
- Role: attentive mouse who asks simple questions, notices details, answers Fistak, and models the child’s point of view.
- Delivery: warm, thoughtful, lightly humorous; questions are genuine rather than sarcastic.
- Voice profile: eSpeak NG Arabic male profile `ar+m3`, speed 140, pitch 43.
- Approved conversational patterns: short questions, simple observations, and a clear restatement of the focus word.

Both character designs and the character names remain original ARNOB assets. No imitation of third-party characters or protected studio styles is part of this bible.

## Language and dialect

- Narration and learning words use clear, accessible Modern Standard Arabic.
- Light Saudi colloquial is allowed only in character dialogue and only from the reviewed lexicon. Current safe examples carried forward from the approved pilot include `بكرة`, `نجي`, `ونشوف`, and `بجيب`.
- Do not invent slang or infer a word’s meaning from an unclear source. A word absent from the pronunciation lexicon is not eligible for a script until sourced and manually added.
- Every spoken word must have a diacritized form in `studio/lexicon/ar-pronunciation.json`. Script validation compares normalized token sequences and rejects unmarked words.

## Audience voice

| Age band | Voice and sentence design | Learning rhythm |
|---|---|---|
| 3–5 | Concrete words, one idea per line, direct address, gentle emotional range | Focus-word callout, model, echo, repeat, praise; high repetition and visible focus cues |
| 6–8 | Short story arcs, simple cause-and-effect, character questions | Introduce a problem, try a safe solution, recap the new vocabulary |
| 9–12 | More agency and reasoning, layered but concrete story beats | Challenge, choices, reflection, and a concise takeaway without sensitive themes |

## Episode structure

1. **Opening:** greet the audience, introduce Fistak and Bondoq, state the episode’s single learning target.
2. **Teaching:** present the target grapheme and its source-backed example word; pronounce it clearly and show the initial grapheme.
3. **Interaction:** invite a spoken or visual response. Every prompt has an explicit visual cue or a licensed SFX reference in `LICENSES.json`; never rely on an unexplained silent pause.
4. **Repetition:** repeat the target word across several short contexts, alternate the two character voices, and verify the child-facing text stays simple.
5. **Closing:** recap the focus word, acknowledge participation, and close without a publish call-to-action unless a separate owner-approved request explicitly allows one.

## Segment pacing and production handoff

- Hard script maximum: 6 seconds per segment. Preferred target: 2–4 seconds.
- No expected unmarked pause over 0.35 seconds; `pauseAfterSeconds` is explicit and bounded by the schema.
- Keep spoken text to at most 8 words per segment. The current 3–5 scripts repeat each declared teaching word at least three times.
- The writer produces a script object; the validator must pass before a shot-list or episode request is prepared. Passing validation is not owner approval and never changes `approved_by_owner`.
