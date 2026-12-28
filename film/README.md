# One message, one line: a short film about EtherCAT

A three-minute narrated 3D film: the idea, the history, the science of the
timing, how big science and factories use it, and why it matters so much in
humanoid robots. The real TALOS robot goes from blueprint to exploded view to
assembly, balances, falls and walks. Modelled, animated and rendered in Blender
from Python; narrated with Gemini TTS (voice "Charon").

## Rebuild it

```bash
pip install bpy numpy scipy                        # Blender 5.x as a module, Python 3.13
GEMINI_API_KEY=... python3 film/narrate.py         # optional: the voice clips are already in audio/
python3 film/score.py                              # audio/mix.wav, subtitles.srt
python3 film/build.py ethercat.blend               # the whole film; add e.g. "shape,joint" to build only those
python3 film/render.py ethercat.blend frames 1-4725   # resumable, and several copies can share the folder
film/finish.sh frames ethercat.mp4
```

Frames are ray traced at 1280x720 with 4 samples a pixel and a denoiser, then
scaled to 1080p. `look.renderer()` holds the size and sample count: raise both
if you have a GPU.

| File | What it does |
|---|---|
| `script.json` | Narration text, voice and model |
| `timeline.py` | Start of every segment, worked out from the length of each voice clip |
| `look.py` | Light, sky, materials, bloom, motion blur and tone curve |
| `kit.py` | Shapes, lettering, stages and keyframe baking |
| `build.py` | The sets up to the robots chapter, their motion and the camera |
| `robot.py` | The humanoid chapter: blueprint, exploded view, assembly, balance, fall, step |
| `blueprint.py` | Line drawing from real meshes: creases, hidden-line removal, drawing order |
| `talos.py`, `x1.py` | Rigs for the two real robots; leg and arm kinematics |
| `actuator.py` | The joint's insides |
| `humanoid.py` | The generic figure, now only the drawing that stands for LOLA |
| `score.py` | Synthesised music and effects, voice mix, subtitles |

## The look

| Asked for | How it is done |
|---|---|
| Golden-hour sun, soft shadows | One sun lamp 2.2 degrees wide, 4 to 15 degrees above the horizon, lined up with the sun in a sunset sky photograph |
| Procedural texture, roughness | Every surface is noise driven: brushed metal, enamel, rubber, polished concrete with saw cuts and damp patches |
| Reflection | Ray-traced floors and metals |
| Ambient occlusion | Fast GI after the first bounces |
| Subsurface scattering | The robots' white shells and the resin parts |
| Bloom, motion blur | Compositor glare; half-frame shutter in the renderer |
| Tone mapping | Blender's ACES 2.0 view transform |

## Real models

| Model | Source | Licence |
|---|---|---|
| TALOS, PAL Robotics | [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie/tree/main/pal_talos) | Apache-2.0, `assets/talos/LICENSE` |
| X1, AgiBot | [agibot_x1_train](https://github.com/AgibotTech/agibot_x1_train) | BSD-3-Clause, `assets/x1/LICENSE` |
| Sunset sky | [Poly Haven](https://polyhaven.com/a/kloppenheim_06_puresky) | CC0 |

The shells and joint axes are the makers' own. The cable, the glowing rings and
the inside of the joint (`actuator.py`) are teaching models, not PAL Robotics'
design. No public model of LOLA exists that we could find, so it is shown as a
line drawing of a generic figure.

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
| TALOS: 1.75 m, 95 kg, 32 joints, EtherCAT, control loop at 1 kHz or faster | [PAL Robotics, TALOS datasheet](https://pal-robotics.com/wp-content/uploads/2024/05/Datasheet-TALOS.pdf) |
| LOLA at TU Munich runs on EtherCAT | [Sygulla et al., An EtherCAT-Based Real-Time Control System Architecture for Humanoid Robots](https://mediatum.ub.tum.de/doc/1394924/document.pdf) |
| Several AgiBot models use EtherCAT, for its real-time behaviour and low latency at the joints | [ETG press release, 9,000th member](https://www.pressebox.de/inaktiv/ethercat-technology-group-nuremberg/agibot-ist-9-000-mitglied-der-ethercat-technology-group/boxid/1320621) (German) |
| AgiBot X1's main controller reaches its limbs over EtherCAT at up to 1 kHz | [AgiBot, DCU driver module](https://github.com/AgibotTech/agibot_x1_infer/blob/main/doc/dcu_driver_module/dcu_driver_module.md) |
| Synchronised data transfer is "critically important for stable and robust control"; daisy-chained leg controllers | [PANDORA humanoid, arXiv 2407.18558](https://arxiv.org/pdf/2407.18558) |

The fall caused by one late reading is a dramatisation: real robots filter and
cross-check their sensors.

The other models are illustrations, not engineering drawings. EtherCAT is a registered
trademark of Beckhoff Automation; this film is independent of Beckhoff, the ETG,
PAL Robotics, TU Munich and AgiBot.

Lettering: Barlow Condensed, SIL Open Font License (`fonts/OFL.txt`).
