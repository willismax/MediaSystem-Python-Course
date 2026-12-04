import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import type { DesignSystem, Page, SlideMeta, SlideTransition } from '@open-slide/core';
import { Step, Steps, useIsActivePage, useSlidePageNumber } from '@open-slide/core';
import {
  init,
  effect,
  frame,
  frameLoop,
  surface,
  type Effect,
  type Frame,
  type Gpu,
  type ShaderSource,
  type Surface,
} from 'vgpu';
import { prepareShader } from '@vgpu/wgsl/prepare';
import swaggerDocs from './assets/swagger-docs.png';

export const design: DesignSystem = {
  palette: { bg: '#070b16', text: '#eef2ff', accent: '#2dd4bf' },
  fonts: {
    display: '"Noto Sans TC", "Microsoft JhengHei", system-ui, sans-serif',
    body: '"Noto Sans TC", "Microsoft JhengHei", system-ui, sans-serif',
  },
  typeScale: { hero: 140, body: 34 },
  radius: 16,
};

const MONO = '"Cascadia Code", "JetBrains Mono", Consolas, "Microsoft JhengHei", monospace';
const muted = '#9aa6c4';
const amber = '#f5b84b';
const red = '#f87171';
const green = '#4ade80';
const panel = '#0d1426';
const border = 'rgba(148, 163, 184, 0.2)';

// ---------------------------------------------------------------------------
// vgpu background: mode 0 = network over a grid floor, mode 1 = request lanes
// ---------------------------------------------------------------------------
const SHADER = /* wgsl */ `
struct Params { time: f32, mode: f32, res: vec2f }
@group(0) @binding(0) var<uniform> params: Params;

const TEAL = vec3f(0.08, 0.82, 0.72);
const AMBER = vec3f(0.98, 0.70, 0.28);
const BG = vec3f(0.027, 0.043, 0.086);

fn hash11(n: f32) -> f32 { return fract(sin(n * 127.1) * 43758.5453); }

fn segDist(p: vec2f, a: vec2f, b: vec2f) -> f32 {
  let pa = p - a;
  let ba = b - a;
  let h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
  return length(pa - ba * h);
}

fn nodePos(i: f32, t: f32) -> vec2f {
  return vec2f(
    0.15 + 1.5 * hash11(i + 1.0) + 0.05 * sin(t * 0.5 + i),
    0.08 + 0.8 * hash11(i + 7.3) + 0.04 * cos(t * 0.4 + i * 1.7)
  );
}

fn scene0(p: vec2f, t: f32) -> vec3f {
  var col = BG + vec3f(0.01, 0.03, 0.07) * (p.y + 1.0) * 0.5;
  let hz = -0.12;

  // perspective grid floor (derivatives taken in uniform control flow)
  let dy = max(hz - p.y, 0.002);
  let z = 0.35 / dy;
  let gx = p.x * z * 0.5;
  let gz = (z + t * 0.9) * 0.5;
  let wx = fwidth(gx);
  let wz = fwidth(gz);
  let lx = 1.0 - smoothstep(0.0, wx * 1.5, 0.5 - abs(fract(gx) - 0.5));
  let lz = 1.0 - smoothstep(0.0, wz * 1.5, 0.5 - abs(fract(gz) - 0.5));
  let fade = exp(-z * 0.06) * step(p.y, hz);
  col += TEAL * max(lx, lz) * fade * 0.5;
  let pulse = pow(fract(gz * 0.35 - t * 0.35 + hash11(floor(gx + 0.5))), 10.0);
  let lane = 1.0 - smoothstep(0.0, wx * 4.0, 0.5 - abs(fract(gx) - 0.5));
  col += AMBER * lane * pulse * fade * 1.4;
  col += TEAL * 0.3 * exp(-abs(p.y - hz) * 18.0);

  // network above the horizon
  let sky = smoothstep(hz, hz + 0.12, p.y);
  var net = vec3f(0.0);
  for (var i = 0; i < 9; i++) {
    let fi = f32(i);
    let a = nodePos(fi, t);
    let b = nodePos(f32((i + 1) % 9), t);
    let c = nodePos(f32((i + 4) % 9), t);
    net += TEAL * 0.5 * exp(-segDist(p, a, b) * 260.0);
    net += TEAL * 0.25 * exp(-segDist(p, a, c) * 320.0);
    net += vec3f(0.85, 0.98, 1.0) * exp(-length(p - a) * 70.0) * 0.9;
    let k = fract(t * 0.25 + hash11(fi + 3.1));
    net += AMBER * exp(-length(p - mix(a, b, k)) * 120.0) * 1.2;
  }
  col += net * sky;
  return col;
}

fn scene1(p: vec2f, t: f32) -> vec3f {
  var col = BG + vec3f(0.01, 0.02, 0.05) * (1.0 - abs(p.y));
  for (var i = 0; i < 7; i++) {
    let fi = f32(i);
    let base = -0.78 + fi * 0.26;
    let y = base + 0.08 * sin(p.x * 1.3 + t * 0.6 + fi * 1.9) + 0.04 * sin(p.x * 3.1 - t * 0.4 + fi);
    let d = abs(p.y - y);
    let even = (i % 2) == 0;
    let dir = select(-1.0, 1.0, even);
    let c = select(AMBER, TEAL, even);
    col += c * (0.16 * exp(-d * 90.0) + 0.05 * exp(-d * 12.0));
    let s = fract(dir * p.x * 0.35 - t * 0.16 + hash11(fi));
    col += c * pow(s, 14.0) * exp(-d * 55.0) * 1.6;
  }
  return col;
}

@fragment fn fs_main(@location(0) uv: vec2f) -> @location(0) vec4f {
  let aspect = params.res.x / params.res.y;
  let p = vec2f((uv.x * 2.0 - 1.0) * aspect, 1.0 - uv.y * 2.0);
  var col: vec3f;
  if (params.mode < 0.5) {
    col = scene0(p, params.time);
  } else {
    col = scene1(p, params.time);
  }
  let q = uv - vec2f(0.5);
  col *= 1.0 - 0.7 * dot(q, q);
  col = col / (1.0 + col * 0.6);
  return vec4f(col, 1.0);
}
`;

const RENDER_W = 960;
const RENDER_H = 540;
let gpuPromise: Promise<Gpu> | null = null;
let prepared: ShaderSource | null = null;
const getGpu = () => {
  if (!gpuPromise) {
    gpuPromise = init().then((gpu) => {
      gpu.onError((e) => console.error('[vgpu]', e));
      return gpu;
    });
  }
  return gpuPromise;
};
const now = () => performance.now() / 1000;

type SceneHandle = { gpu: Gpu; surf: Surface; fx: Effect };

// One surface + effect per mounted canvas. Only the active page animates;
// thumbnails and the outgoing page keep a single still frame.
const GpuBg = ({ mode }: { mode: number }) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const active = useIsActivePage();
  const [scene, setScene] = useState<SceneHandle | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let handle: SceneHandle | null = null;
    getGpu()
      .then((gpu) => {
        if (cancelled || !ref.current) return;
        if (!prepared) prepared = prepareShader(SHADER, 'fastapi-intro-bg.wgsl');
        const surf = surface(gpu, ref.current, { autoResize: false, size: [RENDER_W, RENDER_H] });
        const fx = effect(gpu, prepared, {
          set: { params: { time: now(), mode, res: [RENDER_W, RENDER_H] } },
        });
        handle = { gpu, surf, fx };
        setScene(handle);
      })
      .catch((e: unknown) => {
        console.warn('[vgpu] WebGPU unavailable, falling back to CSS background', e);
        setFailed(true);
      });
    return () => {
      cancelled = true;
      handle?.fx.dispose();
      handle?.surf.dispose();
    };
  }, [mode]);

  useEffect(() => {
    if (!scene) return;
    const { gpu, surf, fx } = scene;
    const render = (f: Frame) => {
      fx.set({ params: { time: now() } });
      f.pass(surf, fx);
    };
    if (!active) {
      frame(gpu, render);
      return;
    }
    const loop = frameLoop(gpu, render);
    return () => loop.stop();
  }, [scene, active]);

  return (
    <canvas
      ref={ref}
      width={RENDER_W}
      height={RENDER_H}
      style={{
        position: 'absolute',
        inset: 0,
        width: '100%',
        height: '100%',
        display: 'block',
        background: failed
          ? 'radial-gradient(ellipse at 70% 40%, #0f3b3a 0%, #070b16 60%)'
          : '#070b16',
      }}
    />
  );
};

// ---------------------------------------------------------------------------
// Tiny syntax highlighter (python / shell / json)
// ---------------------------------------------------------------------------
type Lang = 'py' | 'sh' | 'json';
type Tok = { t: string; c?: string };
const SYN = {
  kw: '#c792ea',
  str: '#a5e3a0',
  com: '#6b7a99',
  num: '#f7a26b',
  dec: '#2dd4bf',
  fn: '#82aaff',
  type: '#ffcb6b',
  key: '#82aaff',
};
const PY_KW = new Set([
  'from', 'import', 'def', 'return', 'class', 'if', 'is', 'not', 'in', 'for', 'raise',
  'async', 'await', 'with', 'as', 'and', 'or', 'else', 'elif', 'try', 'except', 'pass',
]);
const PY_TYPES = new Set(['int', 'str', 'dict', 'list', 'bool', 'float', 'None', 'True', 'False']);

const tokenizePy = (line: string): Tok[] => {
  const out: Tok[] = [];
  const re = /(#.*$)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|(@[\w.]+)|(\d+(?:\.\d+)?)|([A-Za-z_]\w*)|(\s+)|(.)/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(line))) {
    const s = m[0];
    if (m[1]) out.push({ t: s, c: SYN.com });
    else if (m[2]) out.push({ t: s, c: SYN.str });
    else if (m[3]) out.push({ t: s, c: SYN.dec });
    else if (m[4]) out.push({ t: s, c: SYN.num });
    else if (m[5]) {
      if (PY_KW.has(s)) out.push({ t: s, c: SYN.kw });
      else if (PY_TYPES.has(s) || /^[A-Z]/.test(s)) out.push({ t: s, c: SYN.type });
      else if (line[re.lastIndex] === '(') out.push({ t: s, c: SYN.fn });
      else out.push({ t: s });
    } else out.push({ t: s });
  }
  return out;
};

const tokenizeSh = (line: string): Tok[] => {
  if (/^\s*#/.test(line)) return [{ t: line, c: SYN.com }];
  const out: Tok[] = [];
  const re = /(\s+#.*$)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|(--?[A-Za-z][\w-]*)|(\s+)|([^\s"']+)|(.)/g;
  let first = true;
  let m: RegExpExecArray | null;
  while ((m = re.exec(line))) {
    const s = m[0];
    if (m[1]) out.push({ t: s, c: SYN.com });
    else if (m[2]) out.push({ t: s, c: SYN.str });
    else if (m[3]) out.push({ t: s, c: SYN.kw });
    else if (m[4]) out.push({ t: s });
    else {
      out.push({ t: s, c: first ? SYN.fn : undefined });
      first = false;
    }
  }
  return out;
};

const tokenizeJson = (line: string): Tok[] => {
  const out: Tok[] = [];
  const re = /("(?:[^"\\]|\\.)*")(\s*:)?|(-?\d+(?:\.\d+)?)|(true|false|null)|(\s+)|(.)/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(line))) {
    if (m[1]) {
      out.push({ t: m[1], c: m[2] ? SYN.key : SYN.str });
      if (m[2]) out.push({ t: m[2] });
    } else if (m[3]) out.push({ t: m[0], c: SYN.num });
    else if (m[4]) out.push({ t: m[0], c: SYN.kw });
    else out.push({ t: m[0] });
  }
  return out;
};

const highlight = (text: string, lang: Lang): ReactNode[] =>
  text.split('\n').flatMap((line, li) => {
    const toks = lang === 'py' ? tokenizePy(line) : lang === 'sh' ? tokenizeSh(line) : tokenizeJson(line);
    const spans = toks.map((tk, i) => (
      <span key={`${li}-${i}`} style={tk.c ? { color: tk.c } : undefined}>
        {tk.t}
      </span>
    ));
    return li === 0 ? spans : [<span key={`${li}-nl`}>{'\n'}</span>, ...spans];
  });

const lineH = (size: number) => Math.round(size * 1.55);
const TITLE_BAR = 48;
const CODE_PAD = 22;

const Code = ({
  code,
  lang = 'py',
  size = 26,
  title,
  style,
}: {
  code: string;
  lang?: Lang;
  size?: number;
  title?: string;
  style?: CSSProperties;
}) => {
  const lines = code.replace(/^\n/, '').replace(/\s+$/, '').split('\n');
  const lh = lineH(size);
  return (
    <div
      style={{
        background: panel,
        border: `1px solid ${border}`,
        borderRadius: 'var(--osd-radius)',
        overflow: 'hidden',
        boxShadow: '0 30px 80px rgba(0,0,0,0.35)',
        ...style,
      }}
    >
      <div
        style={{
          height: TITLE_BAR,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          padding: '0 20px',
          borderBottom: `1px solid ${border}`,
          background: 'rgba(255,255,255,0.03)',
        }}
      >
        <span style={{ width: 13, height: 13, borderRadius: 99, background: '#f87171' }} />
        <span style={{ width: 13, height: 13, borderRadius: 99, background: '#fbbf24' }} />
        <span style={{ width: 13, height: 13, borderRadius: 99, background: '#4ade80' }} />
        <span style={{ marginLeft: 14, fontFamily: MONO, fontSize: 20, color: muted }}>{title ?? ''}</span>
      </div>
      <pre
        style={{
          margin: 0,
          padding: `${CODE_PAD}px 32px`,
          fontFamily: MONO,
          fontSize: size,
          lineHeight: `${lh}px`,
          color: '#dbe4ff',
        }}
      >
        {lines.map((ln, i) => (
          <div key={i} style={{ whiteSpace: 'pre', minHeight: lh }}>
            {highlight(ln, lang)}
          </div>
        ))}
      </pre>
    </div>
  );
};

// Highlight bar over code lines + a numbered note in the right column.
// Lives inside one <Step> so the bar and its note appear together.
const CODE_X = 120;
const CODE_TOP = 260;
const NOTE_X = 1190;
const NOTE_W = 610;
const Mark = ({
  lines,
  size,
  n,
  y,
  codeWidth,
  color = 'var(--osd-accent)',
  children,
}: {
  lines: number[];
  size: number;
  n: number;
  y: number;
  codeWidth: number;
  color?: string;
  children: ReactNode;
}) => {
  const lh = lineH(size);
  return (
    <>
      {lines.map((ln) => (
        <div
          key={ln}
          style={{
            position: 'absolute',
            left: CODE_X + 1,
            width: codeWidth - 2,
            top: CODE_TOP + TITLE_BAR + CODE_PAD + (ln - 1) * lh,
            height: lh,
            background: 'rgba(45, 212, 191, 0.12)',
            borderLeft: `5px solid ${color}`,
            pointerEvents: 'none',
          }}
        />
      ))}
      <div
        style={{
          position: 'absolute',
          left: NOTE_X,
          top: y,
          width: NOTE_W,
          display: 'flex',
          gap: 20,
          alignItems: 'flex-start',
        }}
      >
        <NumBadge n={n} color={color} />
        <div style={{ fontSize: 30, lineHeight: 1.55, paddingTop: 2 }}>{children}</div>
      </div>
    </>
  );
};

const NumBadge = ({ n, color = 'var(--osd-accent)' }: { n: number; color?: string }) => (
  <div
    style={{
      flex: 'none',
      width: 46,
      height: 46,
      borderRadius: 99,
      border: `2px solid ${color}`,
      color,
      fontSize: 24,
      fontWeight: 800,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      fontFamily: MONO,
    }}
  >
    {n}
  </div>
);

const Mono = ({ children, color }: { children: ReactNode; color?: string }) => (
  <code style={{ fontFamily: MONO, fontSize: '0.88em', color: color ?? '#cfeeff' }}>{children}</code>
);

// ---------------------------------------------------------------------------
// Page chrome
// ---------------------------------------------------------------------------
const stage: CSSProperties = {
  position: 'relative',
  width: '100%',
  height: '100%',
  background: 'var(--osd-bg)',
  color: 'var(--osd-text)',
  fontFamily: 'var(--osd-font-body)',
  overflow: 'hidden',
};

const Footer = () => {
  const { current, total } = useSlidePageNumber();
  return (
    <div
      style={{
        position: 'absolute',
        left: 120,
        right: 120,
        bottom: 44,
        display: 'flex',
        justifyContent: 'space-between',
        fontSize: 22,
        color: 'rgba(154, 166, 196, 0.7)',
        fontFamily: MONO,
      }}
    >
      <span>多媒體系統 · 從網路服務到 FastAPI</span>
      <span>
        {String(current).padStart(2, '0')} / {String(total).padStart(2, '0')}
      </span>
    </div>
  );
};

const Frame = ({ eyebrow, title, children }: { eyebrow: string; title: ReactNode; children: ReactNode }) => (
  <div
    style={{
      ...stage,
      background:
        'radial-gradient(ellipse 80% 60% at 85% 0%, rgba(45,212,191,0.10) 0%, rgba(7,11,22,0) 60%), var(--osd-bg)',
    }}
  >
    <div style={{ position: 'absolute', left: 120, top: 88, right: 120 }}>
      <div style={{ fontSize: 24, letterSpacing: '0.2em', color: 'var(--osd-accent)', fontWeight: 700 }}>
        {eyebrow}
      </div>
      <h2
        style={{
          fontFamily: 'var(--osd-font-display)',
          fontSize: 60,
          fontWeight: 900,
          lineHeight: 1.2,
          margin: '14px 0 0',
        }}
      >
        {title}
      </h2>
    </div>
    {children}
    <Footer />
  </div>
);

const Method = ({ m }: { m: 'GET' | 'POST' | 'PUT' | 'DELETE' }) => {
  const c = { GET: '#60a5fa', POST: '#4ade80', PUT: '#fbbf24', DELETE: '#f87171' }[m];
  return (
    <span
      style={{
        display: 'inline-block',
        minWidth: 128,
        textAlign: 'center',
        padding: '6px 0',
        borderRadius: 10,
        background: `${c}22`,
        border: `1px solid ${c}88`,
        color: c,
        fontFamily: MONO,
        fontSize: 24,
        fontWeight: 700,
      }}
    >
      {m}
    </span>
  );
};

const Status = ({ code, label }: { code: number; label: string }) => {
  const c = code < 300 ? green : code === 422 ? amber : red;
  return (
    <span
      style={{
        display: 'inline-flex',
        gap: 12,
        alignItems: 'baseline',
        padding: '6px 16px',
        borderRadius: 10,
        background: `${c}1f`,
        border: `1px solid ${c}80`,
        color: c,
        fontFamily: MONO,
        fontSize: 26,
        fontWeight: 700,
      }}
    >
      {code}
      <span style={{ fontSize: 22, fontWeight: 500 }}>{label}</span>
    </span>
  );
};

const Card = ({ children, style }: { children: ReactNode; style?: CSSProperties }) => (
  <div
    style={{
      background: 'rgba(13, 20, 38, 0.85)',
      border: `1px solid ${border}`,
      borderRadius: 'var(--osd-radius)',
      padding: '32px 36px',
      ...style,
    }}
  >
    {children}
  </div>
);

// ---------------------------------------------------------------------------
// 01 Cover
// ---------------------------------------------------------------------------
const Cover: Page = () => (
  <div style={stage}>
    <GpuBg mode={0} />
    <div
      style={{
        position: 'absolute',
        inset: 0,
        background: 'linear-gradient(90deg, rgba(7,11,22,0.92) 0%, rgba(7,11,22,0.55) 45%, rgba(7,11,22,0) 70%)',
      }}
    />
    <div
      style={{
        position: 'absolute',
        left: 140,
        top: 0,
        bottom: 0,
        width: 1000,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
      }}
    >
      <div style={{ fontSize: 26, letterSpacing: '0.24em', color: 'var(--osd-accent)', fontWeight: 700 }}>
        多媒體系統 · 建立網路服務
      </div>
      <h1
        style={{
          fontFamily: 'var(--osd-font-display)',
          fontSize: 'var(--osd-size-hero)',
          fontWeight: 900,
          lineHeight: 1.1,
          margin: '32px 0 40px',
        }}
      >
        從網路服務
        <br />
        到 <span style={{ color: 'var(--osd-accent)' }}>FastAPI</span>
      </h1>
      <p style={{ fontSize: 36, lineHeight: 1.6, color: '#c8d1ea', margin: 0, maxWidth: 1000 }}>
        用 Python 型別，寫出會自己檢查資料、
        <br />
        自己產生文件的 API。
      </p>
    </div>
  </div>
);

// ---------------------------------------------------------------------------
// 02 Roadmap
// ---------------------------------------------------------------------------
const Stop = ({ n, title, sub, hot }: { n: string; title: string; sub: string; hot?: boolean }) => (
  <div style={{ width: 300, display: 'flex', flexDirection: 'column', alignItems: 'flex-start' }}>
    <div
      style={{
        width: 84,
        height: 84,
        borderRadius: 99,
        background: hot ? 'var(--osd-accent)' : '#101a33',
        border: `2px solid ${hot ? 'var(--osd-accent)' : 'rgba(45,212,191,0.6)'}`,
        color: hot ? '#04201d' : 'var(--osd-accent)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontSize: 34,
        fontWeight: 900,
        fontFamily: MONO,
        position: 'relative',
        zIndex: 1,
      }}
    >
      {n}
    </div>
    <div style={{ fontSize: 36, fontWeight: 800, marginTop: 36, lineHeight: 1.3 }}>{title}</div>
    <div style={{ fontSize: 26, color: muted, marginTop: 14, lineHeight: 1.5 }}>{sub}</div>
  </div>
);

const Roadmap: Page = () => (
  <Frame eyebrow="ROADMAP" title="今天的路線：從熟悉的走到新的">
    <div
      style={{
        position: 'absolute',
        left: 162,
        right: 300,
        top: 422,
        height: 4,
        background: 'linear-gradient(90deg, rgba(45,212,191,0.15), rgba(45,212,191,0.8))',
      }}
    />
    <div
      style={{
        position: 'absolute',
        left: 120,
        right: 120,
        top: 380,
        display: 'flex',
        justifyContent: 'space-between',
      }}
    >
      <Steps>
        <Step>
          <Stop n="1" title="回顧 HTTP" sub="請求、回應、網址怎麼拆" />
        </Step>
        <Step>
          <Stop n="2" title="用 Flask 寫 API" sub="RESTful 任務清單" />
        </Step>
        <Step>
          <Stop n="3" title="找出痛點" sub="驗證、文件、錯誤處理" />
        </Step>
        <Step>
          <Stop n="4" title="FastAPI 三步走" sub="Hello → 參數 → 模型" hot />
        </Step>
        <Step>
          <Stop n="5" title="測試與練習" sub="TestClient 與課堂作業" hot />
        </Step>
      </Steps>
    </div>
    <div style={{ position: 'absolute', left: 120, top: 820, fontSize: 30, color: muted }}>
      教材：HackMD〈建立網路服務〉＋ GitHub <Mono>MediaSystem-Python-Course/14.FastAPI</Mono>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// Section divider (vgpu)
// ---------------------------------------------------------------------------
const SectionLayout = ({ part, title, sub }: { part: string; title: string; sub: string }) => (
  <div style={stage}>
    <GpuBg mode={1} />
    <div
      style={{
        position: 'absolute',
        inset: 0,
        background: 'radial-gradient(ellipse 70% 80% at 20% 50%, rgba(7,11,22,0.88) 0%, rgba(7,11,22,0.35) 70%)',
      }}
    />
    <div
      style={{
        position: 'absolute',
        left: 160,
        top: 0,
        bottom: 0,
        right: 160,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
      }}
    >
      <div style={{ fontSize: 30, letterSpacing: '0.3em', color: 'var(--osd-accent)', fontWeight: 800, fontFamily: MONO }}>
        {part}
      </div>
      <h2
        style={{
          fontFamily: 'var(--osd-font-display)',
          fontSize: 120,
          fontWeight: 900,
          lineHeight: 1.15,
          margin: '28px 0 36px',
        }}
      >
        {title}
      </h2>
      <p style={{ fontSize: 38, color: '#c8d1ea', margin: 0 }}>{sub}</p>
    </div>
  </div>
);

const Part1: Page = () => <SectionLayout part="PART 01" title="網路服務怎麼運作" sub="HTTP 請求與回應、URL、最小的伺服器" />;
const Part2: Page = () => <SectionLayout part="PART 02" title="用 Flask 寫一個 API" sub="RESTful 的對照表與任務清單範例" />;
const Part3: Page = () => <SectionLayout part="PART 03" title="FastAPI 三步走" sub="第一支 API → 路徑與查詢參數 → 資料模型與驗證" />;
const Part4: Page = () => <SectionLayout part="PART 04" title="第 4 步：測試" sub="不用開伺服器，也能證明 API 是對的" />;

// ---------------------------------------------------------------------------
// 04 HTTP journey
// ---------------------------------------------------------------------------
const FLOW_CSS = `
@keyframes fa-go { 0% { left: 0; opacity: 0 } 12% { opacity: 1 } 88% { opacity: 1 } 100% { left: calc(100% - 22px); opacity: 0 } }
@keyframes fa-back { 0% { left: calc(100% - 22px); opacity: 0 } 12% { opacity: 1 } 88% { opacity: 1 } 100% { left: 0; opacity: 0 } }
.fa-dot-go { animation: fa-go 1.8s cubic-bezier(.45,0,.55,1) infinite; }
.fa-dot-back { animation: fa-back 1.8s cubic-bezier(.45,0,.55,1) infinite; animation-delay: .9s; }
`;

const Track = ({ dir, color }: { dir: 'go' | 'back'; color: string }) => (
  <div style={{ position: 'relative', height: 22, margin: '18px 0' }}>
    <div style={{ position: 'absolute', left: 0, right: 0, top: 10, height: 2, background: `${color}66` }} />
    <div
      className={dir === 'go' ? 'fa-dot-go' : 'fa-dot-back'}
      style={{
        position: 'absolute',
        top: 0,
        width: 22,
        height: 22,
        borderRadius: 99,
        background: color,
        boxShadow: `0 0 18px ${color}`,
      }}
    />
    <div
      style={{
        position: 'absolute',
        top: -6,
        [dir === 'go' ? 'right' : 'left']: -6,
        fontSize: 28,
        color,
        lineHeight: 1,
      }}
    >
      {dir === 'go' ? '▶' : '◀'}
    </div>
  </div>
);

const Endpoint = ({ icon, title, sub }: { icon: string; title: string; sub: string }) => (
  <Card style={{ width: 300, height: 400, display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center', textAlign: 'center' }}>
    <div style={{ fontSize: 72 }}>{icon}</div>
    <div style={{ fontSize: 40, fontWeight: 800, marginTop: 20 }}>{title}</div>
    <div style={{ fontSize: 26, color: muted, marginTop: 12, lineHeight: 1.5, whiteSpace: 'pre-line' }}>{sub}</div>
  </Card>
);

const HttpJourney: Page = () => (
  <Frame eyebrow="回顧 · HTTP" title="一次請求的旅程">
    <style>{FLOW_CSS}</style>
    <div style={{ position: 'absolute', left: 120, right: 120, top: 280, display: 'flex', alignItems: 'center', gap: 40 }}>
      <Endpoint icon="💻" title="用戶端" sub={'瀏覽器、curl、\nApp、LINE Bot'} />
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 30 }}>
        <Steps>
          <Step>
            <div>
              <div style={{ fontSize: 26, color: 'var(--osd-accent)', fontWeight: 700 }}>Request 請求</div>
              <Track dir="go" color="#2dd4bf" />
              <div style={{ fontFamily: MONO, fontSize: 28 }}>
                <span style={{ color: '#60a5fa', fontWeight: 700 }}>GET</span> /media/7?media_type=video
              </div>
              <div style={{ fontSize: 24, color: muted, marginTop: 6 }}>方法 ＋ 網址，必要時附上 Headers 與 Body</div>
            </div>
          </Step>
          <Step>
            <div>
              <div style={{ fontSize: 26, color: amber, fontWeight: 700 }}>Response 回應</div>
              <Track dir="back" color={amber} />
              <div style={{ fontFamily: MONO, fontSize: 28 }}>
                <span style={{ color: green, fontWeight: 700 }}>200 OK</span>{' '}
                {'{"media_id": 7, "media_type": "video"}'}
              </div>
              <div style={{ fontSize: 24, color: muted, marginTop: 6 }}>狀態碼 ＋ 內容（API 多半回 JSON）</div>
            </div>
          </Step>
        </Steps>
      </div>
      <Endpoint icon="🖥️" title="伺服器" sub={'Python 程式\n＋ Web 框架'} />
    </div>
    <div style={{ position: 'absolute', left: 120, right: 120, top: 760 }}>
      <Steps>
        <Step>
          <div style={{ fontSize: 32, lineHeight: 1.6 }}>
            HTTP 規定雙方怎麼「問」和「答」；<span style={{ color: 'var(--osd-accent)', fontWeight: 700 }}>寫 API，就是寫伺服器那一端怎麼回答。</span>
          </div>
        </Step>
      </Steps>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 05 URL anatomy
// ---------------------------------------------------------------------------
const UrlPart = ({ text, label, color }: { text: string; label: string; color: string }) => (
  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
    <div style={{ fontFamily: MONO, fontSize: 56, color, whiteSpace: 'pre', borderBottom: `4px solid ${color}`, paddingBottom: 10 }}>
      {text}
    </div>
    <Steps>
      <Step>
        <div style={{ marginTop: 24, fontSize: 30, color, fontWeight: 700 }}>{label}</div>
      </Step>
    </Steps>
  </div>
);

const UrlAnatomy: Page = () => (
  <Frame eyebrow="回顧 · URL" title="把網址拆開來看">
    <div style={{ position: 'absolute', left: 120, right: 120, top: 410, display: 'flex', justifyContent: 'center' }}>
      <UrlPart text="http://" label="協定" color="#94a3b8" />
      <UrlPart text="127.0.0.1" label="主機" color="#60a5fa" />
      <UrlPart text=":8000" label="埠號" color="#c792ea" />
      <UrlPart text="/media/7" label="路徑" color="#2dd4bf" />
      <UrlPart text="?media_type=video" label="查詢字串" color={amber} />
    </div>
    <div style={{ position: 'absolute', left: 120, right: 120, top: 740 }}>
      <Steps>
        <Step>
          <Card style={{ display: 'flex', alignItems: 'center', gap: 28, padding: '30px 40px' }}>
            <div style={{ fontSize: 48 }}>💡</div>
            <div style={{ fontSize: 32, lineHeight: 1.6 }}>
              先記住：等一下 FastAPI 會把<span style={{ color: '#2dd4bf', fontWeight: 700 }}>路徑裡的 7</span>和
              <span style={{ color: amber, fontWeight: 700 }}>查詢字串的 video</span>，直接變成函式參數。
            </div>
          </Card>
        </Step>
      </Steps>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 06 Three kinds of servers
// ---------------------------------------------------------------------------
const ServerCol = ({
  tag,
  name,
  cmd,
  body,
  color,
}: {
  tag: string;
  name: string;
  cmd: string;
  body: ReactNode;
  color: string;
}) => (
  <Card style={{ height: 440, display: 'flex', flexDirection: 'column', borderTop: `5px solid ${color}` }}>
    <div style={{ fontSize: 22, letterSpacing: '0.16em', color, fontWeight: 700 }}>{tag}</div>
    <div style={{ fontSize: 44, fontWeight: 900, margin: '14px 0 28px' }}>{name}</div>
    <div
      style={{
        fontFamily: MONO,
        fontSize: 24,
        background: '#060a14',
        border: `1px solid ${border}`,
        borderRadius: 10,
        padding: '16px 20px',
        color: '#dbe4ff',
      }}
    >
      <span style={{ color: muted }}>$ </span>
      {highlight(cmd, 'sh')}
    </div>
    <div style={{ fontSize: 28, lineHeight: 1.65, color: '#c8d1ea', marginTop: 28 }}>{body}</div>
  </Card>
);

const Servers: Page = () => (
  <Frame eyebrow="回顧 · 伺服器" title="三種「讓網址有回應」的方式">
    <div
      style={{
        position: 'absolute',
        left: 120,
        right: 120,
        top: 270,
        display: 'grid',
        gridTemplateColumns: 'repeat(3, 1fr)',
        gap: 40,
      }}
    >
      <Steps>
        <Step>
          <ServerCol
            tag="內建"
            name="http.server"
            cmd="python -m http.server"
            color="#94a3b8"
            body={<>只會把資料夾裡的檔案送出去，<br />不會「算」出新的回應。</>}
          />
        </Step>
        <Step>
          <ServerCol
            tag="WSGI 框架"
            name="Flask"
            cmd="flask --app hello run"
            color={amber}
            body={<>用函式決定每個網址的回應。<br />正式上線再搭 gunicorn／uWSGI。</>}
          />
        </Step>
        <Step>
          <ServerCol
            tag="ASGI 框架"
            name="FastAPI"
            cmd="fastapi dev hello.py"
            color="#2dd4bf"
            body={<>一樣用函式回應，由 Uvicorn 執行；<br />多了型別驗證與自動文件。</>}
          />
        </Step>
      </Steps>
    </div>
    <div style={{ position: 'absolute', left: 120, right: 120, top: 780, fontSize: 32, lineHeight: 1.6 }}>
      Flask 和 FastAPI 都是「用函式回應網址」；今天要看的是：<span style={{ color: 'var(--osd-accent)', fontWeight: 700 }}>多出來的那兩件事，省了我們多少工。</span>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 08 REST table
// ---------------------------------------------------------------------------
const RestRow = ({ m, path, action }: { m: 'GET' | 'POST' | 'PUT' | 'DELETE'; path: string; action: string }) => (
  <div style={{ display: 'flex', alignItems: 'center', gap: 32, height: 96, borderBottom: `1px solid ${border}` }}>
    <Method m={m} />
    <span style={{ fontFamily: MONO, fontSize: 30, width: 380 }}>{path}</span>
    <span style={{ fontSize: 30, color: '#c8d1ea' }}>{action}</span>
  </div>
);

const CodeRow = ({ code, label }: { code: number; label: string }) => (
  <div style={{ display: 'flex', alignItems: 'center', gap: 22, height: 78 }}>
    <Status code={code} label="" />
    <span style={{ fontSize: 28, color: '#c8d1ea' }}>{label}</span>
  </div>
);

const RestTable: Page = () => (
  <Frame eyebrow="FLASK · RESTFUL" title="一個資源，四種動作">
    <div style={{ position: 'absolute', left: 120, top: 280, width: 1000 }}>
      <div style={{ fontSize: 26, color: muted, marginBottom: 12 }}>
        資源：<Mono>/tasks</Mono>（待辦事項）
      </div>
      <RestRow m="GET" path="/tasks" action="取得全部" />
      <RestRow m="POST" path="/tasks" action="新增一筆" />
      <RestRow m="PUT" path="/tasks/<id>" action="更新第 id 筆" />
      <RestRow m="DELETE" path="/tasks/<id>" action="刪除第 id 筆" />
    </div>
    <Card style={{ position: 'absolute', left: 1220, top: 280, width: 580, padding: '28px 36px' }}>
      <div style={{ fontSize: 28, fontWeight: 800, marginBottom: 12 }}>常見狀態碼</div>
      <CodeRow code={200} label="成功" />
      <CodeRow code={201} label="新增成功" />
      <CodeRow code={404} label="找不到資源" />
      <CodeRow code={422} label="資料格式不對" />
    </Card>
    <div style={{ position: 'absolute', left: 120, top: 830, fontSize: 30, color: muted }}>
      網址代表「東西」，HTTP 方法代表「動作」——這就是 RESTful 的核心。
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 09 Flask code walk
// ---------------------------------------------------------------------------
const FLASK_TASKS = `
from flask import Flask, request
app = Flask(__name__)
tasks = []
# GET /tasks 與 DELETE 省略

@app.route('/tasks', methods=['POST'])
def add_task():
    task = request.json
    tasks.append(task)
    return '', 201

@app.route('/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    if task_id < 0 or task_id >= len(tasks):
        return '', 404
    tasks[task_id] = request.json
    return '', 200
`;
const FLASK_SIZE = 24;
const FLASK_W = 1000;

const FlaskWalk: Page = () => (
  <Frame eyebrow="FLASK · 任務清單 API" title="HackMD 範例：能動，但很多事要自己來">
    <Code code={FLASK_TASKS} size={FLASK_SIZE} title="app.py（節錄並精簡）" style={{ position: 'absolute', left: CODE_X, top: CODE_TOP, width: FLASK_W }} />
    <Steps>
      <Step>
        <Mark lines={[8, 16]} size={FLASK_SIZE} codeWidth={FLASK_W} n={1} y={290} color={amber}>
          <Mono>request.json</Mono> 收到什麼就存什麼，沒有任何格式檢查
        </Mark>
      </Step>
      <Step>
        <Mark lines={[14, 15]} size={FLASK_SIZE} codeWidth={FLASK_W} n={2} y={470} color={amber}>
          資料在不在？要自己寫 <Mono>if</Mono> 判斷，再手動回 404
        </Mark>
      </Step>
      <Step>
        <Mark lines={[10, 17]} size={FLASK_SIZE} codeWidth={FLASK_W} n={3} y={650} color={amber}>
          狀態碼和回應內容，全部靠自己 <Mono>return</Mono>
        </Mark>
      </Step>
    </Steps>
  </Frame>
);

// ---------------------------------------------------------------------------
// 10 Pain points
// ---------------------------------------------------------------------------
const Pain = ({ n, title, body, example }: { n: string; title: string; body: string; example: string }) => (
  <Card style={{ height: 420, display: 'flex', flexDirection: 'column' }}>
    <div style={{ fontFamily: MONO, fontSize: 64, fontWeight: 900, color: amber, lineHeight: 1 }}>{n}</div>
    <div style={{ fontSize: 40, fontWeight: 900, margin: '22px 0 16px' }}>{title}</div>
    <div style={{ fontSize: 28, lineHeight: 1.6, color: '#c8d1ea' }}>{body}</div>
    <div
      style={{
        marginTop: 'auto',
        fontFamily: MONO,
        fontSize: 22,
        color: amber,
        background: 'rgba(245,184,75,0.08)',
        border: '1px solid rgba(245,184,75,0.3)',
        borderRadius: 10,
        padding: '12px 16px',
      }}
    >
      {example}
    </div>
  </Card>
);

const PainPoints: Page = () => (
  <Frame eyebrow="為什麼要換？" title="Flask 版的三個痛點">
    <div
      style={{
        position: 'absolute',
        left: 120,
        right: 120,
        top: 270,
        display: 'grid',
        gridTemplateColumns: 'repeat(3, 1fr)',
        gap: 40,
      }}
    >
      <Steps>
        <Step>
          <Pain n="01" title="資料沒人檢查" body="空白標題、亂打的欄位，照樣被存進去。" example={'POST {"title": ""} → 201'} />
        </Step>
        <Step>
          <Pain n="02" title="文件要自己寫" body="別人要用你的 API，只能看程式或開 Postman 一支支試。" example="Postman 手動測試" />
        </Step>
        <Step>
          <Pain n="03" title="錯誤處理靠手寫" body="每個路由都要重複寫判斷與狀態碼。" example="if …: return '', 404" />
        </Step>
      </Steps>
    </div>
    <div style={{ position: 'absolute', left: 120, right: 120, top: 760 }}>
      <Steps>
        <Step>
          <div style={{ fontSize: 36, fontWeight: 800, lineHeight: 1.5 }}>
            FastAPI 的想法：把「資料長怎樣」寫成 <span style={{ color: 'var(--osd-accent)' }}>Python 型別</span>，剩下的交給框架。
          </div>
        </Step>
      </Steps>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 12 What FastAPI gives
// ---------------------------------------------------------------------------
const Gift = ({ icon, title, body }: { icon: string; title: string; body: ReactNode }) => (
  <Card style={{ height: 470, display: 'flex', flexDirection: 'column' }}>
    <div style={{ fontSize: 64 }}>{icon}</div>
    <div style={{ fontSize: 40, fontWeight: 900, margin: '24px 0 18px' }}>{title}</div>
    <div style={{ fontSize: 29, lineHeight: 1.65, color: '#c8d1ea' }}>{body}</div>
  </Card>
);

const WhyFastAPI: Page = () => (
  <Frame eyebrow="FASTAPI" title="FastAPI 幫你做的三件事">
    <div
      style={{
        position: 'absolute',
        left: 120,
        right: 120,
        top: 280,
        display: 'grid',
        gridTemplateColumns: 'repeat(3, 1fr)',
        gap: 40,
      }}
    >
      <Steps>
        <Step>
          <Gift icon="🛡️" title="型別 → 驗證" body={<>用型別註記描述輸入；格式錯誤時自動回 <Mono color={amber}>422</Mono>，並指出哪個欄位錯。</>} />
        </Step>
        <Step>
          <Gift icon="📖" title="自動產生文件" body={<>依 OpenAPI 標準產生 <Mono>/docs</Mono> 與 <Mono>/redoc</Mono>，打開就能測。</>} />
        </Step>
        <Step>
          <Gift icon="⚡" title="def 或 async def" body={<>先用一般函式寫；需要等待外部服務時，再改成 <Mono>async def</Mono>。</>} />
        </Step>
      </Steps>
    </div>
    <div style={{ position: 'absolute', left: 120, top: 820, fontSize: 28, color: muted }}>
      FastAPI 的資料驗證由 <Mono>Pydantic</Mono> 負責，伺服器由 <Mono>Uvicorn</Mono> 執行。
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 13 Setup
// ---------------------------------------------------------------------------
const SETUP_PIP = `
cd 14.FastAPI
python -m venv .venv
.venv\\Scripts\\activate
python -m pip install -r requirements.txt
`;
const SETUP_UV = `
cd 14.FastAPI
uv venv
uv pip install -r requirements.txt
`;
const REQS = `
fastapi[standard]==0.141.1
pytest==9.1.1
`;

const Setup: Page = () => (
  <Frame eyebrow="環境準備" title="Python 3.10 以上，裝好兩個套件">
    <Code code={SETUP_PIP} lang="sh" size={26} title="pip（Windows）" style={{ position: 'absolute', left: 120, top: 270, width: 940 }} />
    <div style={{ position: 'absolute', left: 120, top: 560, fontSize: 24, color: muted }}>
      macOS／Linux 啟用虛擬環境：<Mono>source .venv/bin/activate</Mono>
    </div>
    <Code code={SETUP_UV} lang="sh" size={26} title="或用 uv（推薦）" style={{ position: 'absolute', left: 1120, top: 270, width: 680 }} />
    <Code code={REQS} lang="sh" size={26} title="requirements.txt" style={{ position: 'absolute', left: 1120, top: 560, width: 680 }} />
    <div style={{ position: 'absolute', left: 120, top: 660, width: 940, fontSize: 30, lineHeight: 1.6 }}>
      <Mono>fastapi[standard]</Mono> 會一併裝好 Uvicorn 與 <Mono>fastapi</Mono> 指令；<Mono>pytest</Mono> 留到第 4 步測試用。
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 14 Step 1 — hello.py
// ---------------------------------------------------------------------------
const HELLO_PY = `
from fastapi import FastAPI

app = FastAPI(title="FastAPI 第一支 API")


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "Hello, FastAPI!"}
`;

const Terminal = ({ cmd }: { cmd: string }) => (
  <div
    style={{
      fontFamily: MONO,
      fontSize: 28,
      background: '#060a14',
      border: `1px solid ${border}`,
      borderRadius: 12,
      padding: '18px 24px',
    }}
  >
    <span style={{ color: muted }}>$ </span>
    {highlight(cmd, 'sh')}
  </div>
);

const BrowserBox = ({ url, json }: { url: string; json: string }) => (
  <div style={{ border: `1px solid ${border}`, borderRadius: 12, overflow: 'hidden', background: '#060a14' }}>
    <div style={{ padding: '12px 20px', background: 'rgba(255,255,255,0.05)', fontFamily: MONO, fontSize: 22, color: muted }}>
      🔒 {url}
    </div>
    <div style={{ padding: '18px 24px', fontFamily: MONO, fontSize: 26 }}>{highlight(json, 'json')}</div>
  </div>
);

const Hello: Page = () => (
  <Frame eyebrow="STEP 1 · 第一支 API" title="三行重點，就是一支 API">
    <Code code={HELLO_PY} size={28} title="hello.py" style={{ position: 'absolute', left: 120, top: 270, width: 860 }} />
    <div style={{ position: 'absolute', left: 1040, top: 270, width: 760, display: 'flex', flexDirection: 'column', gap: 32 }}>
      <Steps>
        <Step>
          <div>
            <div style={{ fontSize: 26, color: muted, marginBottom: 12 }}>① 啟動開發伺服器（存檔會自動重載）</div>
            <Terminal cmd="fastapi dev hello.py" />
          </div>
        </Step>
        <Step>
          <div>
            <div style={{ fontSize: 26, color: muted, marginBottom: 12 }}>② 打開網址，dict 自動變成 JSON</div>
            <BrowserBox url="127.0.0.1:8000/" json={'{"message": "Hello, FastAPI!"}'} />
          </div>
        </Step>
        <Step>
          <div style={{ fontSize: 30, lineHeight: 1.6 }}>
            ③ 再開 <Mono>127.0.0.1:8000/docs</Mono>：<span style={{ color: 'var(--osd-accent)', fontWeight: 700 }}>文件已經自動長出來了。</span>
          </div>
        </Step>
      </Steps>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 15 Flask vs FastAPI hello
// ---------------------------------------------------------------------------
const FLASK_HELLO = `
from flask import Flask

app = Flask(__name__)

@app.route("/")
def hello_world():
    return "<p>Hello, World!</p>"
`;
const FASTAPI_HELLO = `
from fastapi import FastAPI

app = FastAPI(title="FastAPI 第一支 API")

@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "Hello, FastAPI!"}
`;

const Diff = ({ n, children }: { n: number; children: ReactNode }) => (
  <div style={{ display: 'flex', gap: 18, alignItems: 'flex-start' }}>
    <NumBadge n={n} />
    <div style={{ fontSize: 28, lineHeight: 1.55, paddingTop: 4 }}>{children}</div>
  </div>
);

const FlaskVsFastAPI: Page = () => (
  <Frame eyebrow="對照" title="Flask 的 Hello，換成 FastAPI">
    <div style={{ position: 'absolute', left: 120, top: 270, width: 820 }}>
      <div style={{ fontSize: 26, fontWeight: 800, color: amber, marginBottom: 14 }}>Flask（HackMD 範例）</div>
      <Code code={FLASK_HELLO} size={26} title="hello.py" />
    </div>
    <div style={{ position: 'absolute', left: 980, top: 270, width: 820 }}>
      <div style={{ fontSize: 26, fontWeight: 800, color: 'var(--osd-accent)', marginBottom: 14 }}>FastAPI（14.FastAPI）</div>
      <Code code={FASTAPI_HELLO} size={26} title="hello.py" />
    </div>
    <div
      style={{
        position: 'absolute',
        left: 120,
        right: 120,
        top: 760,
        display: 'grid',
        gridTemplateColumns: 'repeat(3, 1fr)',
        gap: 40,
      }}
    >
      <Steps>
        <Step>
          <Diff n={1}>
            <Mono>@app.get</Mono>：HTTP 方法直接寫在裝飾器名稱上
          </Diff>
        </Step>
        <Step>
          <Diff n={2}>回傳 dict，FastAPI 自動轉成 JSON</Diff>
        </Step>
        <Step>
          <Diff n={3}>
            <Mono>-&gt; dict[str, str]</Mono> 描述輸出，也會寫進文件
          </Diff>
        </Step>
      </Steps>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 16 Step 2 — parameters
// ---------------------------------------------------------------------------
const PARAMS_PY = `
from fastapi import FastAPI, Query

app = FastAPI(title="FastAPI 參數範例")


@app.get("/media/{media_id}")
def read_media(
    media_id: int,
    media_type: str | None = Query(default=None, max_length=20),
) -> dict[str, int | str | None]:
    return {"media_id": media_id, "media_type": media_type}
`;

const ReqResult = ({ url, status, json }: { url: ReactNode; status: ReactNode; json: string }) => (
  <Card style={{ padding: '22px 28px' }}>
    <div style={{ fontFamily: MONO, fontSize: 25 }}>{url}</div>
    <div style={{ display: 'flex', gap: 18, alignItems: 'center', marginTop: 14 }}>
      {status}
      <div style={{ fontFamily: MONO, fontSize: 22, whiteSpace: 'pre' }}>{highlight(json, 'json')}</div>
    </div>
  </Card>
);

const Params: Page = () => (
  <Frame eyebrow="STEP 2 · 路徑與查詢參數" title="網址的每一段，都變成函式參數">
    <Code code={PARAMS_PY} size={24} title="parameters.py" style={{ position: 'absolute', left: 120, top: 270, width: 1000 }} />
    <div style={{ position: 'absolute', left: 120, top: 830, width: 1000, fontSize: 28, lineHeight: 1.6 }}>
      <span style={{ color: '#2dd4bf', fontWeight: 700 }}>{'{media_id}'}</span> 在路徑裡 → 路徑參數；
      <span style={{ color: amber, fontWeight: 700 }}> media_type</span> 不在路徑裡 → 查詢參數
    </div>
    <div style={{ position: 'absolute', left: 1160, top: 270, width: 640, display: 'flex', flexDirection: 'column', gap: 24 }}>
      <Steps>
        <Step>
          <ReqResult
            url={<>/media/<span style={{ color: '#2dd4bf' }}>7</span></>}
            status={<Status code={200} label="OK" />}
            json={'{"media_id": 7,\n "media_type": null}'}
          />
        </Step>
        <Step>
          <ReqResult
            url={<>/media/<span style={{ color: '#2dd4bf' }}>7</span>?media_type=<span style={{ color: amber }}>video</span></>}
            status={<Status code={200} label="OK" />}
            json={'{"media_id": 7,\n "media_type": "video"}'}
          />
        </Step>
        <Step>
          <ReqResult
            url={<>/media/<span style={{ color: red }}>abc</span></>}
            status={<Status code={422} label="" />}
            json={'"type": "int_parsing",\n"loc": ["path", "media_id"]'}
          />
        </Step>
      </Steps>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 17 Step 3 — Pydantic models
// ---------------------------------------------------------------------------
const MODELS_PY = `
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field


class MediaCreate(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    media_type: Literal["image", "audio", "video"]


class Media(MediaCreate):
    id: int
`;
const MODELS_SIZE = 26;
const MODELS_W = 1010;

const Models: Page = () => (
  <Frame eyebrow="STEP 3 · 資料模型" title="先用 Pydantic 定義「資料長怎樣」">
    <Code code={MODELS_PY} size={MODELS_SIZE} title="media_api.py（上半）" style={{ position: 'absolute', left: CODE_X, top: CODE_TOP, width: MODELS_W }} />
    <Steps>
      <Step>
        <Mark lines={[7]} size={MODELS_SIZE} codeWidth={MODELS_W} n={1} y={280}>
          繼承 <Mono>BaseModel</Mono>：這個類別就是請求資料的規格
        </Mark>
      </Step>
      <Step>
        <Mark lines={[8]} size={MODELS_SIZE} codeWidth={MODELS_W} n={2} y={440}>
          <Mono>title</Mono> 必須是字串，長度 1～100
        </Mark>
      </Step>
      <Step>
        <Mark lines={[9]} size={MODELS_SIZE} codeWidth={MODELS_W} n={3} y={580}>
          <Mono>media_type</Mono> 只接受 image、audio、video
        </Mark>
      </Step>
      <Step>
        <Mark lines={[12, 13]} size={MODELS_SIZE} codeWidth={MODELS_W} n={4} y={720}>
          <Mono>Media</Mono> 繼承 <Mono>MediaCreate</Mono>，多一個 <Mono>id</Mono>：回應用的格式
        </Mark>
      </Step>
    </Steps>
  </Frame>
);

// ---------------------------------------------------------------------------
// 18 Step 3 — POST endpoint
// ---------------------------------------------------------------------------
const CREATE_PY = `
@app.post(
    "/media",
    response_model=Media,
    status_code=status.HTTP_201_CREATED,
)
def create_media(media: MediaCreate) -> Media:
    media_id = max(media_items, default=0) + 1
    item = Media(id=media_id, **media.model_dump())
    media_items[media_id] = item
    return item
`;
const CREATE_SIZE = 26;
const CREATE_W = 1010;

const CreateEndpoint: Page = () => (
  <Frame eyebrow="STEP 3 · 新增資料" title="把模型放進參數，驗證就自動發生">
    <Code code={CREATE_PY} size={CREATE_SIZE} title="media_api.py · create_app() 內" style={{ position: 'absolute', left: CODE_X, top: CODE_TOP, width: CREATE_W }} />
    <div style={{ position: 'absolute', left: CODE_X, top: 790, width: CREATE_W, fontSize: 26, color: muted, lineHeight: 1.6 }}>
      範例把資料放在記憶體的 <Mono>media_items</Mono> dict，重啟伺服器就會重設。
    </div>
    <Steps>
      <Step>
        <Mark lines={[6]} size={CREATE_SIZE} codeWidth={CREATE_W} n={1} y={280}>
          參數型別是 <Mono>MediaCreate</Mono> → 從 body 讀 JSON 並驗證；不合格就回 422，函式不會執行
        </Mark>
      </Step>
      <Step>
        <Mark lines={[4]} size={CREATE_SIZE} codeWidth={CREATE_W} n={2} y={490}>
          成功時回 <Mono color={green}>201 Created</Mono>
        </Mark>
      </Step>
      <Step>
        <Mark lines={[3]} size={CREATE_SIZE} codeWidth={CREATE_W} n={3} y={610}>
          <Mono>response_model</Mono> 決定回應格式，也寫進 /docs
        </Mark>
      </Step>
      <Step>
        <Mark lines={[8]} size={CREATE_SIZE} codeWidth={CREATE_W} n={4} y={770}>
          <Mono>model_dump()</Mono> 轉成 dict，再補上 <Mono>id</Mono>
        </Mark>
      </Step>
    </Steps>
  </Frame>
);

// ---------------------------------------------------------------------------
// 19 Try it — 201 / 422 / 404
// ---------------------------------------------------------------------------
const Outcome = ({
  req,
  status,
  json,
  note,
}: {
  req: string;
  status: ReactNode;
  json: string;
  note: ReactNode;
}) => (
  <Card style={{ height: 560, display: 'flex', flexDirection: 'column', gap: 22, padding: '28px 30px' }}>
    <div style={{ fontFamily: MONO, fontSize: 22, whiteSpace: 'pre', color: '#dbe4ff', lineHeight: 1.55 }}>
      {highlight(req.split('\n')[0], 'sh')}
      {req.includes('\n') && <div>{highlight(req.split('\n').slice(1).join('\n'), 'json')}</div>}
    </div>
    <div>{status}</div>
    <div
      style={{
        fontFamily: MONO,
        fontSize: 21,
        whiteSpace: 'pre',
        lineHeight: 1.55,
        background: '#060a14',
        border: `1px solid ${border}`,
        borderRadius: 10,
        padding: '14px 18px',
      }}
    >
      {json.split('\n').map((ln, i) => (
        <div key={i}>{highlight(ln, 'json')}</div>
      ))}
    </div>
    <div style={{ marginTop: 'auto', fontSize: 25, lineHeight: 1.55, color: '#c8d1ea' }}>{note}</div>
  </Card>
);

const TryIt: Page = () => (
  <Frame eyebrow="STEP 3 · 實測" title="同一支 API，三種結果（實際執行輸出）">
    <div
      style={{
        position: 'absolute',
        left: 120,
        right: 120,
        top: 270,
        display: 'grid',
        gridTemplateColumns: 'repeat(3, 1fr)',
        gap: 36,
      }}
    >
      <Steps>
        <Step>
          <Outcome
            req={'POST /media\n{"title": "期末成果影片",\n "media_type": "video"}'}
            status={<Status code={201} label="Created" />}
            json={'{"title": "期末成果影片",\n "media_type": "video",\n "id": 3}'}
            note="自動配發 id，回應格式照 Media 模型。"
          />
        </Step>
        <Step>
          <Outcome
            req={'POST /media\n{"title": "",\n "media_type": "text"}'}
            status={<Status code={422} label="Unprocessable" />}
            json={'"type": "string_too_short",\n"loc": ["body", "title"]\n\n"type": "literal_error",\n"loc": ["body", "media_type"]'}
            note={<>兩個錯一次列出。<span style={{ color: amber }}>這段我們一行都沒寫。</span></>}
          />
        </Step>
        <Step>
          <Outcome
            req={'GET /media/99'}
            status={<Status code={404} label="Not Found" />}
            json={'{"detail": "找不到媒體項目"}'}
            note={<>404 仍由我們決定：在 <Mono>read_media</Mono> 裡 <Mono>raise HTTPException</Mono>。</>}
          />
        </Step>
      </Steps>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 20 /docs
// ---------------------------------------------------------------------------
const DocsPoint = ({ path, text }: { path: string; text: string }) => (
  <div>
    <div style={{ fontFamily: MONO, fontSize: 32, color: 'var(--osd-accent)', fontWeight: 700 }}>{path}</div>
    <div style={{ fontSize: 28, color: '#c8d1ea', marginTop: 8, lineHeight: 1.5 }}>{text}</div>
  </div>
);

const Docs: Page = () => (
  <Frame eyebrow="自動文件" title="不用手寫文件：打開 /docs 就能測">
    <div
      style={{
        position: 'absolute',
        left: 120,
        top: 270,
        width: 1120,
        height: 650,
        borderRadius: 'var(--osd-radius)',
        overflow: 'hidden',
        border: `1px solid ${border}`,
        boxShadow: '0 30px 80px rgba(0,0,0,0.45)',
        background: '#fff',
      }}
    >
      <img src={swaggerDocs} alt="多媒體目錄 API 的 Swagger UI" style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'top' }} />
    </div>
    <div style={{ position: 'absolute', left: 1300, top: 290, width: 500, display: 'flex', flexDirection: 'column', gap: 48 }}>
      <Steps>
        <Step>
          <DocsPoint path="/docs" text="Swagger UI：點 Try it out 直接送請求" />
        </Step>
        <Step>
          <DocsPoint path="/redoc" text="ReDoc：適合閱讀的版本" />
        </Step>
        <Step>
          <DocsPoint path="/openapi.json" text="機器讀的規格，其他工具也能用" />
        </Step>
      </Steps>
    </div>
    <div style={{ position: 'absolute', left: 1300, top: 860, width: 500, fontSize: 22, color: muted }}>
      截圖：實際執行 media_api.py 的 /docs
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 22 Step 4 — tests
// ---------------------------------------------------------------------------
const TEST_PY = `
from fastapi.testclient import TestClient
from media_api import create_app

client = TestClient(create_app())

def test_creates_media():
    response = client.post(
        "/media",
        json={"title": "期末成果影片", "media_type": "video"},
    )
    assert response.status_code == 201

def test_validates_media_input():
    response = client.post(
        "/media",
        json={"title": "", "media_type": "text"},
    )
    assert response.status_code == 422
`;
const TEST_SIZE = 22;
const TEST_W = 1010;

const Tests: Page = () => (
  <Frame eyebrow="STEP 4 · 測試" title="TestClient：不開伺服器也能送請求">
    <Code code={TEST_PY} size={TEST_SIZE} title="test_media_api.py（簡化）" style={{ position: 'absolute', left: CODE_X, top: CODE_TOP, width: TEST_W }} />
    <Steps>
      <Step>
        <Mark lines={[4]} size={TEST_SIZE} codeWidth={TEST_W} n={1} y={270}>
          直接包住 app，在 Python 裡送請求
        </Mark>
      </Step>
      <Step>
        <Mark lines={[11]} size={TEST_SIZE} codeWidth={TEST_W} n={2} y={400}>
          好資料：一定要回 201
        </Mark>
      </Step>
      <Step>
        <Mark lines={[18]} size={TEST_SIZE} codeWidth={TEST_W} n={3} y={530}>
          壞資料：一定要被 422 擋下
        </Mark>
      </Step>
      <Step>
        <div style={{ position: 'absolute', left: NOTE_X, top: 680, width: NOTE_W }}>
          <Terminal cmd="pytest -q" />
          <div style={{ fontFamily: MONO, fontSize: 26, color: green, marginTop: 14 }}>5 passed, 1 warning in 2.44s</div>
          <div style={{ fontSize: 24, color: muted, marginTop: 10, lineHeight: 1.5 }}>原檔 5 個測試：列表、篩選、新增、404、422</div>
        </div>
      </Step>
    </Steps>
  </Frame>
);

// ---------------------------------------------------------------------------
// 23 Recap table
// ---------------------------------------------------------------------------
const RecapRow = ({ label, flask, fast }: { label: string; flask: ReactNode; fast: ReactNode }) => (
  <div
    style={{
      display: 'grid',
      gridTemplateColumns: '240px 660px 1fr',
      alignItems: 'center',
      height: 100,
      borderBottom: `1px solid ${border}`,
      fontSize: 28,
    }}
  >
    <div style={{ fontWeight: 800 }}>{label}</div>
    <div style={{ color: '#e8d3a8' }}>{flask}</div>
    <div style={{ color: '#bff5ec' }}>{fast}</div>
  </div>
);

const Recap: Page = () => (
  <Frame eyebrow="整理" title="從 Flask 到 FastAPI，改變了什麼">
    <div style={{ position: 'absolute', left: 120, right: 120, top: 270 }}>
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '240px 660px 1fr',
          fontSize: 26,
          fontWeight: 800,
          height: 56,
          alignItems: 'center',
          borderBottom: `2px solid ${border}`,
        }}
      >
        <div />
        <div style={{ color: amber }}>Flask</div>
        <div style={{ color: 'var(--osd-accent)' }}>FastAPI</div>
      </div>
      <Steps>
        <Step>
          <RecapRow label="定義路由" flask={<Mono color="#e8d3a8">@app.route('/tasks', methods=['POST'])</Mono>} fast={<Mono color="#bff5ec">@app.post("/media")</Mono>} />
        </Step>
        <Step>
          <RecapRow label="讀取參數" flask={<><Mono color="#e8d3a8">{'<int:task_id>'}</Mono>、<Mono color="#e8d3a8">request.json</Mono></>} fast="函式參數 ＋ 型別註記" />
        </Step>
        <Step>
          <RecapRow label="資料驗證" flask="自己寫 if 判斷" fast="Pydantic 模型，自動回 422" />
        </Step>
        <Step>
          <RecapRow label="API 文件" flask="Postman 手動測" fast="/docs、/redoc 自動產生" />
        </Step>
        <Step>
          <RecapRow label="執行" flask="WSGI：gunicorn／uWSGI" fast="ASGI：Uvicorn（fastapi dev）" />
        </Step>
      </Steps>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 24 Exercise
// ---------------------------------------------------------------------------
const PUT_HINT = `
@app.put("/media/{media_id}", response_model=Media)
def update_media(media_id: int, media: MediaCreate) -> Media:
    if media_id not in media_items:
        raise HTTPException(status_code=404, detail="找不到媒體項目")
    ...
`;

const Task = ({ n, children }: { n: number; children: ReactNode }) => (
  <div style={{ display: 'flex', gap: 22, alignItems: 'flex-start' }}>
    <NumBadge n={n} />
    <div style={{ fontSize: 30, lineHeight: 1.55, paddingTop: 3 }}>{children}</div>
  </div>
);

const Exercise: Page = () => (
  <Frame eyebrow="課堂練習" title="把 Flask 版的 PUT / DELETE 補回來">
    <div style={{ position: 'absolute', left: 120, top: 280, width: 720, display: 'flex', flexDirection: 'column', gap: 40 }}>
      <Steps>
        <Step>
          <Task n={1}>
            加 <Mono>PUT /media/{'{media_id}'}</Mono>，更新標題或類型
          </Task>
        </Step>
        <Step>
          <Task n={2}>
            加 <Mono>DELETE /media/{'{media_id}'}</Mono>，找不到回 404
          </Task>
        </Step>
        <Step>
          <Task n={3}>替兩個新端點各寫一個 TestClient 測試</Task>
        </Step>
        <Step>
          <Task n={4}>進階：把 media_items 換成 SQLite</Task>
        </Step>
      </Steps>
    </div>
    <div style={{ position: 'absolute', left: 900, top: 280, width: 900 }}>
      <div style={{ fontSize: 26, color: muted, marginBottom: 14 }}>提示：參考 Flask 版的 update_task()</div>
      <Code code={PUT_HINT} size={21} title="media_api.py（練習）" />
      <div style={{ fontSize: 26, color: muted, marginTop: 28, lineHeight: 1.6 }}>
        完成後用 <Mono>/docs</Mono> 試一次，再跑 <Mono>pytest -q</Mono>。
      </div>
    </div>
  </Frame>
);

// ---------------------------------------------------------------------------
// 25 Closing
// ---------------------------------------------------------------------------
const Closing: Page = () => (
  <div style={stage}>
    <GpuBg mode={0} />
    <div
      style={{
        position: 'absolute',
        inset: 0,
        background: 'linear-gradient(90deg, rgba(7,11,22,0.92) 0%, rgba(7,11,22,0.6) 48%, rgba(7,11,22,0.05) 75%)',
      }}
    />
    <div
      style={{
        position: 'absolute',
        left: 140,
        top: 0,
        bottom: 0,
        width: 1100,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
      }}
    >
      <div style={{ fontSize: 26, letterSpacing: '0.24em', color: 'var(--osd-accent)', fontWeight: 700 }}>NEXT</div>
      <h2 style={{ fontFamily: 'var(--osd-font-display)', fontSize: 110, fontWeight: 900, lineHeight: 1.15, margin: '28px 0 40px' }}>
        API 是程式
        <br />
        對外開的門
      </h2>
      <p style={{ fontSize: 34, lineHeight: 1.7, color: '#c8d1ea', margin: 0 }}>
        今天：HTTP → Flask → FastAPI
        <br />
        下一步：PUT／DELETE → SQLite → 部署
      </p>
      <div style={{ fontFamily: MONO, fontSize: 24, color: muted, marginTop: 48, lineHeight: 1.7 }}>
        github.com/willismax/MediaSystem-Python-Course › 14.FastAPI
        <br />
        fastapi.tiangolo.com/tutorial
      </div>
    </div>
  </div>
);

// ---------------------------------------------------------------------------
// Transitions: quiet rise for content, settle for vgpu pages
// ---------------------------------------------------------------------------
const EASE_OUT = 'cubic-bezier(0, 0, 0.2, 1)';
const EASE_IN = 'cubic-bezier(0.4, 0, 1, 1)';
const HOLD: Keyframe[] = [{ opacity: 1 }, { opacity: 1 }];

export const transition: SlideTransition = {
  duration: 260,
  exit: { duration: 260, easing: EASE_IN, keyframes: HOLD },
  enter: {
    duration: 260,
    easing: EASE_OUT,
    keyframes: [
      { opacity: 0, transform: 'translateY(8px)' },
      { opacity: 1, transform: 'translateY(0)' },
    ],
  },
};

const settle: SlideTransition = {
  duration: 320,
  exit: { duration: 320, easing: EASE_IN, keyframes: HOLD },
  enter: {
    duration: 320,
    easing: EASE_OUT,
    keyframes: [
      { opacity: 0, transform: 'scale(1.02)', filter: 'blur(6px)' },
      { opacity: 1, transform: 'scale(1)', filter: 'blur(0)' },
    ],
  },
};
Cover.transition = settle;
Part1.transition = settle;
Part2.transition = settle;
Part3.transition = settle;
Part4.transition = settle;
Closing.transition = settle;

export const meta: SlideMeta = {
  title: '從網路服務到 FastAPI',
  createdAt: '2026-12-04T01:11:13.392Z',
};

export default [
  Cover,
  Roadmap,
  Part1,
  HttpJourney,
  UrlAnatomy,
  Servers,
  Part2,
  RestTable,
  FlaskWalk,
  PainPoints,
  Part3,
  WhyFastAPI,
  Setup,
  Hello,
  FlaskVsFastAPI,
  Params,
  Models,
  CreateEndpoint,
  TryIt,
  Docs,
  Part4,
  Tests,
  Recap,
  Exercise,
  Closing,
] satisfies Page[];

export const notes: (string | undefined)[] = [
  `開場：上一單元我們用 Flask 做了網路服務。今天換一個工具 FastAPI，但不是從零開始，而是從大家已經會的東西一路走過去。`,
  `路線圖：先花幾分鐘回顧 HTTP 和 URL，再看 Flask 版的任務清單 API，找出它的痛點，最後用 FastAPI 三步走解決，並用測試收尾。`,
  `第一部分：回顧。這段很快，重點是讓大家把「請求、回應、網址」三個詞重新叫回來。`,
  `一次請求：用戶端送方法加網址，伺服器回狀態碼加內容。問同學：瀏覽器打網址，用的是哪個方法？（GET）
寫 API 就是寫伺服器這一端的回答。`,
  `URL 拆解：沿用 HackMD 的拆法，但換成今天會用到的網址。逐段揭示。最後一步特別強調路徑的 7 和查詢字串的 video，等一下會回收。`,
  `三種伺服器：http.server 只會送檔案；Flask 是 WSGI 框架，正式環境搭 gunicorn 或 uWSGI（HackMD 有提）；FastAPI 是 ASGI 框架，由 Uvicorn 執行。不用深究 WSGI/ASGI，知道是兩種「伺服器和程式溝通的規格」即可。`,
  `第二部分：用 Flask 寫 API。這是 HackMD〈建立網路服務〉的範例。`,
  `RESTful：網址是名詞、方法是動詞。四個動作對應新增查詢修改刪除。右邊的狀態碼先看一眼，422 等一下 FastAPI 會大量出現。`,
  `Flask 程式逐步看：① request.json 不檢查格式，什麼都存；② 找不到要自己 if 判斷再回 404；③ 狀態碼全靠手動 return。程式能動，但每支 API 都要重複這些事。`,
  `三個痛點逐一揭示，最後一句是今天的核心觀念：把資料的樣子寫成型別，讓框架代勞。`,
  `第三部分：FastAPI 三步走，對應 GitHub 14.FastAPI 的 hello.py、parameters.py、media_api.py。`,
  `FastAPI 帶來三件事：驗證、文件、async。強調驗證靠 Pydantic、伺服器是 Uvicorn，名字先混個眼熟。`,
  `環境：需要 Python 3.10 以上。Windows 用 .venv\\Scripts\\activate，Mac/Linux 用 source。課程版本鎖在 fastapi[standard]==0.141.1、pytest==9.1.1。有 uv 的同學可以用 uv，速度快很多。`,
  `第一支 API：三行重點是 import、建立 app、用 @app.get 掛一個函式。fastapi dev 是開發模式，存檔自動重載。帶大家實際打開 /docs。`,
  `並排對照：左邊是 HackMD 的 Flask hello，右邊是 FastAPI。三個差異逐一揭示：方法寫在裝飾器名稱上、dict 自動轉 JSON、回傳型別會寫進文件。`,
  `參數：回收 URL 那頁。{media_id} 出現在路徑裡就是路徑參數，型別 int 會自動轉換；media_type 不在路徑裡，就是查詢參數，最長 20 字。
示範三個網址，第三個 /media/abc 得到 422，錯誤訊息指出 path 的 media_id 不是整數。（輸出為實際執行結果）`,
  `資料模型：MediaCreate 是「新增時要送的資料」，Media 是「回應的資料」，多了 id。Field 限制長度、Literal 限制選項。`,
  `新增端點：參數型別是 BaseModel 子類別時，FastAPI 會從 request body 讀 JSON。驗證失敗直接回 422，函式不會被呼叫。response_model 和 status_code 寫在裝飾器上。`,
  `實測三種結果，都是實際執行 media_api.py 的輸出。重點：422 的內容我們完全沒寫；404 則是我們在 read_media 裡主動 raise HTTPException。對照 Flask 痛點 1 和 3。`,
  `自動文件：這張是實際啟動 media_api.py 的 /docs 截圖。現場帶同學展開 POST /media，按 Try it out，故意送空白標題看 422。`,
  `第四部分：測試。`,
  `TestClient 直接包 app，不用開伺服器。投影片是簡化版，原檔用 pytest fixture 讓每個測試拿到全新的 app。
pytest -q 實際結果是 5 passed；那 1 個 warning 是 Starlette 對 httpx 的棄用提醒，不影響測試。`,
  `對照總表逐列揭示，請同學用自己的話說出每一列的差別。`,
  `課堂練習：先做 PUT 和 DELETE，對應 Flask 版的 update_task 和 delete_task。右邊只給簽名提示，內容讓同學自己完成。做完用 /docs 手動試，再用 pytest 自動驗證。`,
  `收尾：API 就是讓別的程式能跟你的程式說話。下一步是 PUT/DELETE、換成 SQLite，最後部署。`,
];
