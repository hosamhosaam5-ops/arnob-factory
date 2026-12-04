# ARNOB STUDIO — تعريف الأدوار

| الدور | المسؤولية | المدخلات | المخرجات | شروط الرفض |
|---|---|---|---|---|
| Owner | السلطة الإبداعية والقرار النهائي | request، brief، script، storyboard، QA | موافقة صريحة مسجلة خارج الأتمتة | لا bot أو PR يوقع بالنيابة |
| Producer | إدارة الطابور والحالة وحدود التشغيل | episode-request + queue | episode ID، queue item، run cap، approval reference | لا تداخل، لا إنفاق، لا رفع خارجي، لا تشغيل دون تصريح |
| Researcher | التحقق من الحقائق والمفردات | الموضوع والعمر والهدف | research-brief مع URL/date/license لكل مصدر | كل حقيقة بلا مصدر داعم تستبعد أو توسّم uncertain |
| Writer | كتابة نص مناسب للطفل ومشكول | research-brief + series lexicon | raw/diacritized script، المتحدث، الانفعال، التوقيت | ادعاء بلا مصدر، تشكيل غير محسوم، مقطع >6s |
| Director | تحويل كل مقطع إلى لقطة ومشهد وتوقيت | validated script + optional post-edge-trim WAVs | deterministic shot-list، timing CSV، storyboard PNGs، 16:9/9:16 | لا لقطة بلا segment؛ لا تعديل للصوت أو حذف للصمت الداخلي؛ لا تجاوز safe-area/contrast |
| Audio Engineer | فحص الصوت الخام ومزج مرجعي بلا إخفاء للعيوب | script + fixed PCM/weights + CC0 assets | voice-only gate، LUFS/peak، gain decision، sidechain mix، seed cache | فحص الصمت قبل الموسيقى؛ لا limiter ولا قص داخلي ولا تغيير fingerprints أو عتبات |
| Render Engineer | إخراج فيديو أفقي/عمودي وبودكاست مرئي | storyboard + approved audio | MP4 16:9/9:16، SRT، report | لا رندر عند ترخيص/QA فاشل؛ لا overwrite |
| QA Engineer | فحوص غير قابلة للتجاوز | كل المدخلات والمخرجات | report لكل check مع القيمة والحد | أي failed gate يمنع readiness |
| DevOps | workflows allowlisted واختبارات الثبات | PR/approved pins | CI، logs، Action evidence | لا schedule، لا paid services، no secrets |
| Monitoring | جمع الزمن والمقاييس | Actions runs + seed/render reports | STATUS/METRICS وRTF/pass-rate/minutes | UNKNOWN يظل UNKNOWN؛ estimate ليس measured |
| Archivist | حفظ أدلة الإنتاج | manifests، hashes، failed/passing QA | private archive with SHA256SUMS, or time-limited Actions Artifacts with run/artifact IDs, digests and expiry | لا Release ولا فرع artifacts/ عام؛ لا كتابة خارج episodes/<id> في المستودع الخاص |
| Publish-readiness packager | تجهيز metadata لا نشره | QA pass media + licenses | title/description/tags/chapters/thumb/SRT/audience/disclosure package | لا YouTube/Telegram API؛ owner review required |

## بروتوكول التعاون

1. Researcher يسلّم مصادر وURL وتاريخ قراءة؛ Writer لا يحوّل uncertain إلى confirmed.
2. Writer يسلّم نصاً خاماً ومشكولاً وspeakerId/segment timing؛ Director يربط كل segment بلقطة.
3. Audio Engineer يثبت PCM/model hashes ويصدر قياسات البذور؛ Renderer يحافظ على الصمت الداخلي.
4. QA يطبع القيمة المقاسة والحد لكل فشل؛ لا override.
5. Producer لا يضع ready-for-owner-review إلا بعد نجاح الآليّات؛ موافقة المالك تبقى pending حتى يقرر.
6. Packager يجهز metadata وsubtitles/chapters، ولا يملك صلاحية API نشر أو إرسال.


## Researcher / Writer protocol for every new episode

1. Re-read live `main`, `docs/studio/PROGRESS.md`, queue, run history and approvals before drafting.
2. Researcher reads each source and records stable URL, read date, license, ID and the claim it supports. Unverified facts and generated vocabulary are marked uncertain and excluded. Exact owner-supplied approved text may contain explicitly unverified tokens only under the lexicon policy; no vocalization may be invented.
3. Validate the brief with `scripts/studio/validate_research_brief.py`; schema and semantic checks reject missing/unknown sources, off-list vocabulary, wrong initials after normalization and blocked categories.
4. Writer manually authors raw and marked text from the validated brief and Series Bible. No free LLM API/key is configured; this is a deliberate authored task rather than an assumed unattended model call.
5. A writer-authored script remains a draft until the owner explicitly approves that exact written text. Owner-supplied, owner-approved text is text-approved only; mechanical validation and all audio/video QA gates still apply.
6. Validate with `scripts/studio/validate_script.py` and estimate timing. Checks include age word caps, lexicon coverage and diacritics, target repetition, segment timing, expected pause ceiling and visual/SFX cues. CLI output uses ASCII identifiers and values only.
7. Human proofreading remains necessary for natural dialect, vocalization and child appropriateness. Structural PASS is not linguistic certification.
8. Submit the validated request and script for the owner's separate decision. No workflow or PR may set `approved_by_owner`; this phase does not trigger generation.


## Seed cache protocol

- Cache identity is SHA-256 over source text, approved reference PCM SHA-256, selected seed, SILMA weight SHA-256, and Vocos weight SHA-256.
- Only candidates that pass the existing evaluator are stored as reusable WAV/MP3 pairs; bytes are hash-verified before reuse.
- Auto-seed QA rejections are memoized per identical identity key so the same failed seed is not inferred again. A changed text, reference, seed, or either weight produces a different key.
- Cache hit/miss and rejection data use segment IDs, numeric metrics, and 12-character digest prefixes only; source text and complete keys never enter workflow logs.
- Cache is an optimization only: seed order, evaluator outputs, thresholds and the generated media bytes must remain unchanged.

## Audio measurement protocol

1. Run silence detection on the standalone voice track before music or SFX.
2. Record integrated LUFS, sample peak, true peak, longest internal silence and A/V delta with source hashes.
3. Measure integrated LUFS-I against the owner-specified advisory band -23 to -14 inclusive. This is warning-only, not a blocking QA gate or YouTube specification.
4. When below -23 LUFS-I, gain may raise the source to -23 only if predicted raw sample peak remains strictly below 0.95. Above -14, do not attenuate; report a warning. If the peak guard rejects gain, preserve 0 dB.
5. Cache only successful WAV/MP3 candidates using hashes of text, PCM reference, seed and both immutable weights.


## Legacy peak exception

The 0.95 raw-source sample-peak gate applies to every newly generated audio source. Only an exact, dated, owner-acknowledged episode ID may carry a historical exception. The raw measurement must remain visible as pass/fail independently of the exception; mixed-track peak cannot override source peak. New episode IDs remain strict.


## Distributed SILMA trial readiness (Part 3.7)

- Monitoring must distinguish measured shard timings from estimates; absent runs are recorded as UNKNOWN, never as zero.
- DevOps may create a temporary push-triggered trial workflow only after the generator accepts the exact writer manifest shape, shard boundaries, checkpoint semantics and reference/model preflight.
- Audio Engineer must verify both persona PCM fingerprints and the exact SILMA/Vocos weight fingerprints inside each shard before inference. Rejections remain memoized by the full content-addressed key.
- A shard is not a successful unit merely because its workflow exits zero: every segment requires the existing unchanged silence, peak and duration evaluation, manifest record and media fingerprint.
- No estimate for 48 segments may be presented as measured throughput until a 12-segment trial provides per-shard wall time and download/cache timing.
- Current scripts/silma_episode.py accepts the ALIF chunks/single-chunk push contract, not the letter-b-mini segments/four-segment shard contract. The 2026-11-30 trial was therefore blocked before inference; no trial artifacts or measurements exist.


## Owner-approved soft word-count exception

- The 3–5 word-count target of five words is writer guidance. Only an exact owner-approved episode entry in `studio/script-exceptions.json` may exceed it; the absolute maximum remains eight words per segment.
- Such segments emit warning `W002` with numeric segment indexes. Other scripts remain subject to the five-word rejection. Validation and CI never create or edit the exception record.
- Tokens marked `unverified` in the pronunciation lexicon remain visibly unverified and do not receive invented vocalization.

## Writer-to-SILMA ownership

- Script Writer owns the approved source schema, segment order, speaker IDs, raw text and diacritized text.
- The adapter owns deterministic conversion to chunk IDs, source script ID and source SHA-256 provenance. It never prints source text in rejection output.
- Audio Engineer owns Method A persona settings: fistak → pistachio / ar+f3 / speed 160 / pitch 68; bondoq → hazelnut / ar+m3 / speed 140 / pitch 43; NFE 16.
- DevOps may shard only with exact chunk ID authorization, model/reference fingerprint preflight, bounded auto-seed, and verified checkpoint restore. Existing audio QA gates are not to be changed.
- QA owns ALIF parity, 24-segment conversion, reference identity and ASCII-only rejection tests. No-inference tests do not certify generated audio quality.


---

## SILMA 3.7 trial completion and permanent cleanup — 2026-11-30

- The old stop condition that assumed no supported delete-ref path is superseded. PR #33 merged `.github/workflows/_cleanup-tmp-branches.yml`; it uses only `workflow_dispatch` and push on `cleanup/**`, with `contents: write` and `pull-requests: read`. It never schedules itself.
- Cleanup may select only `tmp/**` and `run/**` refs older than 3600 seconds, with no open PR, and with a reliable latest branch `CreateEvent`. Missing creation evidence is a fail-safe skip. Every delete must be followed by a GET that proves HTTP 404.
- The SILMA 3.7 trial completed on 12 source segments as three four-segment shards. All 12 passed QA on their first tested seed; rejected seeds=0 and segments with no passing seed=0. No QA thresholds were changed.
- Before every shard inference, DevOps must verify SILMA, Vocos, and persona PCM fingerprints. Use the existing adapter, explicit `--chunk-ids`, `--auto-seed`, and a fixed `--max-seeds`; never expand a selected shard silently.
- Resume proof is separate from new synthesis: restore the saved manifest/media, verify every identity/hash, emit a completed-checkpoint record, and skip the completed IDs. Record `modelInferenceInvoked=false` when no new inference occurs, and compare WAV/MP3 hashes against the original checkpoint.
- All future Python-based TTS invocations must configure stdout and stderr as ASCII with `backslashreplace` before importing/invoking the TTS runtime. QA must scan both job logs and uploaded `generation.log` artifacts for U+0600–U+06FF. The initial trial exposed 428 Arabic codepoints across its three generation logs; do not describe those logs as clean. The subsequent resume log was ASCII-only, and the generator now has an explicit helper plus a unit test to prevent recurrence.
- Performance roles must distinguish inference-only segment timing from full shard wall time. Any 48-segment projection must state shard size, concurrency slots, waves, cold-download handling, and extrapolation limits; it is not a measured 48-segment run.
- `letter-card-pipeline` remains a separate production path. Do not dispatch it without explicit approval; its count remains 8 until a separately authorized run changes it. QA thresholds and approved source text remain unchanged.


---

## Part 4.6 — one-time b-mini run #15 and resume integrity

- The one-time cap of 15 is valid only for episode `letter-b-mini-20261130`, request `b-mini-request-01`, prior execute count exactly 3, expected workflow run number 15, superseded failed run `46733165509`, and the explicit authorization reference recorded in the request. Any later count or run number is rejected; the normal cap remains 9 for every other request.
- A prior shard artifact may be resumed only as a complete three-shard set after verifying the source run identity, artifact IDs, every WAV/MP3 SHA-256 against the published CSV and original manifest, and the untouched manifest with the current validator. Any artifact download failure or validator rejection sets resume=false for the entire episode; all 24 chunks are regenerated using the unchanged auto-seed sequence and existing QA thresholds.
- No checkpoint manifest is edited, and no validator gate is bypassed. Reuse acceptance and full regeneration are distinct, recorded paths.
- Unified preflight runs the actual Method A reference manifests through the episode validator for both personas and executes a three-chunk synthetic merge→render→Audio/Video QA integration test without SILMA inference. The production workflow still requires the same request hash, successful main-push CI, and same-SHA preflight proof.

---

## Part 4.6 operational closeout and run-branch trigger rule (2026-12-02)

- PR #42 was merged after Unit/Syntax and Unified passed on the same head SHA; main push CI also passed. Isolated request dry-run proofs ran on the merged main SHA and did not invoke SILMA or the renderer.
- The one-time production permission was scoped to workflow run #15 / attempt 1. Creating `run/execute/b-mini` at its previous parent SHA immediately emitted a push event and consumed run #15 against the old SHA. A later ref update to current main emitted another push and consumed run #16. Run #15 failed with `MAIN_SHA_REJECT` before inference. Run #16 was outside authorization and remained in preflight setup at the last read.
- **Required run-branch procedure:** read main SHA and expected run number; create the `run/<mode>/<request>` branch directly at that exact main SHA in a single branch-creation operation. Do not create at the parent and then update the ref. Each ref update can emit a separate push workflow run and consume a distinct monotonic run number.
- After branch creation, immediately read the branch and first workflow run. Confirm exact `head_sha`, `run_number`, and `run_attempt` before any further ref mutation. If a wrong SHA or extra run is observed, stop; do not issue another push and do not attempt to make the number reusable.
- A failed preflight is not an inference attempt, but its workflow run number is still consumed. A one-time workflow run number cannot be reclaimed or reused. Never treat a subsequent run number as a substitute for the authorized number.
- The previous-shard validator proof is independent from production regeneration: old manifests were proven rejected, but the new production run never entered weights/shards. Keep those states distinct in reports.

## Evidence-only episode finalizer

- **Source-run owner**: the render workflow is the immutable record of what actually happened. A completed render with QA PASS and package-build failure remains an overall failed workflow; neither the finalizer nor archive process may rewrite its logs or original run evidence.
- **Evidence verifier**: downloads only the explicitly pinned source Artifact ID, verifies ZIP SHA-256, manifest-approved WAV/MP3 hashes and sizes, all rendered-frame hashes against both QA reports, MP4/MP3 hashes, measured durations, and the original QA PASS reports. It never calls TTS, model weights, shard generation, video rendering, or FFmpeg encoding.
- **Package builder**: creates the local owner-review package from the already verified MP4, MP3, render report, subtitles, and previews. The rendered video duration is authoritative; the writer target is planning metadata only. Audio/video duration delta remains at or below 0.15 seconds.
- **Private archive workflow**: starts only after the evidence finalizer completes successfully. It re-verifies the original source run, fixed source Artifact, ZIP/media/frame fingerprints, QA reports, and review package. Its default destination is `hosamhosaam5-ops/arnob-studio/episodes/<episode-id>/`; it checks the runner's own token push permission first and writes only that episode path. If that token cannot write, it keeps the original source and finalization Actions Artifacts as a temporary archive, adds a SHA256SUMS manifest Artifact, and records each run ID, artifact ID, digest, and expiry in `studio/queue.json`. It never creates a Release or public `artifacts/` branch.
- **Public archive workflow**: a separate `publish/**` workflow. It reads `studio/approvals.json` from `main` immediately before public writes and requires exactly one matching owner record with `approved_by_owner=true` and a timezone-aware `approvedAt`. Only after that gate may it create a public Release and `artifacts/<episode-id>` branch. It is not triggered by the private archive workflow.
- **Owner**: retains all approval, audience classification, synthetic-content disclosure, and actual YouTube publication decisions. No workflow or script writes `studio/approvals.json`; the finalizer and private archive keep approval false/pending.
- **Budget separation**: ordinary request-run counters and the evidence-finalization counter are separate. `maxFinalizeRuns=2` does not increase or reset the request's inference/render allowances. A finalizer run is never counted as a new inference or render run.


## b-mini — current archival disposition (2026-12-04)

- Evidence finalizer `47166292045` passed without invoking inference or rendering. The package is owner-review-ready only; `approved_by_owner=false`.
- The archive workflow's Actions token could not read the private `arnob-studio` repository. It stored the checksum manifest as temporary Artifact `15758761427`; source and finalization artifacts remain the authoritative temporary archive. Do not describe this as a private-repository archive or as permanent storage.
- Owner review location: download source Artifact `15689042617` from run `47043375547`; open `qa/episode.mp4`. Verify its SHA-256 against the queue record. The finalization Artifact `15757766509` contains package metadata, subtitles, thumbnail and finalization evidence only.
- No public Release, public `artifacts/` branch, external upload or automatic owner approval is permitted.


## Public owner-review Artifacts — delegated privacy policy

- The owner-review route may upload review Artifacts to this public repository only when studio/privacy-policy.json validates. Retention is capped at 14 days.
- This is not private storage: any signed-in GitHub user who has an exact Actions Artifact URL may download it, including intermediate shard/media evidence and the curated review bundle. Deleting an Artifact or expiry revokes future URL access, but cannot recall previously downloaded copies.
- The policy currently sets noPublicRelease=true and noPublicBranch=true. The public Release workflow requires a current owner approval record and must honor both prohibitions; automation must never write approved_by_owner.
- The policy guard runs before inference and before shard, complete-media and owner-review Artifact uploads. No audio/video QA threshold changes are included.
