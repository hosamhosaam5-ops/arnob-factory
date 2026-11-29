# Director workflow

scripts/director.py converts a validated script into a deterministic shot list and timing CSV. Every input segment receives exactly one shot. Scene boundaries follow stable sceneId values; shot scale and camera motion derive deterministically from segment index and emotion.

- 16:9 = 1280×720; 9:16 = 1080×1920.
- Scale: wide, medium, close-up. Camera: static, slow push, horizontal pan.
- Expression is mapped only from the allowed emotion labels.
- Timing uses post-edge-trim WAVs supplied as segmentId.wav through --wav-dir; otherwise it uses Writer estimates. The Director does not trim or normalize audio.
- Storyboard preview selects four evenly spaced segments and uses the existing SVG renderer; it does not invoke SILMA.
- Contrast and safe-area measurements are included in the shot-list JSON.
