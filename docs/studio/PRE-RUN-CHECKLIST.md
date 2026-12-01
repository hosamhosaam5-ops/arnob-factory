# Studio pre-run checklist

- [ ] Read current main SHA and progress file.
- [ ] Confirm no spend, billing, external upload, publishing, new secrets or service integration.
- [ ] Validate request and script schemas. Keep `approved_by_owner=false`.
- [ ] Confirm explicit run authorization and PR reference.
- [ ] Confirm format, segment count and duration match.
- [ ] Confirm speech estimate plus fixed renderer pauses matches script and request duration within the documented 0.25-second contract.
- [ ] Verify Method A PCM fingerprints and model pins; do not change them.
- [ ] Verify adapter source hash, ordering and three 8-segment shards.
- [ ] Verify actor allowlist, run cap, request hash and run branch prefix.
- [ ] For execute, require both dry-run artifacts on the same SHA, both hashes validated, and both main CI workflows green.
- [ ] Require run_attempt=1.
- [ ] After run, review audio/video/frame QA and direct job logs; Arabic codepoint count must be zero.
- [ ] Confirm trigger branch deletion with HTTP 404.
