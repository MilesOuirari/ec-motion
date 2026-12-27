# One message, one line: a short film about EtherCAT

A 1:46 narrated 3D explainer: the idea, the history, the science of the timing,
and how big science and factories use it. Modelled, animated and rendered in
Blender from Python; narrated with Gemini TTS (voice "Charon").

## Rebuild it

```bash
pip install bpy numpy scipy                        # Blender 5.x as a module, Python 3.13
GEMINI_API_KEY=... python3 film/narrate.py         # optional: the voice clips are already in audio/
python3 film/score.py                              # audio/mix.wav, subtitles.srt
python3 film/build.py ethercat.blend               # the whole film as one keyframed scene
python3 film/render.py ethercat.blend frames 1-2551   # resumable; about 2 s a frame on 4 cores
film/finish.sh frames ethercat.mp4
```

| File | What it does |
|---|---|
| `script.json` | Narration text, voice and model |
| `timeline.py` | Start of every segment, worked out from the length of each voice clip |
| `kit.py` | Painted-light materials, projected shadows, keyframe baking |
| `build.py` | The eight sets, their motion and the camera |
| `score.py` | Synthesised music and effects, voice mix, subtitles |

Cue times inside a set (for example the plug clicking home on "met ordinary
Ethernet") follow the pauses in these particular recordings. After re-recording
a clip, check the cues in the matching `set_*` function.

The Gemini free tier allows about ten requests a day per TTS model.

## Where the facts come from

| Claim | Source |
|---|---|
| Lightbus, 1989, optical fibre, 2.5 Mbit/s, already processing on the fly; EtherCAT first shown at Hannover Messe, April 2003 | [Beckhoff, 20 years of EtherCAT](https://www.beckhoff.com/en-en/company/news/powerful-and-future-proof-technology-plus-an-active-community.html) |
| EtherCAT Technology Group, 26 November 2003, 33 founding members | [ETG press release 01/2004](https://www.ethercat.org/download/press/etg_012004_en.pdf), [06/2023](https://www.ethercat.org/download/press/etg_062023_en.pdf) |
| IEC 61158 in 2007; processing on the fly; distributed clocks well under 1 µs | [Wikipedia: EtherCAT](https://en.wikipedia.org/wiki/EtherCAT) |
| About 5 ns of delay per metre of cable | Textbook propagation speed in copper, roughly two thirds of light speed |
| European Spallation Source uses EtherCAT for the accelerator's actuators | [ICALEPCS 2019, WEPHA046](https://accelconf.web.cern.ch/icalepcs2019/papers/wepha046.pdf), [ICALEPCS 2017, MOCPL05](https://accelconf.web.cern.ch/icalepcs2017/papers/mocpl05.pdf) |
| Giant Magellan Telescope designed around EtherCAT, more than 3,000 axes | [Beckhoff / GMTO, 2020](https://www.beckhoff.com/en-us/company/news/giant-magellan-telescope-with-site-wide-real-time-connectivity-and-3-000-precisely-controlled-servo-axes.html) |
| More than 100 million nodes installed (105.2 million, April 2026) | [Wiley Industry News](https://wileyindustrynews.com/en/news/ethercat-passes-the-100-million-mark) |

The models are illustrations, not engineering drawings. EtherCAT is a registered
trademark of Beckhoff Automation; this film is independent of Beckhoff and the ETG.

Lettering: Barlow Condensed, SIL Open Font License (`fonts/OFL.txt`).
