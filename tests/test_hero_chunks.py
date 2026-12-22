import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "studio", "arnob3d"))
from hero_chunks import plan, projection

def test_chunks_respect_cap():
    chunks = plan(1, 1000, sec_per_frame=600, cap_s=5*3600)
    assert all(c["est_s"] <= 5*3600 for c in chunks)
    assert sum(len(c["frames"]) for c in chunks) == 1000

def test_resume_skips_done():
    chunks = plan(1, 10, sec_per_frame=60, done=[1,2,3,7])
    frames = [f for c in chunks for f in c["frames"]]
    assert frames == [4,5,6,8,9,10]

def test_projection_math():
    p = projection(60)
    assert p["fps12"]["frames"] == 3600 and p["fps12"]["cpu_hours"] == 60.0
    assert p["fps24"]["cpu_hours"] == 120.0
    assert p["fps24"]["wall_h_concurrent"] == 6.0
