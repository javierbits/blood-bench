// Blood vs Rust vs C — benchmark comparison video scene.
// Deterministic: window.drawFrame(t) renders the same frame for the same t.
const W = 1920, H = 1080;
const HORIZON = 772;

const C = {
  bg: '#05060c', panel: 'rgba(9,11,24,0.84)', panelLine: 'rgba(255,255,255,0.09)',
  text: '#f2f5ff', muted: '#8b93b0', faint: '#4a5270',
  cyan: '#05d9e8', magenta: '#ff2a6d', purple: '#a855f7', green: '#39ff88', amber: '#ffb020',
};

const LANG = {
  blood: { name: 'BLOOD', color: '#dc1f3a', light: '#ff5a72', dark: '#5c0c18', ver: '0.0.23', logo: 'assets/blood.svg', aspect: 340 / 480 },
  rust:  { name: 'RUST',  color: '#f74c00', light: '#ff8a3d', dark: '#5c1d00', ver: '1.99',   logo: 'assets/rust.svg', aspect: 1 },
  c:     { name: 'C',     color: '#659ad2', light: '#9cc8f0', dark: '#1d3a5c', ver: 'clang 18.1.3', logo: 'assets/c.svg', aspect: 1 },
  csharp:{ name: 'C#',    color: '#9b4fca', light: '#c9a0ee', dark: '#2e1440', ver: 'NativeAOT 10', logo: 'assets/csharp.svg', aspect: 1 },
  asm:   { name: 'ASM',   color: '#ffb020', light: '#ffd166', dark: '#5c3d00', ver: 'AArch64', logo: 'assets/asm.svg', aspect: 1 },
};
const ORDER = ['blood', 'rust', 'c', 'csharp', 'asm'];

const SANS = "Inter, system-ui, sans-serif";
const MONO = "'DejaVu Sans Mono', 'Noto Sans Mono', monospace";

const cv = document.getElementById('c');
const ctx = cv.getContext('2d');
let TL, LOGOS = {}, STARS = [], scanCv, vignetteCv, hatchCv;

// ---------------------------------------------------------------- helpers
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const seg = (t, a, b) => clamp((t - a) / (b - a));
const ease = x => { x = clamp(x); return 1 - Math.pow(1 - x, 3); };
const easeOutExpo = x => { x = clamp(x); return x >= 1 ? 1 : 1 - Math.pow(2, -10 * x); };
const easeOutBack = x => { x = clamp(x); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
const easeInOut = x => { x = clamp(x); return x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2; };
const fade = (t, at, dur = 0.4) => ease(seg(t, at, at + dur));
const beatPhase = t => {
  const b = TL.beat, o = TL.beatOffset || 0;
  let x = (t - o) % b;
  if (x < 0) x += b;
  return x;
};

function rgba(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}
function mixHex(h1, h2, k) {
  const a = parseInt(h1.slice(1), 16), b = parseInt(h2.slice(1), 16);
  const r = Math.round(((a >> 16) & 255) * (1 - k) + ((b >> 16) & 255) * k);
  const g = Math.round(((a >> 8) & 255) * (1 - k) + ((b >> 8) & 255) * k);
  const bl = Math.round((a & 255) * (1 - k) + (b & 255) * k);
  return `#${((1 << 24) | (r << 16) | (g << 8) | bl).toString(16).slice(1)}`;
}
function hash(n) {
  let x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}
function rr(x, y, w, h, r = 14) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
}

function txt(s, x, y, o = {}) {
  const { size = 28, weight = 600, color = C.text, align = 'left', mono = false,
          ls = 0, alpha = 1, base = 'alphabetic', glow = null, blur = 22 } = o;
  if (alpha <= 0.001) return 0;
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.font = `${weight} ${size}px ${mono ? MONO : SANS}`;
  ctx.fillStyle = color;
  ctx.textAlign = align;
  ctx.textBaseline = base;
  ctx.letterSpacing = ls + 'px';
  if (glow) { ctx.shadowColor = glow; ctx.shadowBlur = blur; }
  ctx.fillText(s, x, y);
  const w = ctx.measureText(s).width;
  ctx.restore();
  return w;
}

function measure(s, size, weight = 600, mono = false, ls = 0) {
  ctx.save();
  ctx.font = `${weight} ${size}px ${mono ? MONO : SANS}`;
  ctx.letterSpacing = ls + 'px';
  const w = ctx.measureText(s).width;
  ctx.restore();
  return w;
}

function chip(s, x, y, o = {}) {
  const { color = C.cyan, size = 18, alpha = 1, align = 'left', filled = false, mono = true, padX = 14, h = 36, weight = 700 } = o;
  if (alpha <= 0.001) return 0;
  const w = measure(s, size, weight, mono, 1) + padX * 2;
  const bx = align === 'right' ? x - w : align === 'center' ? x - w / 2 : x;
  ctx.save();
  ctx.globalAlpha *= alpha;
  rr(bx, y - h / 2, w, h, 8);
  if (filled) {
    ctx.fillStyle = color;
    ctx.shadowColor = color; ctx.shadowBlur = 18;
    ctx.fill();
  } else {
    ctx.fillStyle = rgba(color, 0.10);
    ctx.fill();
    ctx.strokeStyle = rgba(color, 0.7);
    ctx.lineWidth = 1.5;
    ctx.stroke();
  }
  ctx.restore();
  txt(s, bx + padX, y + size * 0.36, { size, weight, mono, color: filled ? '#05060c' : color, ls: 1, alpha });
  return w;
}

function panel(x, y, w, h, o = {}) {
  const { fill = C.panel, stroke = C.panelLine, r = 18, glow = null, glowBlur = 30 } = o;
  ctx.save();
  rr(x, y, w, h, r);
  if (glow) { ctx.shadowColor = glow; ctx.shadowBlur = glowBlur; }
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.restore();
  ctx.save();
  rr(x, y, w, h, r);
  ctx.strokeStyle = stroke; ctx.lineWidth = 1.5; ctx.stroke();
  ctx.restore();
}

function cornerBrackets(x, y, w, h, len = 22, color = C.cyan, alpha = 0.8) {
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.strokeStyle = color; ctx.lineWidth = 2.5; ctx.lineCap = 'square';
  const corners = [[x, y, 1, 1], [x + w, y, -1, 1], [x, y + h, 1, -1], [x + w, y + h, -1, -1]];
  for (const [cx, cy, sx, sy] of corners) {
    ctx.beginPath();
    ctx.moveTo(cx + sx * len, cy); ctx.lineTo(cx, cy); ctx.lineTo(cx, cy + sy * len);
    ctx.stroke();
  }
  ctx.restore();
}

function logo(lang, x, y, size, o = {}) {
  const { alpha = 1, glow = 0, rot = 0, scale = 1, blur = 26 } = o;
  if (alpha <= 0.001) return;
  const img = LOGOS[lang];
  if (!img) return;
  const L = LANG[lang];
  const s = size * scale;
  const w = L.aspect >= 1 ? s : s * L.aspect;
  const h = L.aspect >= 1 ? s / L.aspect : s;
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.translate(x, y);
  ctx.rotate(rot);
  if (glow > 0) { ctx.shadowColor = L.color; ctx.shadowBlur = glow; }
  ctx.drawImage(img, -w / 2, -h / 2, w, h);
  ctx.restore();
}

// ---------------------------------------------------------------- overlays
function initOverlays() {
  scanCv = document.createElement('canvas'); scanCv.width = W; scanCv.height = H;
  const s = scanCv.getContext('2d');
  s.fillStyle = 'rgba(0,0,0,0.10)';
  for (let y = 0; y < H; y += 4) s.fillRect(0, y, W, 1.6);

  vignetteCv = document.createElement('canvas'); vignetteCv.width = W; vignetteCv.height = H;
  const v = vignetteCv.getContext('2d');
  const g = v.createRadialGradient(W / 2, H * 0.46, H * 0.22, W / 2, H * 0.5, H * 0.98);
  g.addColorStop(0, 'rgba(0,0,0,0)');
  g.addColorStop(0.72, 'rgba(0,0,0,0.18)');
  g.addColorStop(1, 'rgba(0,0,0,0.74)');
  v.fillStyle = g; v.fillRect(0, 0, W, H);

  // diagonal hatch tile for "serialize" bars
  hatchCv = document.createElement('canvas'); hatchCv.width = 16; hatchCv.height = 16;
  const hc = hatchCv.getContext('2d');
  hc.strokeStyle = 'rgba(255,255,255,0.38)'; hc.lineWidth = 3;
  hc.beginPath(); hc.moveTo(-4, 20); hc.lineTo(20, -4); hc.stroke();
  hc.beginPath(); hc.moveTo(4, 20); hc.lineTo(20, 4); hc.stroke();
}

function initStars() {
  STARS = [];
  for (let i = 0; i < 140; i++) {
    STARS.push({
      x: hash(i * 3.1 + 1) * W,
      y: hash(i * 7.7 + 2) * HORIZON * 0.95,
      s: 1 + hash(i * 1.9 + 3) * 2.2,
      ph: hash(i * 5.3 + 4) * 6.28,
      sp: 0.6 + hash(i * 2.3 + 5) * 1.8,
      a: 0.25 + hash(i * 4.1 + 6) * 0.55,
    });
  }
}

// ---------------------------------------------------------------- background
function drawBackground(t, pulse) {
  // sky
  const sky = ctx.createLinearGradient(0, 0, 0, HORIZON);
  sky.addColorStop(0, '#05060c');
  sky.addColorStop(0.55, '#080814');
  sky.addColorStop(0.86, '#150a24');
  sky.addColorStop(1, '#220d2c');
  ctx.fillStyle = sky; ctx.fillRect(0, 0, W, HORIZON);

  // stars
  for (const st of STARS) {
    const a = st.a * (0.55 + 0.45 * Math.sin(t * st.sp + st.ph));
    if (a <= 0.02) continue;
    ctx.fillStyle = `rgba(200,220,255,${a})`;
    ctx.fillRect(st.x, st.y, st.s, st.s);
  }

  // faint rotating ring behind content
  ctx.save();
  ctx.translate(W / 2, 500);
  ctx.rotate(t * 0.12);
  ctx.strokeStyle = `rgba(168,85,247,${0.10 + 0.06 * pulse})`;
  ctx.lineWidth = 2;
  ctx.setLineDash([26, 18]);
  ctx.beginPath(); ctx.arc(0, 0, 470, 0, Math.PI * 2); ctx.stroke();
  ctx.setLineDash([]);
  ctx.strokeStyle = `rgba(5,217,232,${0.08 + 0.05 * pulse})`;
  ctx.beginPath(); ctx.arc(0, 0, 520, 0, Math.PI * 2); ctx.stroke();
  ctx.restore();

  // horizon glow
  const hg = ctx.createLinearGradient(0, HORIZON - 150, 0, HORIZON + 100);
  hg.addColorStop(0, 'rgba(255,42,109,0)');
  hg.addColorStop(0.58, `rgba(255,42,109,${0.14 + 0.09 * pulse})`);
  hg.addColorStop(0.76, `rgba(168,85,247,${0.26 + 0.13 * pulse})`);
  hg.addColorStop(0.9, `rgba(5,217,232,${0.30 + 0.16 * pulse})`);
  hg.addColorStop(1, 'rgba(5,217,232,0)');
  ctx.fillStyle = hg; ctx.fillRect(0, HORIZON - 150, W, 250);

  // floor
  ctx.fillStyle = '#06050e'; ctx.fillRect(0, HORIZON, W, H - HORIZON);

  // perspective grid
  ctx.save();
  ctx.beginPath(); ctx.rect(0, HORIZON, W, H - HORIZON); ctx.clip();
  const phase = (t * 0.33) % 1;
  const rows = 24;
  for (let k = 0; k < rows; k++) {
    const z = (k + phase) / rows;
    const y = HORIZON + (H - HORIZON) * Math.pow(z, 2.25);
    const a = (0.06 + 0.38 * z) * (0.75 + 0.35 * pulse);
    ctx.strokeStyle = `rgba(255,42,109,${a})`;
    ctx.lineWidth = 1.4 + 1.6 * z;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
  }
  for (let i = -13; i <= 13; i++) {
    const bx = W / 2 + i * 205;
    ctx.strokeStyle = `rgba(5,217,232,${0.09 + 0.12 * pulse})`;
    ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.moveTo(W / 2, HORIZON); ctx.lineTo(bx, H); ctx.stroke();
  }
  ctx.restore();

  // horizon line
  ctx.save();
  ctx.shadowColor = C.cyan; ctx.shadowBlur = 26;
  ctx.strokeStyle = `rgba(5,217,232,${0.55 + 0.30 * pulse})`;
  ctx.lineWidth = 2.5;
  ctx.beginPath(); ctx.moveTo(0, HORIZON); ctx.lineTo(W, HORIZON); ctx.stroke();
  ctx.restore();
}

function drawOverlays() {
  if (scanCv) ctx.drawImage(scanCv, 0, 0);
  if (vignetteCv) ctx.drawImage(vignetteCv, 0, 0);
}

// ---------------------------------------------------------------- chrome
function drawChrome(t, slideIdx, slide) {
  // top bar
  const tg = ctx.createLinearGradient(0, 0, 0, 70);
  tg.addColorStop(0, 'rgba(5,6,12,0.92)'); tg.addColorStop(1, 'rgba(5,6,12,0)');
  ctx.fillStyle = tg; ctx.fillRect(0, 0, W, 70);
  let x = 56;
  for (const l of ORDER) { logo(l, x + 13, 32, 26, { glow: 8, blur: 12 }); x += 38; }
  txt('BLOOD / RUST / C / C# / ASM', x + 16, 39, { size: 18, mono: true, color: C.muted, ls: 2, weight: 700 });
  txt('SYSTEM BENCHMARK // ARM64 // 2026', W / 2, 39, { size: 18, mono: true, color: C.faint, ls: 3, align: 'center', weight: 700 });
  txt(`${String(slideIdx + 1).padStart(2, '0')} / ${String(TL.slides.length).padStart(2, '0')}`, W - 56, 39, { size: 20, mono: true, color: C.cyan, ls: 2, align: 'right', weight: 700, glow: C.cyan, blur: 10 });
  // top divider
  const lg = ctx.createLinearGradient(0, 0, W, 0);
  lg.addColorStop(0, 'rgba(255,42,109,0)'); lg.addColorStop(0.2, 'rgba(255,42,109,0.55)');
  lg.addColorStop(0.5, 'rgba(5,217,232,0.65)'); lg.addColorStop(0.8, 'rgba(168,85,247,0.55)');
  lg.addColorStop(1, 'rgba(5,217,232,0)');
  ctx.fillStyle = lg; ctx.fillRect(0, 68, W, 1.5);

  // bottom bar
  const bg = ctx.createLinearGradient(0, H - 64, 0, H);
  bg.addColorStop(0, 'rgba(5,6,12,0)'); bg.addColorStop(1, 'rgba(5,6,12,0.94)');
  ctx.fillStyle = bg; ctx.fillRect(0, H - 64, W, 64);
  ctx.fillStyle = 'rgba(255,255,255,0.06)'; ctx.fillRect(0, H - 64, W, 1);
  txt('CHECKSUM VERIFIED · 5 INTERLEAVED RUNS · MEDIAN', 56, H - 26, { size: 16, mono: true, color: C.faint, ls: 2, weight: 700 });
  txt('BLOOD 0.0.23 · RUST 1.99 · CLANG 18.1.3 · C# AOT 10 · AARCH64 ASM · 20-CORE ARM64', W - 56, H - 26, { size: 16, mono: true, color: C.faint, ls: 2, align: 'right', weight: 700 });
}

// ---------------------------------------------------------------- transitions
function drawGlitch(tl, t) {
  if (tl >= 0.30) return;
  const k = 1 - tl / 0.30;
  // flash
  ctx.fillStyle = `rgba(210,240,255,${0.22 * k * k})`;
  ctx.fillRect(0, 0, W, H);
  // glitch bars
  const fr = Math.floor(t * 30);
  for (let i = 0; i < 14; i++) {
    const y = hash(fr * 13.7 + i * 5.1) * H;
    const h = 3 + hash(fr * 3.3 + i * 7.9) * 16;
    const dx = (hash(fr * 9.1 + i * 2.7) - 0.5) * 90 * k;
    ctx.fillStyle = i % 2 ? `rgba(5,217,232,${0.30 * k})` : `rgba(255,42,109,${0.30 * k})`;
    ctx.fillRect(dx, y, W, h);
  }
}

function glitchText(s, x, y, o, glitch) {
  if (glitch > 0.01) {
    txt(s, x - glitch * 2.2, y, { ...o, color: C.cyan, alpha: (o.alpha ?? 1) * 0.55 });
    txt(s, x + glitch * 2.2, y, { ...o, color: C.magenta, alpha: (o.alpha ?? 1) * 0.55 });
  }
  txt(s, x, y, o);
}

// ---------------------------------------------------------------- slides
function slideHeader(s, tl) {
  const a0 = fade(tl, 0.05, 0.4);
  txt(s.kicker, 120, 138, { size: 19, mono: true, color: C.cyan, ls: 4, alpha: a0 * 0.85, weight: 700 });
  glitchText(s.num, 120, 252, { size: 112, weight: 900, color: C.cyan, glow: C.cyan, blur: 28, alpha: a0 }, 0);
  txt(s.title, 318, 236, { size: 80, weight: 800, color: C.text, ls: -1, alpha: a0 });
  txt(s.sub, 320, 282, { size: 24, mono: true, color: C.muted, alpha: fade(tl, 0.18, 0.4) });
  // divider
  const dw = 1680 * ease(seg(tl, 0.15, 0.7));
  const dg = ctx.createLinearGradient(120, 0, 120 + dw, 0);
  dg.addColorStop(0, 'rgba(5,217,232,0.85)');
  dg.addColorStop(0.35, 'rgba(168,85,247,0.45)');
  dg.addColorStop(1, 'rgba(255,42,109,0)');
  ctx.fillStyle = dg; ctx.fillRect(120, 306, dw, 2);
  chip(s.hint || 'LOWER IS BETTER', 1800, 140, { color: C.magenta, align: 'right', size: 17, alpha: fade(tl, 0.25, 0.4) });
}

function drawWinnerBadge(lang, x, y, alpha, scale = 1) {
  if (alpha <= 0.001) return;
  const L = LANG[lang];
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  chip('FASTEST', 0, 0, { color: L.color, filled: true, size: 17, align: 'left', h: 34, padX: 12 });
  ctx.restore();
}

function countUp(value, label, p) {
  const dec = (label.split('.')[1] || '').length;
  return (value * p).toFixed(dec);
}

function drawBench(s, tl, t) {
  slideHeader(s, tl);
  const rows = s.rows;
  const max = Math.max(...rows.map(r => r.value));
  const trackX = 560, trackW = 970, barH = 48;
  const rowYs = [380, 472, 564, 656, 748];
  const winP = easeOutBack(seg(tl, 2.1, 2.5));
  const winA = seg(tl, 2.05, 2.3);

  rows.forEach((r, i) => {
    const L = LANG[r.lang];
    const cy = rowYs[i];
    const rowA = fade(tl, 0.22 + i * 0.10, 0.4);
    // logo + name + version
    const lgP = easeOutBack(seg(tl, 0.22 + i * 0.10, 0.62 + i * 0.10));
    logo(r.lang, 152, cy, 68, { alpha: seg(tl, 0.22 + i * 0.10, 0.42 + i * 0.10), scale: 0.7 + 0.3 * lgP, glow: 18 + 10 * Math.exp(-(beatPhase(t) / 0.12)) });
    txt(L.name, 252, cy + 4, { size: 31, weight: 800, color: L.light, ls: 1, alpha: rowA });
    txt(r.ver, 252, cy + 29, { size: 18, mono: true, color: C.muted, alpha: rowA });

    // track
    ctx.save();
    rr(trackX, cy - barH / 2, trackW, barH, 16);
    ctx.fillStyle = 'rgba(255,255,255,0.035)'; ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,0.08)'; ctx.lineWidth = 1.5; ctx.stroke();
    ctx.restore();

    // bar
    const p = easeOutCubicSafe(seg(tl, 0.35 + i * 0.13, 1.25 + i * 0.13));
    const w = Math.max(6, (r.value / max) * trackW * p);
    if (p > 0.001) {
      ctx.save();
      rr(trackX, cy - barH / 2, w, barH, 16);
      ctx.clip();
      const bg = ctx.createLinearGradient(trackX, 0, trackX + w, 0);
      bg.addColorStop(0, L.color);
      bg.addColorStop(1, mixHex(L.color, '#ffffff', 0.38));
      ctx.fillStyle = bg;
      ctx.shadowColor = L.color; ctx.shadowBlur = 26;
      ctx.fillRect(trackX, cy - barH / 2, w, barH);
      ctx.shadowBlur = 0;
      // moving sheen
      const sx = trackX + (((tl * 0.55 + i * 0.27) % 1.3) / 1.3) * (w + 160) - 80;
      const sg = ctx.createLinearGradient(sx - 60, 0, sx + 60, 0);
      sg.addColorStop(0, 'rgba(255,255,255,0)'); sg.addColorStop(0.5, 'rgba(255,255,255,0.28)'); sg.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = sg; ctx.fillRect(sx - 60, cy - barH / 2, 120, barH);
      ctx.restore();
    }

    // value
    const valA = seg(tl, 0.35 + i * 0.13, 0.60 + i * 0.13);
    const valStr = countUp(r.value, r.label, p);
    txt(valStr, 1720, cy + 6, { size: 52, weight: 800, color: C.text, align: 'right', alpha: valA });
    txt(s.unit, 1734, cy + 6, { size: 21, weight: 600, color: C.muted, align: 'left', alpha: valA });
    txt(r.extra, 1734, cy + 36, { size: 19, mono: true, color: L.light, align: 'left', alpha: valA * 0.95 });

    // winner treatment
    if (winA > 0 && !s.tie && r.lang === s.winner) {
      const pulseW = 0.5 + 0.5 * Math.sin(t * 9);
      ctx.save();
      rr(trackX - 4, cy - barH / 2 - 4, trackW + 8, barH + 8, 19);
      ctx.strokeStyle = rgba(L.light, 0.55 + 0.35 * pulseW);
      ctx.lineWidth = 2.5;
      ctx.shadowColor = L.color; ctx.shadowBlur = 20 + 14 * pulseW;
      ctx.stroke();
      ctx.restore();
      drawWinnerBadge(r.lang, 252 + measure(L.name, 32, 800, false, 1) + 16, cy - 8, seg(tl, 2.1, 2.3), winP);
    }
    if (winA > 0 && s.tie) {
      chip('TIE', 252 + measure(L.name, 32, 800, false, 1) + 16, cy - 8, { color: C.cyan, size: 15, align: 'left', h: 28, padX: 9, alpha: winA });
    }
  });

  // winner note
  if (winA > 0) {
    const L = LANG[s.winner];
    const note = s.tie ? 'TIE — ' + s.winnerNote : `WINNER: ${L.name} — ${s.winnerNote}`;
    txt(note, 1800, 868, { size: 24, mono: true, weight: 700, color: s.tie ? C.cyan : L.light, align: 'right', alpha: winA, ls: 1 });
  }
  // checksum + note
  txt('✓ CHECKSUM ' + s.checksum, 120, 944, { size: 21, mono: true, color: C.muted, alpha: fade(tl, 0.4, 0.4), weight: 600 });
  txt(s.note, 1800, 944, { size: 20, mono: true, color: C.faint, align: 'right', alpha: fade(tl, 0.5, 0.4) });
}

function easeOutCubicSafe(x) { x = clamp(x); return 1 - Math.pow(1 - x, 3); }

function drawJson(s, tl, t) {
  slideHeader(s, tl);
  const rows = s.rows;
  const max = Math.max(...rows.flatMap(r => [r.parse, r.write]));
  const trackX = 560, trackW = 960, barH = 40;
  const rowYs = [388, 496, 604, 712, 820];
  const winP = easeOutBack(seg(tl, 2.1, 2.5));
  const winA = seg(tl, 2.05, 2.3);

  // legend
  const legA = fade(tl, 0.3, 0.4);
  ctx.save(); ctx.globalAlpha *= legA;
  rr(1290, 129, 22, 22, 5); ctx.fillStyle = C.cyan; ctx.fill();
  txt('PARSE', 1322, 148, { size: 18, mono: true, color: C.muted, weight: 700, ls: 1 });
  rr(1420, 129, 22, 22, 5); ctx.fillStyle = 'rgba(5,217,232,0.25)'; ctx.fill();
  ctx.strokeStyle = 'rgba(5,217,232,0.7)'; ctx.lineWidth = 1.5; ctx.stroke();
  const hp = ctx.createPattern(hatchCv, 'repeat');
  ctx.fillStyle = hp; ctx.fillRect(1420, 129, 22, 22);
  txt('SERIALIZE', 1452, 148, { size: 18, mono: true, color: C.muted, weight: 700, ls: 1 });
  ctx.restore();

  rows.forEach((r, i) => {
    const L = LANG[r.lang];
    const cy = rowYs[i];
    const rowA = fade(tl, 0.22 + i * 0.10, 0.4);
    const lgP = easeOutBack(seg(tl, 0.22 + i * 0.10, 0.62 + i * 0.10));
    logo(r.lang, 152, cy, 64, { alpha: seg(tl, 0.22 + i * 0.10, 0.42 + i * 0.10), scale: 0.7 + 0.3 * lgP, glow: 18 + 10 * Math.exp(-(beatPhase(t) / 0.12)) });
    txt(L.name, 252, cy + 4, { size: 30, weight: 800, color: L.light, ls: 1, alpha: rowA });
    txt(r.ver, 252, cy + 28, { size: 17, mono: true, color: C.muted, alpha: rowA });

    // parse bar
    const p1 = easeOutCubicSafe(seg(tl, 0.35 + i * 0.13, 1.2 + i * 0.13));
    const w1 = Math.max(6, (r.parse / max) * trackW * p1);
    // write bar
    const p2 = easeOutCubicSafe(seg(tl, 0.49 + i * 0.13, 1.34 + i * 0.13));
    const w2 = Math.max(6, (r.write / max) * trackW * p2);

    const bars = [
      { y: cy - 44, w: w1, p: p1, value: r.parse, label: r.parseLabel, solid: true, delay: 0 },
      { y: cy + 6, w: w2, p: p2, value: r.write, label: r.writeLabel, solid: false, delay: 0.14 },
    ];
    for (const b of bars) {
      ctx.save();
      rr(trackX, b.y, trackW, barH, 12);
      ctx.fillStyle = 'rgba(255,255,255,0.035)'; ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.08)'; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.restore();
      if (b.p > 0.001) {
        ctx.save();
        rr(trackX, b.y, b.w, barH, 12);
        ctx.clip();
        const bg = ctx.createLinearGradient(trackX, 0, trackX + b.w, 0);
        bg.addColorStop(0, b.solid ? L.color : rgba(L.color, 0.5));
        bg.addColorStop(1, b.solid ? mixHex(L.color, '#ffffff', 0.38) : rgba(L.light, 0.55));
        ctx.fillStyle = bg;
        if (b.solid) { ctx.shadowColor = L.color; ctx.shadowBlur = 24; }
        ctx.fillRect(trackX, b.y, b.w, barH);
        ctx.shadowBlur = 0;
        if (!b.solid) {
          const pat = ctx.createPattern(hatchCv, 'repeat');
          ctx.fillStyle = pat; ctx.fillRect(trackX, b.y, b.w, barH);
        } else {
          const sx = trackX + (((tl * 0.55 + i * 0.27) % 1.3) / 1.3) * (b.w + 160) - 80;
          const sg = ctx.createLinearGradient(sx - 60, 0, sx + 60, 0);
          sg.addColorStop(0, 'rgba(255,255,255,0)'); sg.addColorStop(0.5, 'rgba(255,255,255,0.26)'); sg.addColorStop(1, 'rgba(255,255,255,0)');
          ctx.fillStyle = sg; ctx.fillRect(sx - 60, b.y, 120, barH);
        }
        ctx.restore();
      }
    }

    // values
    const v1A = seg(tl, 0.35 + i * 0.13, 0.6 + i * 0.13);
    const v2A = seg(tl, 0.49 + i * 0.13, 0.74 + i * 0.13);
    txt(countUp(r.parse, r.parseLabel, p1), 1720, cy - 14, { size: 34, weight: 800, color: C.text, align: 'right', alpha: v1A });
    txt(countUp(r.write, r.writeLabel, p2), 1720, cy + 34, { size: 28, weight: 700, color: C.muted, align: 'right', alpha: v2A });
    txt('ms', 1734, cy - 14, { size: 20, weight: 600, color: C.muted, alpha: v1A });
    txt('ms', 1734, cy + 34, { size: 18, weight: 600, color: C.faint, alpha: v2A });

    if (winA > 0 && r.lang === s.winner) {
      const pulseW = 0.5 + 0.5 * Math.sin(t * 9);
      ctx.save();
      rr(trackX - 4, cy - 48, trackW + 8, 98, 14);
      ctx.strokeStyle = rgba(L.light, 0.55 + 0.35 * pulseW);
      ctx.lineWidth = 2.5;
      ctx.shadowColor = L.color; ctx.shadowBlur = 20 + 14 * pulseW;
      ctx.stroke();
      ctx.restore();
      drawWinnerBadge(r.lang, 252 + measure(L.name, 30, 800, false, 1) + 14, cy - 10, seg(tl, 2.1, 2.3), winP);
    }
  });

  if (winA > 0) {
    const L = LANG[s.winner];
    txt(`WINNER: ${L.name} — ${s.winnerNote}`, 1800, 896, { size: 24, mono: true, weight: 700, color: L.light, align: 'right', alpha: winA, ls: 1 });
  }
  txt('✓ CHECKSUM ' + s.checksum, 120, 944, { size: 21, mono: true, color: C.muted, alpha: fade(tl, 0.4, 0.4), weight: 600 });
  txt(s.note, 1800, 944, { size: 20, mono: true, color: C.faint, align: 'right', alpha: fade(tl, 0.5, 0.4) });
}

function drawBuild(s, tl, t) {
  slideHeader(s, tl);
  const panels = [
    { x: 120, title: 'CLEAN BUILD TIME', sub: 'seconds · lower is better', rows: s.buildRows, winner: s.buildWinner, unit: 's', offset: 0 },
    { x: 990, title: 'BINARY SIZE', sub: 'KB · lower is better', rows: s.sizeRows, winner: s.sizeWinner, unit: 'KB', offset: 0.14 },
  ];
  const py = 340, pw = 810, ph = 560;
  const winP = easeOutBack(seg(tl, 2.15, 2.55));
  const winA = seg(tl, 2.1, 2.35);

  panels.forEach((pn, pi) => {
    const pa = fade(tl, 0.15 + pi * 0.08, 0.45);
    ctx.save();
    ctx.globalAlpha *= pa;
    panel(pn.x, py, pw, ph, { glow: winA > 0 ? rgba(LANG[pn.winner].color, 0.25) : null, glowBlur: 34 });
    cornerBrackets(pn.x + 10, py + 10, pw - 20, ph - 20, 20, pi === 0 ? C.cyan : C.magenta, 0.7);
    ctx.restore();

    txt(pn.title, pn.x + 34, py + 54, { size: 25, mono: true, weight: 700, color: pi === 0 ? C.cyan : C.magenta, ls: 3, alpha: pa });
    txt(pn.sub, pn.x + 34, py + 86, { size: 19, mono: true, color: C.muted, alpha: pa });
    if (winA > 0) {
      const L = LANG[pn.winner];
      drawWinnerBadge(pn.winner, pn.x + pw - 52, py + 50, winA, winP);
    }

    const max = Math.max(...pn.rows.map(r => r.value));
    const trackX = pn.x + 206, trackW = 420, barH = 32;
    const rowYs = [py + 146, py + 224, py + 302, py + 380, py + 458];
    pn.rows.forEach((r, i) => {
      const L = LANG[r.lang];
      const cy = rowYs[i];
      const ra = fade(tl, 0.3 + i * 0.1 + pn.offset, 0.4);
      logo(r.lang, pn.x + 56, cy, 44, { alpha: ra, glow: 12 });
      txt(L.name, pn.x + 92, cy + 7, { size: 22, weight: 800, color: L.light, alpha: ra });
      ctx.save();
      rr(trackX, cy - barH / 2, trackW, barH, 10);
      ctx.fillStyle = 'rgba(255,255,255,0.035)'; ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.08)'; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.restore();
      const p = easeOutCubicSafe(seg(tl, 0.4 + i * 0.12 + pn.offset, 1.2 + i * 0.12 + pn.offset));
      const w = Math.max(5, (r.value / max) * trackW * p);
      if (p > 0.001) {
        ctx.save();
        rr(trackX, cy - barH / 2, w, barH, 10);
        ctx.clip();
        const bg = ctx.createLinearGradient(trackX, 0, trackX + w, 0);
        bg.addColorStop(0, L.color); bg.addColorStop(1, mixHex(L.color, '#ffffff', 0.38));
        ctx.fillStyle = bg; ctx.shadowColor = L.color; ctx.shadowBlur = 20;
        ctx.fillRect(trackX, cy - barH / 2, w, barH);
        ctx.restore();
      }
      const vA = seg(tl, 0.4 + i * 0.12 + pn.offset, 0.65 + i * 0.12 + pn.offset);
      const valStr = r.label;
      // count up numeric part
      const num = parseFloat(valStr);
      const dec = (valStr.split('.')[1] || '').split(' ')[0].length;
      const shown = (num * p).toFixed(dec) + valStr.slice(valStr.indexOf(' '));
      txt(shown, pn.x + pw - 34, cy + 9, { size: 28, weight: 800, color: C.text, align: 'right', alpha: vA });
    });
  });

  txt('✓ ' + s.checksum, 120, 944, { size: 20, mono: true, color: C.muted, alpha: fade(tl, 0.4, 0.4), weight: 600 });
  txt(s.note, 1800, 978, { size: 18, mono: true, color: C.faint, align: 'right', alpha: fade(tl, 0.5, 0.4) });
}

function drawIntro(tl, t, pulse) {
  // top label
  const a0 = fade(tl, 0.15, 0.5);
  txt('SYSTEM BENCHMARK // 2026', W / 2, 164, { size: 24, mono: true, weight: 700, color: C.magenta, ls: 9, align: 'center', alpha: a0, glow: C.magenta, blur: 16 });

  // logos
  const lx = [600, 780, 960, 1140, 1320];
  ORDER.forEach((l, i) => {
    const t0 = 0.35 + i * 0.18;
    const p = easeOutBack(seg(tl, t0, t0 + 0.6));
    const a = seg(tl, t0, t0 + 0.22);
    if (a <= 0) return;
    // entry trail
    if (p < 1) {
      ctx.save();
      ctx.globalAlpha *= (1 - p) * 0.6;
      const L = LANG[l];
      const g = ctx.createLinearGradient(lx[i] - 160, 0, lx[i], 0);
      g.addColorStop(0, rgba(L.color, 0)); g.addColorStop(1, L.color);
      ctx.fillStyle = g; ctx.fillRect(lx[i] - 160, 352, 160, 8);
      ctx.restore();
    }
    logo(l, lx[i], 352, 150, { alpha: a, scale: 0.35 + 0.65 * p, rot: (1 - p) * 0.7 * (i - 2), glow: 30 + 26 * pulse, blur: 36 });
  });

  // title
  const parts = [
    ['BLOOD', LANG.blood.color], [' ', C.text], ['vs', '#ffffff'], [' ', C.text],
    ['RUST', LANG.rust.color], [' ', C.text], ['vs', '#ffffff'], [' ', C.text], ['C', LANG.c.color],
    [' ', C.text], ['vs', '#ffffff'], [' ', C.text], ['C#', LANG.csharp.color],
    [' ', C.text], ['vs', '#ffffff'], [' ', C.text], ['ASM', LANG.asm.color],
  ];
  const size = 84, weight = 900;
  let total = 0;
  for (const [s, ] of parts) total += measure(s, size, weight, false, -2);
  let cx = W / 2 - total / 2;
  const ta = seg(tl, 0.95, 1.35);
  const glitch = (1 - ease(seg(tl, 0.95, 1.5))) * 16;
  const ty = 640 + (1 - ease(seg(tl, 0.95, 1.45))) * 26;
  for (const [s, col] of parts) {
    const w = measure(s, size, weight, false, -2);
    if (s.trim()) {
      const isLang = col !== '#ffffff' && col !== C.text;
      glitchText(s, cx, ty, { size, weight, color: col, ls: -2, alpha: ta, glow: isLang ? col : null, blur: 30 }, glitch);
    }
    cx += w;
  }

  // subtitle
  txt('FIVE COMMON WORKLOADS · SAME INPUTS · ONE ARM64 MACHINE', W / 2, 728, { size: 27, mono: true, weight: 600, color: C.cyan, ls: 4, align: 'center', alpha: fade(tl, 1.35, 0.45) });

  // chips
  const chips = ['5 LANGUAGES', '5 INTERLEAVED RUNS', 'CHECKSUM-VERIFIED', 'MEDIAN OF 5', '20-CORE ARM64'];
  const cw = chips.map(s => measure(s, 17, 700, true, 1) + 28);
  const gap = 18;
  const totW = cw.reduce((a, b) => a + b, 0) + gap * (chips.length - 1);
  let cxp = W / 2 - totW / 2;
  chips.forEach((s, i) => {
    const a = fade(tl, 1.65 + i * 0.1, 0.35);
    chip(s, cxp, 812, { color: i % 2 ? C.cyan : C.magenta, size: 17, align: 'left', alpha: a, h: 38, padX: 14 });
    cxp += cw[i] + gap;
  });

  // ticker
  txt('PARSE_INT · JSON · SORT · CSV · HTTP · BUILD + SIZE', W / 2, 916, { size: 23, mono: true, weight: 600, color: C.muted, ls: 4, align: 'center', alpha: fade(tl, 1.95, 0.45) });
}

function drawVerdict(s, tl, t, pulse) {
  const v = s.verdict;
  const a0 = fade(tl, 0.08, 0.45);
  txt('VERDICT', W / 2, 142, { size: 30, mono: true, weight: 700, color: C.cyan, ls: 12, align: 'center', alpha: a0, glow: C.cyan, blur: 18 });
  const dw = 1200 * ease(seg(tl, 0.15, 0.7));
  const dg = ctx.createLinearGradient(W / 2 - dw / 2, 0, W / 2 + dw / 2, 0);
  dg.addColorStop(0, 'rgba(255,42,109,0)'); dg.addColorStop(0.5, 'rgba(5,217,232,0.8)'); dg.addColorStop(1, 'rgba(255,42,109,0)');
  ctx.fillStyle = dg; ctx.fillRect(W / 2 - dw / 2, 162, dw, 2);

  const bigP = easeOutBack(seg(tl, 0.3, 0.85));
  const bigA = seg(tl, 0.3, 0.6);
  {
    const wl = v.winner;
    const WL = LANG[wl];
    const lsz = 140, csz = 140, dsz = 76;
    const lw = lsz * WL.aspect;
    const nw = measure(WL.name, csz, 900, false, 0);
    const dw0 = measure(v.headline, dsz, 900, false, -1);
    const total = lw + 26 + nw + 20 + dw0;
    const sx = (W - total) / 2;
    logo(wl, sx + lw / 2, 262, lsz, { alpha: bigA, scale: 0.5 + 0.5 * bigP, glow: 34 + 22 * pulse, blur: 40 });
    glitchText(WL.name, sx + lw + 26, 308, { size: csz, weight: 900, color: WL.color, alpha: bigA, glow: WL.color, blur: 36 }, (1 - ease(seg(tl, 0.3, 0.8))) * 14);
    txt(v.headline, sx + lw + 26 + nw + 20, 296, { size: dsz, weight: 900, color: C.text, ls: -1, alpha: bigA });
  }
  txt(v.sub, W / 2, 386, { size: 26, mono: true, weight: 600, color: C.cyan, align: 'center', alpha: fade(tl, 0.75, 0.45), ls: 1 });

  const cards = v.cards;
  const gap = 15, cw = 316, ch = 336, cy = 438;
  cards.forEach((cd, i) => {
    const L = LANG[cd.lang];
    const x = 120 + i * (cw + gap);
    const p = ease(seg(tl, 0.85 + i * 0.12, 1.3 + i * 0.12));
    const a = seg(tl, 0.85 + i * 0.12, 1.08 + i * 0.12);
    const y = cy + (1 - p) * 30;
    const isWinner = cd.lang === v.winner;
    ctx.save();
    ctx.globalAlpha *= a;
    panel(x, y, cw, ch, { fill: isWinner ? 'rgba(18,30,52,0.90)' : 'rgba(9,11,24,0.84)', stroke: isWinner ? rgba(L.color, 0.85) : C.panelLine, glow: isWinner ? rgba(L.color, 0.35) : null, glowBlur: 34 });
    if (isWinner) cornerBrackets(x + 10, y + 10, cw - 20, ch - 20, 18, L.light, 0.9);
    logo(cd.lang, x + 46, y + 58, 56, { glow: 14 + 8 * pulse });
    txt(L.name, x + 86, y + 58, { size: 30, weight: 800, color: L.light, ls: 1 });
    txt(L.ver, x + 86, y + 84, { size: 16, mono: true, color: C.muted });
    if (isWinner) {
      const wp = easeOutBack(seg(tl, 1.4, 1.75));
      ctx.save(); ctx.translate(x + cw - 28, y + 42); ctx.scale(wp, wp);
      chip('FASTEST', 0, 0, { color: L.color, filled: true, size: 13, align: 'right', h: 26, padX: 9 });
      ctx.restore();
    }
    ctx.fillStyle = 'rgba(255,255,255,0.08)'; ctx.fillRect(x + 26, y + 118, cw - 52, 1.5);
    cd.bullets.forEach((b, bi) => {
      const ba = fade(tl, 1.1 + i * 0.12 + bi * 0.09, 0.35);
      txt('▸', x + 28, y + 166 + bi * 56, { size: 18, color: L.color, alpha: ba, weight: 800 });
      txt(b, x + 52, y + 166 + bi * 56, { size: 18, weight: 600, color: C.text, alpha: ba });
    });
    ctx.restore();
  });

  const bp = easeOutBack(seg(tl, 2.0, 2.45));
  const ba = seg(tl, 2.0, 2.25);
  if (ba > 0) {
    ctx.save();
    ctx.globalAlpha *= ba;
    const by = 852;
    const bg = ctx.createLinearGradient(120, 0, 1800, 0);
    bg.addColorStop(0, 'rgba(255,42,109,0)'); bg.addColorStop(0.15, 'rgba(255,42,109,0.55)');
    bg.addColorStop(0.5, 'rgba(5,217,232,0.8)'); bg.addColorStop(0.85, 'rgba(255,42,109,0.55)');
    bg.addColorStop(1, 'rgba(255,42,109,0)');
    ctx.fillStyle = bg; ctx.fillRect(120, by - 44, 1680, 2);
    ctx.translate(W / 2, by);
    ctx.scale(0.85 + 0.15 * bp, 0.85 + 0.15 * bp);
    txt(v.banner, 0, 0, { size: 42, weight: 900, color: C.text, align: 'center', ls: 2, glow: C.cyan, blur: 26 });
    ctx.restore();
    txt(v.footer, W / 2, 922, { size: 21, mono: true, weight: 600, color: C.muted, align: 'center', ls: 2, alpha: fade(tl, 2.3, 0.4) });
  }
}

// ---------------------------------------------------------------- frame
const SLIDE_FN = {
  intro: (s, tl, t, p) => drawIntro(tl, t, p),
  parse_int: (s, tl, t, p) => drawBench(s, tl, t),
  json: (s, tl, t, p) => drawJson(s, tl, t),
  sort: (s, tl, t, p) => drawBench(s, tl, t),
  csv: (s, tl, t, p) => drawBench(s, tl, t),
  http: (s, tl, t, p) => drawBench(s, tl, t),
  build: (s, tl, t, p) => drawBuild(s, tl, t),
  verdict: (s, tl, t, p) => drawVerdict(s, tl, t, p),
};

window.drawFrame = (t) => {
  const pulse = Math.exp(-(beatPhase(t) / 0.12));
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.clearRect(0, 0, W, H);
  drawBackground(t, pulse);

  let idx = TL.slides.length - 1;
  for (let i = 0; i < TL.slides.length; i++) {
    if (t >= TL.slides[i].start && t < TL.slides[i].start + TL.slides[i].dur) { idx = i; break; }
  }
  const s = TL.slides[idx];
  const tl = t - s.start;

  ctx.save();
  const enter = ease(seg(tl, 0, 0.35));
  ctx.globalAlpha = 0.25 + 0.75 * enter;
  ctx.translate(0, (1 - enter) * 30);
  SLIDE_FN[s.id](s, tl, t, pulse);
  ctx.restore();

  drawGlitch(tl, t);
  drawOverlays();
  drawChrome(t, idx, s);
};

async function init() {
  TL = await (await fetch('./timeline.json')).json();
  initOverlays();
  initStars();
  for (const l of ORDER) {
    const img = new Image();
    img.src = LANG[l].logo;
    await new Promise(res => { img.onload = res; img.onerror = () => { console.error('logo failed', LANG[l].logo); res(); }; });
    LOGOS[l] = img;
  }
  window.drawFrame(0);
  window.assetsReady = true;
}
init();
