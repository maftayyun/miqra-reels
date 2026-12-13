#!/usr/bin/env bash
# make_reel.sh OUT.mp4 BIRD.mp3 slide1 slide2 ...
# 1080x1920 slideshow. Each slide is shown whole (never cropped) over a blurred
# copy of itself, with a very slow zoom and soft crossfades. A low bird-sound bed
# fades in and out. Cover and closing slides are short; text slides get more time.
set -euo pipefail
out=$1; bird=$2; shift 2; slides=("$@"); n=${#slides[@]}
EDGE=${EDGE_SECONDS:-5}; TEXT=${TEXT_SECONDS:-11}; xf=0.8; fps=30
durs=(); for ((i=0;i<n;i++)); do if (( i==0 || i==n-1 )); then durs+=($EDGE); else durs+=($TEXT); fi; done
args=(); fc=""
for ((i=0;i<n;i++)); do
  d=${durs[$i]}
  args+=(-loop 1 -t "$d" -i "${slides[$i]}")
  fc+="[$i:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:2,eq=brightness=-0.15[bg$i];"
  fc+="[$i:v]scale=1000:1778:force_original_aspect_ratio=decrease,setsar=1[fg$i];"
  fc+="[bg$i][fg$i]overlay=(W-w)/2:(H-h)/2,scale=2160:3840,zoompan=z='min(1+0.0003*on,1.03)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=$((d*fps)):s=1080x1920:fps=$fps,format=yuv420p[v$i];"
done
prev="v0"; t=0
for ((i=1;i<n;i++)); do
  t=$(python3 -c "print(round($t+${durs[$((i-1))]}-$xf,2))")
  fc+="[$prev][v$i]xfade=transition=fade:duration=$xf:offset=$t[x$i];"; prev="x$i"
done
total=$(python3 -c "print(round($t+${durs[$((n-1))]},2))")
fo=$(python3 -c "print(round($total-2.5,2))")
fc+="[$n:a]aloop=loop=-1:size=2e9,atrim=0:$total,volume=${BIRD_VOLUME:-0.22},afade=t=in:d=2,afade=t=out:st=$fo:d=2.5[a]"
ffmpeg -y -v error "${args[@]}" -i "$bird" -filter_complex "$fc" -map "[$prev]" -map "[a]" \
  -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -r $fps -c:a aac -b:a 128k -movflags +faststart -t "$total" "$out"
echo "$total"
