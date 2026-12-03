#!/usr/bin/env python3
"""素材包預檢：storyboard.csv ↔ ASSET_LOG.csv 對得起來嗎？檔案都在嗎？來源與授權有填嗎？

    python3 tools/preflight.py

每一項印出 PASS / WARNING / ERROR；有任何 ERROR 時結束代碼為 1（可以放進 CI 或交件前檢查）。
檢查項目：
  1. 兩個 CSV 的欄位名稱和課程範本一致
  2. ASSET_LOG 的 id 不重複、檔名符合 <素材ID>_<描述>_v<版本>.<副檔名>
  3. 分鏡用到、但 ASSET_LOG 沒登記的 id（unknown）→ ERROR
  4. ASSET_LOG 登記了、但沒有分鏡用到的 id（unused）→ WARNING（字型與成品這類「全片共用」的類型除外）
  5. 檔案存在、source 與 license_or_consent 不是空白、generated 是四種分類之一
  6. 分鏡時間連續、不重疊、總長不超過 30 秒
"""
import csv
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SB_HEADER = ["shot_id", "start", "end", "visual", "voice", "text", "audio", "asset_ids", "transition", "notes"]
LOG_HEADER = ["id", "filename", "type", "source", "license_or_consent", "generated",
              "tool_and_date", "edits", "intended_use", "notes"]
GENERATED = {"Original", "AI-assisted", "AI-generated", "Human-edited"}
GLOBAL_TYPES = {"font", "video"}          # 全片共用或成品，不必出現在分鏡表
NAME_RE = re.compile(r"^(?P<id>[A-Z]+\d{3})_[A-Za-z0-9][A-Za-z0-9-]*_v\d+\.[a-z0-9]+$")
MAX_DURATION = 30.0

results = []


def report(level, msg):
    results.append(level)
    print(f"{level:<7} {msg}")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


sb_head, shots = read("storyboard.csv")
log_head, assets = read("ASSET_LOG.csv")

# 1 欄位
for name, got, want in (("storyboard.csv", sb_head, SB_HEADER), ("ASSET_LOG.csv", log_head, LOG_HEADER)):
    if got == want:
        report("PASS", f"{name} 欄位與範本一致（{len(want)} 欄）")
    else:
        report("ERROR", f"{name} 欄位不一致：{got}")

# 2 id 與檔名
ids = [a["id"].strip() for a in assets]
dups = sorted({i for i in ids if ids.count(i) > 1})
if dups:
    report("ERROR", f"ASSET_LOG 有重複的 id：{', '.join(dups)}")
else:
    report("PASS", f"ASSET_LOG 共 {len(ids)} 個 id，沒有重複")
for a in assets:
    base = os.path.basename(a["filename"].strip())
    m = NAME_RE.match(base)
    if not m:
        report("WARNING", f"{a['id']} 檔名不符合 <ID>_<描述>_v<版本>.<副檔名>：{base}")
    elif m.group("id") != a["id"].strip():
        report("ERROR", f"{a['id']} 的檔名開頭是 {m.group('id')}，id 與檔名對不起來")

# 3、4 分鏡 ↔ 素材
used = {}
for s in shots:
    for i in filter(None, (x.strip() for x in s["asset_ids"].split(";"))):
        used.setdefault(i, []).append(s["shot_id"])
known = set(ids)
unknown = sorted(set(used) - known)
for i in unknown:
    report("ERROR", f"分鏡 {', '.join(used[i])} 用到 {i}，但 ASSET_LOG 沒有登記（unknown／missing）")
if not unknown:
    report("PASS", f"分鏡用到的 {len(used)} 個 id 都在 ASSET_LOG 裡")
types = {a["id"].strip(): a["type"].strip() for a in assets}
unused = sorted(i for i in known - set(used) if types.get(i) not in GLOBAL_TYPES)
for i in unused:
    report("WARNING", f"{i}（{types.get(i)}）登記了但沒有任何分鏡使用（unused）")
if not unused:
    report("PASS", "沒有登記了卻沒用到的素材（字型、成品除外）")

# 5 檔案、來源、授權、分類
missing = 0
for a in assets:
    aid = a["id"].strip()
    path = os.path.join(ROOT, a["filename"].strip())
    if not os.path.isfile(path):
        missing += 1
        report("ERROR", f"{aid} 找不到檔案：{a['filename']}")
    for col in ("source", "license_or_consent"):
        if not a[col].strip():
            report("ERROR", f"{aid} 的 {col} 是空白")
    if a["generated"].strip() not in GENERATED:
        report("WARNING", f"{aid} 的 generated 應為 {sorted(GENERATED)} 之一，目前是「{a['generated']}」")
if not missing:
    report("PASS", f"ASSET_LOG 的 {len(assets)} 個檔案都存在")
if all(a["source"].strip() and a["license_or_consent"].strip() for a in assets):
    report("PASS", "每個素材都有 source 與 license_or_consent")

# 6 時間軸
t, ok = 0.0, True
for s in shots:
    a, b = float(s["start"]), float(s["end"])
    if abs(a - t) > 1e-6:
        ok = False
        report("ERROR" if a < t else "WARNING", f"{s['shot_id']} 從 {a} s 開始，前一鏡結束在 {t} s（{'重疊' if a < t else '有空檔'}）")
    if b <= a:
        ok = False
        report("ERROR", f"{s['shot_id']} 結束時間 {b} 不大於開始時間 {a}")
    t = b
if t > MAX_DURATION:
    ok = False
    report("ERROR", f"分鏡總長 {t} s，超過 {MAX_DURATION} s")
if ok:
    report("PASS", f"{len(shots)} 個鏡頭時間連續，總長 {t:g} s")

e, w = results.count("ERROR"), results.count("WARNING")
print(f"\n結果：{results.count('PASS')} PASS、{w} WARNING、{e} ERROR → {'不通過' if e else '通過'}")
sys.exit(1 if e else 0)
