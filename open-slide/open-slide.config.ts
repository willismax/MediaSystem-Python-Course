import type { OpenSlideConfig } from '@open-slide/core';

// 部署到 GitHub Pages 時網站掛在 /MediaSystem-Python-Course/slides/ 底下，
// 由 scripts/build-pages.mjs 透過環境變數 OPEN_SLIDE_BASE 指定；本機開發不設定，維持 '/'。
declare const process: { env: Record<string, string | undefined> };

const openSlideConfig: OpenSlideConfig = {
  base: process.env.OPEN_SLIDE_BASE || '/',
};

export default openSlideConfig;
