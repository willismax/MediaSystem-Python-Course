#!/usr/bin/env python3
"""字幕的唯一來源：這裡改一次，同時產生
  1. subtitle/SUB001_captions_v1.srt（軟字幕／交給剪輯軟體）
  2. hyperframes/radar-short/compositions/captions.html（燒錄字幕）
    python3 tools/captions.py
「｜」是燒錄字幕的換行位置（SRT 也照著換行）。改完要重跑 hyperframes 的 npm run fonts。
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# (開始秒, 結束秒, 文字)；時間對齊 VIDEO_BRIEF 的時間預算與 storyboard.csv
CUES = [
    (0.2, 2.9, "下課了，｜哪間教室現在能讀書？"),
    (3.0, 5.4, "我們問了 32 位同學，"),
    (5.4, 7.9, "平均要花 6 分半，｜一間一間推門找。"),
    (8.0, 11.0, "打開空教室雷達，｜綠色就是現在空著。"),
    (11.0, 14.0, "點一下，｜看得到空到幾點、有沒有插座。"),
    (14.0, 17.0, "用篩選，｜只留下有插座的教室。"),
    (17.0, 19.9, "按導航，直接走過去。"),
    (20.0, 22.9, "試用的 8 位同學，"),
    (22.9, 25.9, "平均 28 秒就找到教室。"),
    (26.0, 29.8, "空教室雷達，｜30 秒內找到能用的空教室。"),
]


def ts(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


srt = []
for i, (a, b, text) in enumerate(CUES, 1):
    srt.append(f"{i}\n{ts(a)} --> {ts(b)}\n{text.replace('｜', chr(10))}\n")
with open(os.path.join(ROOT, "subtitle", "SUB001_captions_v1.srt"), "w", encoding="utf-8") as f:
    f.write("\n".join(srt))

items = []
for i, (a, b, text) in enumerate(CUES, 1):
    html = "<br />".join(text.split("｜"))
    items.append(
        f'    <div class="cap clip" id="cap-{i:02d}" data-start="{a}" data-duration="{round(b - a, 2)}" data-track-index="2">'
        f'<p class="cap-t" id="cap-{i:02d}-t">{html}</p></div>'
    )
tweens = "\n".join(
    f'      tl.fromTo("#cap-{i:02d}-t", {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: 0.15, ease: "power2.out" }}, {a});'
    for i, (a, b, _) in enumerate(CUES, 1)
)
page = f"""<!-- 燒錄字幕（自動產生，請改 tools/captions.py 再重跑）。字幕框底邊在 y=944，整塊在安全區內（下 320 px 不放字）。 -->
<template>
  <style>
    @font-face {{ font-family: "Noto Sans TC"; font-weight: 500; src: url("assets/fonts/FONT001_NotoSansTC-500-subset_v1.woff2") format("woff2"); }}
    #root {{ position: absolute; inset: 0; font-family: "Noto Sans TC", sans-serif; pointer-events: none; }}
    .cap {{ position: absolute; left: 64px; width: 592px; bottom: 336px; display: flex; justify-content: center; }}
    .cap-t {{ max-width: 592px; text-align: center; font-size: 36px; font-weight: 500; line-height: 1.4; color: #fff;
      background: rgba(23, 32, 51, 0.88); border-radius: 18px; padding: 10px 24px; }}
  </style>
  <div id="root" data-composition-id="captions" data-width="720" data-height="1280">
{chr(10).join(items)}
  </div>
  <script>
    (function () {{
      var tl = gsap.timeline({{ paused: true }});
{tweens}
      window.__timelines["captions"] = tl;
    }})();
  </script>
</template>
"""
with open(os.path.join(ROOT, "hyperframes", "radar-short", "compositions", "captions.html"), "w", encoding="utf-8") as f:
    f.write(page)
print(f"{len(CUES)} 句字幕 -> subtitle/SUB001_captions_v1.srt, hyperframes/radar-short/compositions/captions.html")
