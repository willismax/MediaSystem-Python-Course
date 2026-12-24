# W16｜系統整合、測試與錯誤處理：會好好失敗的管線

互動網頁：[W16 實驗室](https://willismax.github.io/MediaSystem-Python-Course/labs/w16/)　Colab：[W16_系統整合測試與錯誤處理.ipynb](../../colab/W16_系統整合測試與錯誤處理.ipynb)　週講義：[W16 進度小報告與系統測試](../../weeks/W16_進度小報告與系統測試.md)

把 [W15](../w15/) 的四支腳本串成一條管線，並加上系統該有的行為：

```text
0 前置檢查 → 1 旁白（服務＋重試＋本機備援）→ 2 字幕檔 → 3 粗剪合成 → 4 混音、字幕、編碼 → 5 驗收
```

1. **提早失敗**：能在合成前抓到的錯誤，第 0 步一次列完。
2. **訊息清楚**：每個問題都說什麼壞了（msg）、在哪裡（where）、怎麼修（fix）。
3. **停在合理的位置**：一步失敗就停，其餘標成「沒有執行」；成品先寫 `.part.mp4`，成功才改名。
4. **保護原始素材**：只寫 `output/`；輸出資料夾和素材同一個時直接擋下。

## 檔案

| 檔案 | 做什麼 |
| --- | --- |
| `project.json` | 描述專題：時間軸、旁白（來源服務與備援）、背景音樂、字幕段落、輸出位置。預設指向 W15 示範素材 |
| `w16_preflight.py` | 前置檢查：缺檔、格式、壞檔、路徑寫法、時間軸空白／重疊、總長、旁白長度、字幕、工具、輸出位置。`--json` 給程式用 |
| `w16_pipeline.py` | 整條管線。`--preview` 預覽、`--outage tts` 模擬服務故障、`--force` 忽略前置檢查（示範用）。每次留下 `run_log.json` |
| `w16_faults.py` | 故障注入：從示範專題做出 13 個正常／邊界／錯誤情境到 `output/faults/` |
| `tests/` | pytest：三類測試、一次列完所有錯誤、不修改原始素材、重試、失敗不留影片；`--render` 再跑 4 個真的合成的測試 |

## 跑一次

需要的環境和 W15 一樣（Python 3.10+、FFmpeg 含 libass、Noto Sans CJK、`moviepy>=2.1`），另外 `pip install pytest`。

```bash
cd course-115-v2/labs/w16
python w16_preflight.py project.json                 # 前置檢查，0.3 秒
python w16_pipeline.py project.json --preview        # 預覽管線，約 13 秒
python w16_pipeline.py project.json --preview --outage tts   # 服務掛掉 → 重試 3 次 → 改用本機旁白
python w16_faults.py --all                           # 做出 13 個情境並各跑一次前置檢查
python -m pytest -q                                  # 21 個測試，約 4 秒
python -m pytest -q --render                         # 共 25 個測試，約 1 分鐘
python w16_pipeline.py project.json                  # 正式版，約 2 分鐘
```

## 情境與實測結果（2 核心 CPU、沒有 GPU、預覽模式）

| 情境 | 類型 | 有前置檢查 | 關掉前置檢查（`--force`） |
| --- | --- | --- | --- |
| `normal` | 正常 | 完成，13.8 秒；警告貓圖只有 451×300 | — |
| `boundary_panorama` | 邊界 | 完成；警告 EXTREME_CROP | — |
| `boundary_voice_near_end` | 邊界 | 完成；警告 VOICE_NEAR_END | — |
| `boundary_long_subtitle` | 邊界 | 完成；警告 SUB_TOO_MANY_LINES | — |
| `boundary_missing_bgm` | 邊界 | 降級完成：只有旁白 | — |
| `error_missing_image` | 錯誤 | 0.1 秒停下：MISSING_ASSET | 粗剪時停下（W15 自己的檢查） |
| `error_unsupported_format` | 錯誤 | 0.1 秒停下：UNSUPPORTED_FORMAT | 粗剪時變成 Pillow traceback |
| `error_renamed_file` | 錯誤 | 0.1 秒停下：BROKEN_IMAGE | 粗剪時變成 Pillow traceback |
| `error_windows_path` | 錯誤 | 0.1 秒停下：BAD_PATH | 只說「找不到素材」 |
| `error_voice_too_long` | 錯誤 | 0.1 秒停下：VOICE_TOO_LONG | 粗剪載入音檔後停下 |
| `error_timeline_overlap` | 錯誤 | 0.1 秒停下：TIMELINE_OVERLAP | 粗剪時停下 |
| `error_service_down` | 錯誤 | 旁白這步停下（重試 3 次、沒有備援） | 同左：服務狀態只有呼叫時才知道 |
| `error_output_into_source` | 錯誤 | 0.1 秒停下：OUTPUT_OVERWRITES_SOURCE | **「成功」，成品寫進素材資料夾** |

正式版整條管線 116 秒（粗剪 MoviePy 約 109 秒、FFmpeg 7 秒），11/11 項規格符合。

## 改成你們的專題

1. 複製 `project.json` 到自己的專案資料夾，路徑全部改成相對路徑、正斜線、檔名不含空白。
2. 旁白或圖片來自生成服務時，填 `service`，並在 `file` 留一份本機備援、`fallback` 設成 `"file"`。
3. 先讓 `w16_preflight.py` 沒有 error，再跑 `--preview`，最後跑正式版。
4. W16 繳交的「三類測試紀錄」：至少各一個正常、邊界、錯誤情境的 `run_log.json`，或 pytest 的輸出。
