#!/bin/bash
# TikTok (personal account) ignores the custom thumbnail sent via Metricool and uses the FIRST FRAME as cover.
# This makes a TikTok-only copy whose first frame (1/30 s) is the cover image, then the normal video.
# Usage: scripts/tiktok_cover.sh video.mp4 cover.jpg out_tiktok.mp4
set -e
V="$1"; C="$2"; O="$3"
ffmpeg -nostdin -loglevel error -y -loop 1 -framerate 30 -t 0.0334 -i "$C" -i "$V" -filter_complex \
 "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,trim=end_frame=1,format=yuv420p[c];\
  [1:v]fps=30,setsar=1,format=yuv420p[v];[c][v]concat=n=2:v=1:a=0[vo];[1:a]adelay=33:all=1[ao]" \
 -map "[vo]" -map "[ao]" -c:v libx264 -crf 25 -preset veryfast -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart "$O"
