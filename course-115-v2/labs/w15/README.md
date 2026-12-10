# W15｜FFmpeg 與短影音合成：可重跑的合成管線

講義：[第 15 章 FFmpeg 與短影音合成](https://hackmd.io/@wiimax/r16xpqYLGg)　互動網頁：[W15 實驗室](https://willismax.github.io/MediaSystem-Python-Course/labs/w15/)　Colab：[W15_FFmpeg與短影音合成.ipynb](../../colab/W15_FFmpeg與短影音合成.ipynb)

```text
分鏡 → timeline.csv → 素材整理（cover／contain／模糊補邊）→ MoviePy 合成（畫面＋旁白）
     → Whisper／SRT → FFmpeg（字幕、背景音樂避讓、編碼）→ ffprobe 驗收 → 播放檢查 → 成品
```

## 檔案

| 檔案 | 做什麼 | 講義 |
| --- | --- | --- |
| `w15_rough_cut.py` | 讀 `timeline.csv`，先檢查（缺檔、空白、重疊、長度），再用 MoviePy 2.x 合成畫面＋標題＋旁白；`--preview` 是預覽模式 | 15.1–15.8、15.15、15.18 |
| `w15_srt.py` | Whisper 段落 → SRT／WebVTT，檢查空字、時間倒退、重疊、行太長、念太快；`--transcribe` 直接呼叫 Whisper | 15.9–15.12 |
| `w15_finish.py` | FFmpeg：背景音樂循環、壓低、旁白時自動避讓、燒錄字幕（或 `--soft` 字幕軌）、編碼、`+faststart`；`--print` 只印指令 | 15.11–15.15 |
| `w15_check_spec.py` | 用 ffprobe 檢查 11 項規格（含 moov 是否在檔頭） | 15.19 |
| `w15_crf_experiment.py` | CRF／preset 控制變因實驗，輸出大小、時間、PSNR、SSIM，並裁出同一位置的細節圖 | 15.16–15.17 |
| `w15_common.py` | 規格常數、執行指令、找繁中字型 | 15.2 |
| `make_sample.py` | 重新產生 `sample/`（一般不用跑） | — |

`sample/` 是示範素材：

- 照片來自 scikit-image 內建範例：火箭（SpaceX，公有領域）、咖啡（Rachel Michetti，CC0）、貓（Stefan van der Walt，CC0）。
- 介面截圖與背景音樂來自 `examples/empty-classroom-radar`，是虛構的示範專題。
- 旁白是 espeak-ng 的機器朗讀，只當作「對齊時間用的佔位聲音」。正式作品請換成自己錄的聲音，或 W12 介紹的 TTS。

## 跑一次

需要：Python 3.10 以上、FFmpeg（要有 libass，`ffmpeg -filters | grep subtitles` 有結果才行），以及系統字型 Noto Sans CJK（Ubuntu／Colab：`apt-get install -y fonts-noto-cjk`）。

```bash
cd course-115-v2/labs/w15
pip install "moviepy>=2.1" pillow numpy fonttools

# 1. 預覽（約 10 秒）：360×640、前 8 秒
python w15_rough_cut.py sample/timeline.csv --voice sample/audio/VO001_narration_v1.m4a -o output/preview_vo.mp4 --preview
python w15_srt.py sample/narration_segments.json output/narration.srt
python w15_finish.py output/preview_vo.mp4 --bgm sample/audio/BGM001_calm-loop_v1.m4a --srt output/narration.srt -o output/preview.mp4 --preview

# 2. 正式版（約 100 秒）
python w15_rough_cut.py sample/timeline.csv --voice sample/audio/VO001_narration_v1.m4a -o output/rough_vo.mp4
python w15_finish.py output/rough_vo.mp4 --bgm sample/audio/BGM001_calm-loop_v1.m4a --srt output/narration.srt -o output/final.mp4
python w15_check_spec.py output/final.mp4

# 3. CRF 實驗（講義基礎練習 3）
python w15_crf_experiment.py output/rough_vo.mp4 --crf 18 23 28 --preset medium --crop 20:60:420:240
```

## 實測結果（2 核心 CPU、沒有 GPU、FFmpeg 6.1、MoviePy 2.1）

| 步驟 | 正式版 | 預覽 |
| --- | --- | --- |
| MoviePy 合成 | 89.1 秒 | 8.8 秒 |
| FFmpeg 字幕＋混音＋編碼 | 11.7 秒 | 1.0 秒 |
| 成品 | 720×1280、27 秒、1.69 MB | 360×640、8 秒、0.71 MB |

| CRF | ultrafast | medium | slow |
| --- | --- | --- | --- |
| 18 | 11.66 MB／2.9 s／SSIM 0.9952 | 2.45 MB／13.3 s／0.9971 | 2.26 MB／18.6 s／0.9972 |
| 23 | 5.87 MB／2.8 s／0.9913 | 1.23 MB／10.8 s／0.9949 | 1.15 MB／13.6 s／0.9950 |
| 28 | 2.78 MB／2.8 s／0.9843 | 0.67 MB／9.2 s／0.9918 | 0.65 MB／11.4 s／0.9917 |
| 35 | 0.99 MB／2.6 s／0.9658 | 0.36 MB／7.9 s／0.9830 | 0.36 MB／8.6 s／0.9829 |

同一個 CRF，ultrafast 的檔案大了好幾倍、品質反而略低：preset 會改變編碼器可用的工具，所以 CRF 數字在不同 preset 之間不能直接比較。一次只改一個變數。

## 改成你們的專題

1. 把素材放進自己的 `image/`、`audio/`。檔名用 W14 的 ID＋版本號，不要有空白。
2. 照分鏡改 `timeline.csv`。前一鏡的 `end` 就是下一鏡的 `start`，總長 15–30 秒。
3. 錄旁白（或用 TTS），在 Colab 用 `python w15_srt.py --transcribe narration.wav narration.srt` 轉字幕，再逐句校對。
4. 先跑預覽，看構圖、字幕、聲音；改到滿意再輸出正式版，最後跑 `w15_check_spec.py` 並做播放檢查。

舊的單檔範例 `../w15_make_short.py`（圖片平均分配旁白長度）仍可使用，適合先理解最簡單的流程。
