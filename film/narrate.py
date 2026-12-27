"""Generate the narration with Gemini TTS, one WAV per segment of script.json.

The key is read from the GEMINI_API_KEY environment variable and is never
written to disk. This model reads style notes aloud, so the text sent is
exactly the script and nothing else. A segment's optional "say" pair swaps in
a phonetic spelling for the voice only; subtitles keep the real one.

    GEMINI_API_KEY=... python3 film/narrate.py [segment ids...]
"""
import base64, json, os, re, sys, time, urllib.error, urllib.request, wave
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "script.json")))


def speak(seg):
    model = seg.get("model", CFG["model"])
    body = {
        "contents": [{"parts": [{"text": seg["text"].replace(*seg.get("say", ("", "")))}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": CFG["voice"]}}},
        },
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]},
    )
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                part = json.load(r)["candidates"][0]["content"]["parts"][0]["inlineData"]
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 4:
                raise
            time.sleep(15 * (attempt + 1))  # free tier: a few per minute, ten per day
    data = base64.b64decode(part["data"])
    out = os.path.join(HERE, "audio", seg["id"] + ".wav")
    if data[:4] == b"RIFF":
        open(out, "wb").write(data)
    else:
        m = re.search(r"rate=(\d+)", part["mimeType"])
        with wave.open(out, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(int(m.group(1)) if m else 24000)
            w.writeframes(data)
    return out


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "audio"), exist_ok=True)
    want = set(sys.argv[1:])
    segs = [s for s in CFG["segments"] if not want or s["id"] in want]
    with ThreadPoolExecutor(3) as ex:
        for p in ex.map(speak, segs):
            print("wrote", os.path.relpath(p, HERE))
