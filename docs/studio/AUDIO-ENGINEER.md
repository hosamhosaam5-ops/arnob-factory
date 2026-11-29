# Audio Engineer implementation

scripts/studio/audio_engineer.py measures voice-only silence and loudness before mixing, then creates a local reference mix with sidechaincompress on the CC0 music bed. It has no limiter, no voice compressor, no silence removal and no source overwrite.

- Voice-only gate: longest internal -50 dBFS run must be <0.5 s before music is mixed.
- Mix duration is measured against the source video and compared with the immutable 0.15 s A/V limit.
- The -16 LUFS-I target is an internal ARNOB reference, not an official YouTube target; gain is applied only if predicted post-gain peak remains <0.95.
- Failed media measurements remain FAIL in the JSON report. A diagnostic run does not imply production readiness.
- Seed cache keys use the text digest, PCM reference fingerprint, seed and both weight fingerprints. Cache entries are accepted only when WAV and MP3 hashes verify and metadata marks them successful.
