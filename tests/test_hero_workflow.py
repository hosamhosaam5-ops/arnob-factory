"""Guard the Hero Stage 1 workflow shape learned from the first CI run.

hero_wide took 71:38 inside one sequential 330-min job and the timeout
during hero_close lost every finished still. These tests pin the fix:
one still per dispatch, no render on PR, upload immediately after render.
"""
import os

WF = os.path.join(os.path.dirname(__file__), "..", ".github", "workflows",
                  "arnob-hero-stage1.yml")

def _text():
    with open(WF) as f:
        return f.read()

def test_one_still_per_dispatch():
    t = _text()
    assert "type: choice" in t
    # No sequential loop over all stills in one job ever again.
    assert "for kind in hero_wide" not in t
    assert t.count("--kind \"$KIND\"") == 1

def test_no_render_on_pr():
    t = _text()
    validate = t.split("render-still:")[0]
    assert "github.event_name == 'pull_request'" in validate
    assert "hero_stage1.py --" not in validate

def test_upload_immediately_after_render():
    t = _text()
    render_at = t.index("Render one Hero still")
    upload_at = t.index("Upload this still artifact immediately")
    between = t[render_at:upload_at]
    # The upload step directly follows the render step: no other render
    # or long step in between that could lose the finished still.
    assert between.count("- name:") == 1
    assert "hashFiles('hero-out/*.png')" in t

def test_resume_key_in_artifact_name():
    t = _text()
    assert "sha256sum scripts/studio/arnob3d/hero_stage1.py" in t
    assert "actions/artifacts?name=$ARTIFACT" in t
