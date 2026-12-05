from __future__ import annotations

import unittest

from scripts.studio.rebuild_release_voice import build_filtergraph


class ReleaseVoiceRebuildTests(unittest.TestCase):
    def test_graph_uses_timeline_offsets_and_keeps_inter_chunk_audio(self):
        segments = [
            {"chunkId": f"chunk-{index:02d}", "startSeconds": (index - 1) * 2.2,
             "durationSeconds": 2.0}
            for index in range(1, 9)
        ]
        graph = build_filtergraph(segments, 17.4)
        self.assertIn("adelay=delays=2200:all=1", graph)
        self.assertIn("amix=inputs=8:duration=longest:dropout_transition=0:normalize=0", graph)
        self.assertIn("atrim=duration=17.400000", graph)
        self.assertNotIn("silenceremove", graph)
        self.assertNotIn("loudnorm", graph)
        self.assertNotIn("alimiter", graph)
        self.assertNotIn("volume=", graph)

    def test_invalid_timeline_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "TIMELINE_SHAPE_REJECT"):
            build_filtergraph([], 1.0)


if __name__ == "__main__":
    unittest.main()
