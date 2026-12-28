"""Where every narration segment starts, from the real length of each clip."""
import json, os, wave

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "script.json")))
FPS = CFG["fps"]
LEAD, TAIL = 1.3, 4.6
GAP = {"field": 0.8, "polling": 0.8, "train": 1.0, "history": 0.9, "clocks": 0.9, "ess": 0.7, "gmt": 0.8, "robots": 0.9, "shape": 2.7, "joint": 2.4, "line": 2.9, "balance": 0.6,
       "late": 1.5, "step": 0.9, "who": 0.9}
CUT = 0.45  # picture cuts this long before the voice comes in


def length(seg_id):
    with wave.open(os.path.join(HERE, "audio", seg_id + ".wav")) as w:
        return w.getnframes() / w.getframerate()


START, DUR, t = {}, {}, LEAD
for s in CFG["segments"]:
    START[s["id"]], DUR[s["id"]] = t, length(s["id"])
    t += DUR[s["id"]] + GAP.get(s["id"], TAIL)
TOTAL = t
FRAMES = round(TOTAL * FPS)
IDS = [s["id"] for s in CFG["segments"]]


def frames(seg_id):
    """First and last frame of a segment's picture."""
    i = IDS.index(seg_id)
    a = 1 if i == 0 else round((START[seg_id] - CUT) * FPS) + 1
    b = FRAMES if i == len(IDS) - 1 else round((START[IDS[i + 1]] - CUT) * FPS)
    return a, b


if __name__ == "__main__":
    for i in IDS:
        print(f"{i:8} voice {START[i]:7.2f}s +{DUR[i]:5.2f}  frames {frames(i)}")
    print(f"total {TOTAL:.2f}s, {FRAMES} frames")
