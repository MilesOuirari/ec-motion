#!/usr/bin/env bash
# Grade the rendered frames, add sound and subtitles.
#   film/finish.sh <frames dir> <out.mp4>
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
frames=$1 out=$2
# frames of the night sets, where lamps may glow
night=$(cd "$here" && python3 -c "
import timeline as t
print('+'.join('between(n,%d,%d)' % (t.frames(a)[0] - 1, t.frames(b)[1] - 1) for a, b in (('clocks', 'gmt'), ('body', 'late'))))")
last=$(cd "$here" && python3 -c "import timeline as t; print(t.FRAMES)")
grade="format=gbrp,split[a][b];\
[b]curves=all='0/0 0.5/0 1/1',scale=480:-2,gblur=sigma=7,scale=1920:1080:flags=bicubic[glow];\
[a][glow]blend=all_mode=screen:all_opacity=0.55:enable='$night',\
vignette=angle=PI/9,noise=alls=2:allf=t,\
fade=t=in:st=0:d=0.5:color=0xD3D9D5,fade=t=out:st=$(python3 -c "print($last/24-0.9)"):d=0.9:color=0xD3D9D5,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]"
ffmpeg -v error -stats -y -framerate 24 -start_number 1 -i "$frames/%05d.png" \
  -i "$here/audio/mix.wav" -i "$here/subtitles.srt" \
  -filter_complex "[0:v]$grade;[1:a]loudnorm=I=-15:TP=-1.2:LRA=7,aresample=48000[s]" \
  -map "[v]" -map "[s]" -map 2:s -frames:v "$last" \
  -c:v libx264 -preset slow -crf 17 -tune animation -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -c:a aac -b:a 224k -c:s mov_text -metadata:s:s:0 language=eng \
  -metadata title="EtherCAT: one message, one line" -movflags +faststart "$out"
