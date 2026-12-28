#!/usr/bin/env bash
# Finish the rendered frames: calm the render noise, scale, vignette, grain, fades, sound and subtitles.
# Light, bloom, motion blur and the ACES tone curve are already in the frames.
#   film/finish.sh <frames dir> <out.mp4> [first frame] [last frame]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
frames=$1 out=$2
total=$(cd "$here" && python3 -c "import timeline as t; print(t.FRAMES)")
first=${3:-1} last=${4:-$total}
n=$((last - first + 1))
at() { python3 -c "print(round($1, 4))"; }
grade="hqdn3d=1.5:1.5:6:6,scale=1920:1080:flags=lanczos,format=gbrp,unsharp=5:5:0.3:3:3:0,vignette=angle=PI/11,noise=alls=1:allf=t,\
fade=t=in:st=0:d=0.6:color=0x1A1210,fade=t=out:st=$(at "$n/24-1.0"):d=1.0:color=0x1A1210,\
scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]"
subs=(-i "$here/subtitles.srt") maps=(-map 2:s -c:s mov_text -metadata:s:s:0 language=eng)
if [ "$first" != 1 ] || [ "$last" != "$total" ]; then subs=() maps=(); fi  # an excerpt goes without
ffmpeg -v error -y -framerate 24 -start_number "$first" -t "$(at "$n/24")" -i "$frames/%05d.png" \
  -ss "$(at "($first-1)/24")" -t "$(at "$n/24")" -i "$here/audio/mix.wav" "${subs[@]}" \
  -filter_complex "[0:v]$grade;[1:a]loudnorm=I=-15:TP=-1.2:LRA=7,aresample=48000,afade=t=in:d=0.1,afade=t=out:st=$(at "$n/24-0.4"):d=0.4[s]" \
  -map "[v]" -map "[s]" "${maps[@]}" -frames:v "$n" \
  -c:v libx264 -preset slow -crf 23 -x264-params aq-mode=3 -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -c:a aac -b:a 224k -metadata title="EtherCAT: one message, one line" -movflags +faststart "$out"
