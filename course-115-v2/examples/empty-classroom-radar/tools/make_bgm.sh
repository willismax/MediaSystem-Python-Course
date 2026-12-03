#!/usr/bin/env bash
# 用 FFmpeg 的 aevalsrc 合成 30 秒平靜的和弦循環（C–Am–F–G，每個和弦 3.75 秒，兩輪）。
# 不用任何外部音檔，所以沒有授權問題。輸出：audio/BGM001_calm-loop_v1.m4a（AAC 128 kbps，約 -20 LUFS）
#   bash tools/make_bgm.sh
set -euo pipefail
cd "$(dirname "$0")/.."
C='floor(mod(t,15)/3.75)'
pick() { echo "if(eq($C,0),$1,if(eq($C,1),$2,if(eq($C,2),$3,$4)))"; }
F1=$(pick 261.63 220 174.61 196)      # 和弦第一音
F2=$(pick 329.63 261.63 220 246.94)   # 第三音
F3=$(pick 392.00 329.63 261.63 293.66) # 第五音
FB=$(pick 65.41 55 87.31 49)          # 低音
M='mod(t,3.75)'
ENV="min(1,$M/0.5)*min(1,(3.75-$M)/0.7)"          # 每個和弦淡入淡出，接縫不爆音
BELL="0.10*sin(2*PI*2*$F3*t)*exp(-5*mod(t,0.9375))"  # 每拍一聲輕的鐘聲（BPM 64）
EXPR="(0.16*(sin(2*PI*$F1*t)+sin(2*PI*$F2*t)+0.8*sin(2*PI*$F3*t))+0.22*sin(2*PI*2*$FB*t))*$ENV+$BELL*$ENV"
mkdir -p audio source
ffmpeg -hide_banner -loglevel error -y \
  -f lavfi -i "aevalsrc=exprs='$EXPR':s=44100:d=30" \
  -af "lowpass=f=2800,aecho=0.8:0.7:60|120:0.25|0.15,pan=stereo|c0=c0|c1=c0,afade=t=in:d=0.6,afade=t=out:st=27.5:d=2.5,loudnorm=I=-20:TP=-3:LRA=7" \
  -ar 44100 -c:a aac -b:a 128k -t 30 audio/BGM001_calm-loop_v1.m4a
echo "audio/BGM001_calm-loop_v1.m4a"
ffmpeg -hide_banner -i audio/BGM001_calm-loop_v1.m4a -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|Peak:" | tail -2
