# W15 FFmpeg 與短影音合成：教學動畫（HyperFrames）

三支無聲教學動畫，上課時由老師口述搭配，並嵌入 `docs/labs/w15/` 的網頁實驗室。
用 [HyperFrames](https://github.com/heygen-com/hyperframes)（「寫 HTML，渲染成影片」）製作，版本 **0.9.45**，做法與 `../w14-15/` 相同，但這個資料夾自成一套。

| 資料夾 | 主題 | 長度 | 成品 |
| --- | --- | --- | --- |
| `w15-1-timeline/` | 時間軸是合成的核心：分鏡表每一列變成時間軸上的一段、總長＝最後一鏡的 end、Layer 疊圖、Cover 與 Contain、合成前的兩條規則 | 40 s | `docs/labs/w15/media/w15-1-timeline.mp4` |
| `w15-2-ffmpeg-command/` | 讀懂一行 FFmpeg：輸入 → 解碼 → 濾鏡 → 編碼 → 封裝 → 輸出、`-c copy` 只搬串流、濾鏡不能和 `-c copy` 同時用、背景音樂避讓的濾鏡圖 | 42 s | `docs/labs/w15/media/w15-2-ffmpeg-command.mp4` |
| `w15-3-one-variable/` | 一次只改一個變數：預覽模式省下的時間、只改 CRF、只改 preset、兩個一起改就說不清、能播放 ≠ 可交付 | 37 s | `docs/labs/w15/media/w15-3-one-variable.mp4` |

規格：1280×720、30 fps、H.264 yuv420p、無音軌、moov 在檔頭。

### 畫面上的數字

全部來自 `course-115-v2/labs/w15/` 的實測（2 核心 CPU、FFmpeg 6.1、libx264、MoviePy 2.1）：

| 項目 | 值 |
| --- | --- |
| 正式版一輪（MoviePy 89.1 s ＋ FFmpeg 11.7 s） | 100.8 s |
| 預覽一輪（8.8 s ＋ 1.0 s） | 9.8 s |
| 改 8 輪 | 8 × 100.8 ＝ 806 s ≈ 13 分 26 秒；8 × 9.8 ＋ 100.8 ＝ 179 s ≈ 2 分 59 秒 |
| 軟字幕 `-c copy` ／ 燒錄字幕 | 0.08 s ／ 11.7 s（長條照比例） |
| CRF 18／23／28／35（medium） | 2.45／1.23／0.67／0.36 MB；SSIM 0.9971／0.9949／0.9918／0.9830 |
| preset ultrafast／medium／slow（CRF 23） | 5.87／1.23／1.15 MB；2.8／10.8／13.6 s |
| 混音直接相加的峰值 | 1.29 倍滿刻度 |

第 1 支的照片是 scikit-image 範例圖（火箭：公有領域；貓：CC0），第 3 支的放大圖是 CRF 實驗裁出的同一位置。

## 需求

- Node.js ≥ 22、FFmpeg
- 渲染用的 Chrome：`npx hyperframes browser ensure` 會自動下載；已經有 Chrome／Chromium 時，可以用環境變數 `HYPERFRAMES_BROWSER_PATH` 指定
- 只有「改了畫面上的中文字」才需要：Python 3 + `pip install fonttools brotli`，以及系統字型 Noto Sans CJK（Ubuntu：`sudo apt install fonts-noto-cjk`）

```bash
cd course-115-v2/animations/w15
npm install
npx hyperframes doctor
```

## 預覽與重新渲染

```bash
npm run preview:1             # = npx hyperframes preview w15-1-timeline
npm run fonts                 # 改過中文字之後重新裁字型
npm run lint                  # 三支都要 0 error（nested_structure、track_too_dense 是結構建議）
npm run render                # 三支依序輸出到 docs/labs/w15/media/
```

海報圖（`<同名>.jpg`）用 ffmpeg 從成品擷取一格：

```bash
M=../../../docs/labs/w15/media
ffmpeg -ss 14.5 -i $M/w15-1-timeline.mp4 -frames:v 1 -q:v 3 $M/w15-1-timeline.jpg
ffmpeg -ss 14 -i $M/w15-2-ffmpeg-command.mp4 -frames:v 1 -q:v 3 $M/w15-2-ffmpeg-command.jpg
ffmpeg -ss 21 -i $M/w15-3-one-variable.mp4 -frames:v 1 -q:v 3 $M/w15-3-one-variable.jpg
```
