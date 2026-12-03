# 字型

`NotoSansTC-500.woff2`、`NotoSansTC-900.woff2` 由 Noto Sans CJK TC（Medium、Black）裁出 Big5 常用字與常用標點的子集，每檔約 2 MB，低於 HyperFrames CLI 的 2 MB 內嵌上限。

- 授權：SIL Open Font License 1.1（<https://openfontlicense.org>）
- 原始字型：<https://github.com/notofonts/noto-cjk>

不在子集內的罕用字會改用系統字型顯示，輸出前請用 `npx hyperframes snapshot` 確認。
