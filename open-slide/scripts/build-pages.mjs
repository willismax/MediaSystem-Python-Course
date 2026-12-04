// 把簡報建置成 GitHub Pages 用的靜態網站：
//   1. 輸出到 ../docs/slides（GitHub Pages 從 main 的 /docs 部署）
//   2. 產生 ../docs/404.html，讓 /slides/s/<簡報>?p=N 這類深層連結重新整理後也能開
// 用法：npm run build:pages
import { spawnSync } from 'node:child_process';
import { readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const BASE = '/MediaSystem-Python-Course/slides/';
const REPO_HOME = '/MediaSystem-Python-Course/';

const workspace = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const docs = path.resolve(workspace, '../docs');
const outDir = path.join(docs, 'slides');

// Vite 不會清空專案外的輸出資料夾，先刪掉，避免舊的 hash 檔案越積越多
rmSync(outDir, { recursive: true, force: true });

const cli = path.join(workspace, 'node_modules/@open-slide/core/bin.js');
const result = spawnSync(process.execPath, [cli, 'build', '--out-dir', outDir], {
  cwd: workspace,
  stdio: 'inherit',
  env: { ...process.env, OPEN_SLIDE_BASE: BASE },
});
if (result.status !== 0) process.exit(result.status ?? 1);

// ---- 404.html ----
// GitHub Pages 找不到檔案時會回傳根目錄的 404.html。
// 網址在 /slides/ 底下：載入簡報 app，交給它的路由處理。
// 其他網址：顯示一般的「找不到頁面」，不載入簡報（Cloudflare Pages 也會用到這個檔案）。
const index = readFileSync(path.join(outDir, 'index.html'), 'utf8');
const scriptTag = index.match(/<script type="module" crossorigin src="([^"]+)"><\/script>\s*/);
const cssTag = index.match(/<link rel="stylesheet" crossorigin href="([^"]+)">\s*/);
if (!scriptTag || !cssTag) {
  console.error('build-pages: 在 index.html 找不到 app 的 script 或 stylesheet，open-slide 的輸出格式可能改了');
  process.exit(1);
}

const loader = `<script>
      (function () {
        var base = ${JSON.stringify(BASE)};
        if (location.pathname.indexOf(base) !== 0) { window.__notFound = true; return; }
        var css = document.createElement('link');
        css.rel = 'stylesheet'; css.crossOrigin = ''; css.href = ${JSON.stringify(cssTag[1])};
        document.head.appendChild(css);
        var js = document.createElement('script');
        js.type = 'module'; js.crossOrigin = ''; js.src = ${JSON.stringify(scriptTag[1])};
        document.head.appendChild(js);
      })();
    </script>
  `;

const notFound = `<main id="not-found" hidden style="font:16px/1.7 system-ui,'Microsoft JhengHei',sans-serif;max-width:560px;margin:15vh auto;padding:0 20px">
      <h1 style="font-size:28px;margin:0 0 8px">找不到這個頁面</h1>
      <p style="margin:0 0 16px;opacity:.75">網址可能打錯了，或頁面已經移走。</p>
      <a id="home-link" href="./">回到互動教材首頁</a>
    </main>
    <script>
      if (window.__notFound) {
        document.getElementById('root').remove();
        document.getElementById('home-link').href =
          location.hostname.endsWith('github.io') ? ${JSON.stringify(REPO_HOME)} : '/';
        document.getElementById('not-found').hidden = false;
      }
    </script>
  `;

const page = index
  .replace(scriptTag[0], '')
  .replace(cssTag[0], '')
  .replace('<title>open-slide</title>', '<title>多媒體系統｜互動教材</title>')
  .replace('</head>', `  ${loader}</head>`)
  .replace('</body>', `  ${notFound}</body>`);

writeFileSync(path.join(docs, '404.html'), page);
console.log(`\nbuild-pages: 已輸出 ${path.relative(workspace, outDir)} 與 ../docs/404.html（base = ${BASE}）`);
