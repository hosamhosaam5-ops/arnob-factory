import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "studio"))

from publish_metadata import generate_metadata, hashtag


def test_letter_lesson_metadata():
    meta = generate_metadata({"series": "letters", "subjectArabic": "حرف الباء", "tags": ["حرف الباء"]})
    assert "حرف الباء" in meta["title"]
    assert meta["hashtags"] and all(h.startswith("#") for h in meta["hashtags"])
    assert "#حرف_الباء" in meta["hashtags"]
    assert meta["madeForKids"] is True
    assert meta["externalUpload"] is False


def test_short_metadata_and_hashtag_cleanup():
    meta = generate_metadata({"kind": "short", "subjectArabic": "أرنوب والجزر"})
    assert "شورت" in meta["title"]
    assert hashtag("  حرف الباء! ") == "#حرف_الباء"
    assert hashtag("   ") == ""
