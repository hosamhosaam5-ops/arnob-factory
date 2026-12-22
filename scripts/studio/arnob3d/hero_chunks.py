"""Per-frame chunk planner for long Hero renders.

Splits a frame range into chunks whose estimated wall time stays under a cap
(default ~5h, inside GitHub's 6h job limit), skips frames already finished
(resume/cache), and emits a JSON matrix for the workflow. Each chunk uploads
its frames as an artifact, so a failed job never loses finished frames.
"""
import argparse, json, os

def plan(start, end, sec_per_frame, cap_s=5*3600, done=()):
    done = set(done)
    per_chunk = max(1, int(cap_s // max(1.0, sec_per_frame)))
    chunks, cur = [], []
    for f in range(start, end+1):
        if f in done: continue
        cur.append(f)
        if len(cur) >= per_chunk:
            chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    return [{"chunk": i, "frames": c, "first": c[0], "last": c[-1],
             "est_s": round(len(c)*sec_per_frame, 1)} for i, c in enumerate(chunks)]

def projection(sec_per_frame, minutes=5, fps=(12, 24), concurrent=20):
    out = {}
    for f in fps:
        frames = minutes*60*f
        cpu_h = frames*sec_per_frame/3600
        out[f"fps{f}"] = {"frames": frames, "cpu_hours": round(cpu_h, 1),
                          "wall_h_1job": round(cpu_h, 1),
                          "wall_h_concurrent": round(cpu_h/max(1, concurrent), 2)}
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, required=True)
    ap.add_argument("--sec-per-frame", type=float, required=True)
    ap.add_argument("--cap-hours", type=float, default=5.0)
    ap.add_argument("--done-dir", default="")
    a = ap.parse_args()
    done = []
    if a.done_dir and os.path.isdir(a.done_dir):
        for n in os.listdir(a.done_dir):
            if n.startswith("frame_") and n.endswith(".png"):
                try: done.append(int(n[6:10]))
                except ValueError: pass
    print(json.dumps({"chunks": plan(a.start, a.end, a.sec_per_frame, a.cap_hours*3600, done),
                      "projection": projection(a.sec_per_frame)}, indent=2))
