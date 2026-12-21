import React, {useLayoutEffect, useRef} from 'react';
import {AbsoluteFill, Img, staticFile, useCurrentFrame} from 'remotion';

// Fond « ville de nuit » en pixel art + mascotte animée par sprites, calés sur la musique.
// Logique en unités de 4 px : Short = canvas 270×480 (→ 1080×1920), Long = 480×270 (→ 1920×1080), choisi par les props w/h. Tout vient des props (pipeline/retro.py) : rien de statique.
type C = number[];
type Feat = {frames: number; framesPerBeat: number; bands: number[][]; bass: number[]; mid: number[]; high: number[]; beatAge: number[]; barAge: number[]; barIdx: number[]};
export type RetroProps = {features: Feat; states: {f0: number; name: string}[]; sizes: Record<string, number[]>; spriteDir: string; ground: number; mascotH: number; glyphMinY: number; w?: number; h?: number; mx?: number; theme?: string; season?: string; react?: number; bgOnly?: boolean; accent?: number[]};

let FT: Feat = null as unknown as Feat;
export let W = 270, H = 480, MX = 135;   // taille du canvas logique et x de la mascotte (props)
let GROUND = 395, FPB = 19.5, STATE_LEN = 156, GLYPH_MIN_Y = 290;
let DAY = false, FETES = false, VAL = false, PAQ = false, MUS = false, NAT = false, HAL = false, REACT = 0.6, ACC_OVERRIDE: C | null = null;   // thème jour · réactivité du FOND à la musique (calmée pour la lecture) · accent imposé
const STATES = [
  {name: 'neutre', poses: [1, 2], accent: [139, 124, 246]},
  {name: 'perplexe', poses: [1, 4], accent: [122, 140, 200]},
  {name: 'reflechit', poses: [1, 3], accent: [111, 179, 192]},
  {name: 'victorieux', poses: [3, 5], accent: [242, 184, 75]},
];
const hash = (n: number) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16);
const bayer = (x: number, y: number) => BAYER[(y & 3) * 4 + (x & 3)];
const mix = (a: C, b: C, t: number): C => a.map((v, i) => v + (b[i] - v) * t);
const q = (v: number, n = 4) => Math.round(v * n) / n; // paliers : mouvements "rétro", jamais en fondu

// signaux musicaux de l'image f
const sig = (f: number, k = 1) => {
  const i = Math.min(f, FT.frames - 1);
  return {bands: k === 1 ? FT.bands[i] : FT.bands[i].map((v: number) => v * k), bass: FT.bass[i] * k, mid: FT.mid[i] * k, high: FT.high[i] * k, bAge: FT.beatAge[i], dAge: FT.barAge[i], bar: FT.barIdx[i],
    beat: Math.exp(-FT.beatAge[i] / 5) * k, down: Math.exp(-FT.barAge[i] / 16) * k};
};

// ---------- VILLE (identique à la v2, sans monument) ----------
type Bld = {x: number; w: number; h: number; ant?: boolean; id: number};
const makeCity = (seed: number, tile: number, minH: number, maxH: number): Bld[] => {
  const out: Bld[] = []; let x = 0, i = 0;
  while (x < tile) {
    const w = 14 + Math.floor(hash(seed + i) * 18);
    out.push({x, w, h: minH + Math.floor(hash(seed + i * 3.1) * (maxH - minH)), ant: hash(seed + i * 7.7) > 0.7, id: i + seed * 100});
    x += w + Math.floor(hash(seed + i * 5.3) * 3); i++;
  }
  return out;
};
const FAR = makeCity(1, 540, 40, 90), NEAR = makeCity(7, 540, 24, 64);

const drawBg = (ctx: CanvasRenderingContext2D, f: number, si: number, lf: number) => {
  const S = sig(f, REACT), acc: C = ACC_OVERRIDE ?? STATES[si].accent, buf = new Uint8ClampedArray(W * H * 4);
  const set = (x: number, y: number, c: C) => { if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] = c[0]; buf[o + 1] = c[1]; buf[o + 2] = c[2]; buf[o + 3] = 255; };
  const bl = (x: number, y: number, c: C, a: number) => { if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] += (c[0] - buf[o]) * a; buf[o + 1] += (c[1] - buf[o + 1]) * a; buf[o + 2] += (c[2] - buf[o + 2]) * a; };
  const rect = (x: number, y: number, w: number, h: number, c: C) => { x = Math.round(x); y = Math.round(y); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) set(x + i, y + j, c); };
  const pq = q(S.beat * 0.6 + S.bass * 0.4), dq = q(S.down), nm = STATES[si].name, wc: C = DAY ? [255, 236, 190] : nm === 'neutre' ? mix(acc, [255, 205, 130], 0.5) : acc, WOFF: C = DAY ? [150, 128, 170] : [40, 36, 70];
  // 1. ciel dithéré, légèrement "soulevé" par les basses
  const sky: C[] = DAY ? [[176, 160, 214], [206, 190, 230], [232, 212, 230], mix([250, 226, 214], [250, 190, 170], 0.25 + 0.1 * pq)] : [[30, 16, 64], [48, 28, 98], [72, 44, 132], mix([104, 66, 158], acc, 0.18 + 0.14 * pq)];
  for (let y = 0; y < H; y++) { const t = Math.min(1, y / GROUND) * 3, i = Math.min(2, Math.floor(t)), fr = t - i; for (let x = 0; x < W; x++) set(x, y, bayer(x, y) < fr ? sky[i + 1] : sky[i]); }
  // 2. étoiles (3 couches) : scintillement calé sur les temps
  const step = Math.floor(f / 2);
  (DAY ? [] : [{n: 46, sp: 0.25, c: [58, 53, 98]}, {n: 28, sp: 0.5, c: [107, 101, 152]}, {n: 14, sp: 0.9, c: [214, 208, 255]}]).forEach((L, li) => {
    for (let i = 0; i < L.n; i++) {
      const x = Math.floor(hash(li * 100 + i) * W), y = Math.floor((hash(li * 100 + i + 0.5) * GROUND + step * L.sp) % GROUND);
      set(x, y, L.c);
      if (li >= 1 && S.bAge < 4 && hash(i * 7 + S.bar * 3 + li) < (li === 2 ? 0.7 : 0.25)) { set(x - 1, y, L.c); set(x + 1, y, L.c); set(x, y - 1, L.c); set(x, y + 1, L.c); }
    }
  });
  // étoile filante aux mesures 3 et 7
  if (!DAY && (S.bar === 3 || S.bar === 7) && S.dAge < 30) for (let k = 0; k < 8; k++) { const px = Math.round(W - 35 - S.dAge * 7 + k * 5), py = Math.round(40 + S.dAge * 3.2 - k * 2.2); set(px, py, mix([255, 255, 255], sky[1], k / 8)); set(px + 1, py, mix([255, 255, 255], sky[1], k / 8)); }
  // 3. lune : halo qui pulse sur les basses
  const mx = W > H ? W - 56 : 238, my = W > H ? 46 : 62, hr = 24 + Math.round(8 * pq), hd = 0.28 + 0.3 * pq;
  for (let y = -hr; y <= hr; y++) for (let x = -hr; x <= hr; x++) {
    const r = Math.hypot(x, y);
    if (r <= 15) set(mx + x, my + y, DAY ? (r < 9 ? [255, 238, 182] : [255, 214, 140]) : ((x + 4) ** 2 + (y - 3) ** 2 < 14 || (x - 6) ** 2 + (y + 6) ** 2 < 8) ? [163, 157, 200] : [207, 201, 234]);
    else if (r < hr && bayer(mx + x, my + y) < (1 - (r - 15) / (hr - 15)) * hd) set(mx + x, my + y, DAY ? [255, 226, 186] : mix([42, 35, 80], acc, 0.25));
  }
  if (DAY) for (let i = 0; i < 5; i++) {                                         // nuages pixel (jour)
    const cxp = Math.round(((hash(i * 2.7) * (W + 80) + f * 0.05 * (1 + i * 0.35)) % (W + 80)) - 40), cyp = 36 + Math.floor(hash(i + 9) * Math.min(150, Math.max(40, GROUND - 190))), sc = 0.8 + hash(i + 4) * 0.7;
    [[-14, 2, 28], [-22, 5, 44], [-10, 8, 22]].forEach(([ox, oy, w], k) => rect(cxp + ox * sc, cyp + oy, w * sc, 4, k === 1 ? [255, 250, 242] : [255, 244, 236]));
    rect(cxp - 22 * sc, cyp + 9, 44 * sc, 1, [232, 208, 222]);
  }
  // 4. skylines
  const layer = (city: Bld[], speed: number, col: C, winCol: C, prob: number, far: boolean) => {
    const sc = Math.floor(f * speed);
    city.forEach((b) => {
      for (const off of [0, -540]) {
        const bx = (((b.x - sc) % 540) + 540) % 540 + off;
        if (bx > W || bx + b.w < 0) continue;
        rect(bx, GROUND - b.h, b.w, b.h, far ? col : mix(col, acc, 0.07 * pq));
        if (b.ant) { rect(bx + (b.w >> 1), GROUND - b.h - 7, 1, 7, col); if (Math.floor(f / 20 + b.id) % 2) set(bx + (b.w >> 1), GROUND - b.h - 8, [255, 93, 115]); }
        for (let wy = 4; wy < b.h - 3; wy += 5) for (let wx = 3; wx < b.w - 2; wx += 4) {
          const k = b.id * 13 + wy * 7 + wx, base = hash(k) < prob && (hash(k + 1) < 0.85 || Math.floor((f + k * 3) / 70) % 2 === 0);
          if (far) { if (base) rect(bx + wx, GROUND - b.h + wy, 2, 2, mix(WOFF, winCol, 0.3 + 0.35 * q(S.mid))); continue; }
          // skyline ÉGALISEUR : la bande dépend de la position écran, la hauteur du niveau sonore
          const sxp = bx + wx, band = Math.min(15, Math.max(0, Math.floor(sxp / W * 16))), lvl = S.bands[band] * 78, hh = b.h - wy;
          if (hh < lvl) rect(bx + wx, GROUND - b.h + wy, 2, 2, hh > lvl - 6 ? mix(winCol, [255, 255, 255], 0.65) : mix(winCol, [255, 255, 255], 0.12));
          else if (base && hash(k + 5) < 0.4) rect(bx + wx, GROUND - b.h + wy, 2, 2, mix(WOFF, winCol, 0.4));
        }
      }
    });
  };
  layer(FAR, 0.05, DAY ? [200, 180, 214] : [29, 22, 64], DAY ? [255, 236, 190] : acc, 0.3, true);
  // 5. brume tramée (moyennes)
  for (let y = GROUND - 55; y < GROUND; y++) for (let x = 0; x < W; x++) {
    const n = 0.5 + 0.5 * Math.sin(x * 0.045 + f * 0.05 + Math.sin(y * 0.12) * 1.6) * Math.sin(x * 0.021 - f * 0.03 + y * 0.05);
    const d = ((y - (GROUND - 55)) / 55) * n * (0.35 + 0.35 * q(S.mid)) * (nm === 'reflechit' ? 1.5 : 1);
    if (bayer(x, y) < d) bl(x, y, DAY ? [250, 216, 208] : mix([60, 52, 110], acc, 0.35), DAY ? 0.35 : 0.45);
  }
  // 6. faisceaux de lumière : explosion au 1er temps de chaque mesure, puis rémanence
  [0, 1].forEach((b) => {
    const bx = b ? W - 55 : 55, th = (b ? -1 : 1) * 0.7 * Math.sin((f / (FPB * 8)) * Math.PI * 2 + b * 2), thr = 0.16 + 0.45 * dq;
    for (let y = 70; y < GROUND; y++) { const d = GROUND - y, cx = bx + Math.tan(th) * d, half = 2 + d * 0.085; for (let x = Math.floor(cx - half); x <= cx + half; x++) if (bayer(x, y) < thr * (1 - d / 360)) bl(x, y, DAY ? [255, 242, 200] : mix(acc, [255, 255, 255], 0.5), 0.5); }
  });
  if (nm === 'victorieux') { const B = f - S.bAge; for (const j of [0, 1]) { // feux d'artifice pixel : un par temps, derrière les immeubles
    const n = Math.round(B / FPB) - j, age = S.bAge + j * FPB; if (age > 26) continue;
    const cx = 40 + Math.floor(hash(n * 3.7) * (W - 80)), cy = 60 + Math.floor(hash(n * 9.1) * 110), col = ([[255, 215, 106], [255, 122, 168], [122, 208, 255]] as C[])[((n % 3) + 3) % 3];
    for (let p = 0; p < 18; p++) { if (age > 16 && (p + age) % 2) continue; const a = (p / 18) * Math.PI * 2, r = age * 1.5 + 2; rect(Math.round(cx + Math.cos(a) * r), Math.round(cy + Math.sin(a) * r + age * age * 0.012), 2, 2, mix(col, [255, 255, 255], age < 4 ? 0.7 : 0.1)); } } }
  layer(NEAR, 0.12, DAY ? [134, 108, 154] : [18, 13, 40], wc, 0.38, false);
  if (nm === 'perplexe') for (let i = 0; i < 70; i++) { const sp = 5 + hash(i) * 4; rect(Math.floor(hash(i * 5.1) * W), Math.floor((hash(i + 0.3) * GROUND + f * sp) % GROUND), 1, 4, DAY ? [150, 150, 196] : [140, 152, 205]); }   // pluie
  // 7. sol : dalles, onde de lumière à chaque temps, liseré qui vibre
  const GCOL: C = DAY ? [214, 192, 204] : [18, 14, 36], GLINE: C = DAY ? [198, 174, 190] : [28, 22, 54];
  rect(0, GROUND, W, H - GROUND, GCOL);
  for (let y = GROUND + 1, r = 0; y < H; y += 9, r++) {
    rect(0, y + 8, W, 1, GLINE);
    for (let x = (r % 2) * 14; x < W; x += 28) rect(x, y, 1, 9, GLINE);
  }
  rect(0, GROUND, W, 1, mix(acc, [255, 255, 255], 0.5 * pq));
  // 8. reflet de la ville dans une rue mouillée (miroir tramé + ondulation)
  for (let y = GROUND + 3; y < H; y++) {
    const k = y - GROUND, a = Math.max(0, 1 - k / 64), wob = Math.round(Math.sin(k * 0.6 + f * 0.2) * 1.5 * (k / 64));
    for (let x = 0; x < W; x++) if (bayer(x, y) < a * 0.85) {
      const sx = Math.min(W - 1, Math.max(0, x + wob)), sy = GROUND - k, o = (sy * W + sx) * 4;
      set(x, y, mix(GCOL, [buf[o], buf[o + 1], buf[o + 2]], 0.6));
    }
  }
  if (S.bAge < 26) for (let y = GROUND + 2; y < H; y += 1) for (let x = 0; x < W; x++) { // onde de dalles
    const d = Math.hypot((x - MX) / 1.6, (y - GROUND) * 1.4), ring = S.bAge * 6;
    if (Math.abs(d - ring) < 7 && bayer(x, y) < 0.5 * (1 - S.bAge / 26)) bl(x, y, mix(acc, [255, 255, 255], 0.3), 0.55);
  }
  // 9. transition d'état : balayage tramé doux (jamais plein écran, pas de flash)
  if (lf < 8 && f >= 8) { const cov = [0.5, 0.4, 0.3, 0.22, 0.15, 0.09, 0.04, 0.01][lf]; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < cov) bl(x, y, mix(acc, [255, 255, 255], 0.25), 0.7); }
  // 10. vignette tramée
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const r2 = ((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2; if (r2 > 0.8 && bayer(x, y) < (r2 - 0.8) * 1.6) { const o = (y * W + x) * 4; const vk = DAY ? 0.9 : 0.55; buf[o] *= vk; buf[o + 1] *= vk; buf[o + 2] *= vk; } }
  ctx.putImageData(new ImageData(buf, W, H), 0, 0);
};

// ---------- MASCOTTE : sprites + machine d'états, calée sur le tempo ----------
const HOP = [[0, 'c'], [0, 'c'], [-8, 's'], [-16, 's'], [-22, 'n'], [-22, 'n'], [-16, 'n'], [-8, 'n'], [0, 'c']] as const;
const MINI = [0, -6, -10, -12, -10, -6, 0, 0];
const GL: Record<string, string[]> = {
  '?': ['.###.', '#...#', '....#', '..##.', '..#..', '.....', '..#..'],
  '+': ['..#..', '..#..', '#####', '..#..', '..#..'],
  'n': ['..####', '..#..#', '..#...', '..#...', '###...', '###...'],
  'h': ['.##.##.', '#######', '#######', '.#####.', '..###..', '...#...'],
};
const dk = (hex: string) => { const n = parseInt(hex.slice(1), 16); return `rgb(${[n >> 16, (n >> 8) & 255, n & 255].map((v) => Math.round(v * 0.6)).join(',')})`; };   // glyphes plus foncés le jour
const Glyph: React.FC<{g: string; x: number; y: number; s: number; c: string}> = ({g, x, y, s, c}) => y < GLYPH_MIN_Y ? null : (
  <>{GL[g].flatMap((row, j) => row.split('').map((ch, i) => ch === '#' ? <rect key={`${i}-${j}`} x={x + i * s} y={y + j * s} width={s} height={s} fill={DAY ? dk(c) : c} /> : null))}</>
);

const spriteState = (si: number, lf: number, f: number, L: number) => {
  const st = STATES[si], half = L / 2, pi = lf < half ? 0 : 1, tp = lf - half * pi, amp = pi === 0 ? 1.25 : 0.7, k = Math.floor(tp / 3);
  let v = 'n', dy = 0, dx = 0;
  // sauts réduits : la mascotte reste sous les sous-titres
  if (k < HOP.length) { dy = Math.round(HOP[k][0] * amp * 0.32); v = HOP[k][1]; if (k === 0) v = 'w'; }
  else {
    const t = tp - HOP.length * 3, beatN = f / FPB;
    v = Math.floor(beatN) % 2 ? 'i' : 'n'; // respire à chaque temps
    if (st.name === 'neutre') { const qd = Math.floor((beatN * 4) % 8); dx = [-4, -4, 0, 0, 4, 4, 0, 0][qd]; dy = qd % 2 ? -Math.round(5 * 0.6) : 0; v = qd % 2 ? 'n' : 'c'; } // danse : 8 pas / 2 temps
    if (st.name === 'victorieux') dy = Math.round(MINI[Math.floor((beatN % 1) * 8)] * 0.6); // 1 saut par temps
    if (st.name === 'perplexe' && t % 36 < 12) dx = [-2, 2, -2, 2, -1, 1][Math.floor((t % 36) / 2)];
  }
  return {name: st.name, pose: st.poses[pi], v, dx, dy, tp, k};
};


// ---------- ÎLOT ANDIN FLOTTANT sous la mascotte : roche en strates, terrasses de pierre, herbe, escalier, arbre, lucioles ----------
const col = (c: C) => `rgb(${c.map(Math.round).join(',')})`;
const hw = (rx: number, ry: number, dy: number) => Math.round(rx * Math.sqrt(Math.max(0, 1 - (dy / ry) ** 2)));
const Ell: React.FC<{cx: number; cy: number; rx: number; ry: number; fill: C}> = ({cx, cy, rx, ry, fill}) => (
  <>{Array.from({length: 2 * ry + 1}, (_, i) => { const dy = i - ry, w = hw(rx, ry, dy); return <rect key={i} x={cx - w} y={cy + dy} width={2 * w} height={1} fill={col(fill)} />; })}</>
);
const Ring: React.FC<{cx: number; cy: number; rx: number; ry: number; fill: C}> = ({cx, cy, rx, ry, fill}) => (
  <>{Array.from({length: 2 * ry + 1}, (_, i) => {
    const dy = i - ry, w = hw(rx, ry, dy), inner = Math.abs(dy) === ry ? 0 : hw(rx, ry, dy > 0 ? dy - 1 : dy + 1) - 1;
    return <g key={i}><rect x={cx - w} y={cy + dy} width={Math.max(1, w - inner)} height={1} fill={col(fill)} /><rect x={cx + inner} y={cy + dy} width={Math.max(1, w - inner)} height={1} fill={col(fill)} /></g>;
  })}</>
);
// cylindre : flancs en 4 bandes de lumière (gauche claire → droite sombre), dessus, anneau
const Cyl: React.FC<{cx: number; cy: number; rx: number; ry: number; h: number; side: C[]; top: C; ring?: C}> = ({cx, cy, rx, ry, h, side, top, ring}) => (
  <>
    {Array.from({length: h + 1}, (_, yy) => Array.from({length: 2 * ry + 1}, (_, i) => {
      if (yy < h && i < ry) return null; const dy = i - ry, w = hw(rx, ry, dy), y = cy + yy + dy, cuts = [-w, -w * 0.45, w * 0.05, w * 0.55, w];
      return side.map((c, k) => <rect key={`${yy}-${i}-${k}`} x={Math.round(cx + cuts[k])} y={y} width={Math.round(cuts[k + 1] - cuts[k])} height={1} fill={col(c)} />);
    }))}
    <Ell cx={cx} cy={cy} rx={rx} ry={ry} fill={top} />
    {ring && <Ring cx={cx} cy={cy} rx={rx} ry={ry} fill={ring} />}
  </>
);

const STONE: C[] = [[184, 160, 146], [156, 132, 122], [122, 100, 100], [90, 74, 84]];
const GOLD: C = [224, 185, 85], FRAMB: C = [166, 61, 99];
const Island: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, cx = MX, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), px: React.JSX.Element[] = [];
  const rock = (x: number, w: number, yy: number): C => { const l = x < -w * 0.35 ? 0 : x < w * 0.3 ? 1 : 2; const t = [[130, 106, 114], [100, 80, 94], [68, 54, 80]][l]; return (yy % 3 === 0 ? t.map((v) => v * 0.86) : t) as C; };
  for (let yy = 0; yy < 9; yy++) {                                              // roche : strates, éclats tramés, bas déchiqueté
    const w = Math.round(68 - yy * 3.6 + (hash(yy * 3.1) - 0.5) * 3);
    for (let x = -w; x < w; x++) { if (yy > 5 && hash(x * 1.7 + yy) > 1 - (yy - 5) * 0.2) continue; const sp = (x + yy * 2) % 5 === 0 && hash(x + yy * 9) > 0.45;
      px.push(<rect key={`r${yy}-${x}`} x={cx + x} y={g + 6 + yy} width={1} height={1} fill={col(sp ? rock(x, w, yy + 1).map((v) => v * 1.25) as C : rock(x, w, yy))} />); }
  }
  [-46, -22, 8, 34, 52].forEach((x, i) => { const len = 3 + Math.floor(hash(i * 4.4) * 3), sw = Math.round(Math.sin(f / 11 + i)) * (len > 4 ? 1 : 0);   // racines qui pendent (≤ g+14)
    for (let k = 0; k < len; k++) px.push(<rect key={`t${i}-${k}`} x={cx + x + (k > 2 ? sw : 0)} y={g + 13 + k - (i % 2)} width={1} height={1} fill={col(k === len - 1 ? [136, 168, 104] : [92, 66, 68])} />); });
  px.push(<rect key="cry" x={cx + 20} y={g + 9} width={2} height={3} fill={col(mix(GOLD, [255, 255, 255], 0.2 + 0.6 * beat))} />);   // cristal doré dans la roche
  return (
    <g transform={`translate(0 ${bob})`}>
      {px}
      <Ell cx={cx} cy={g - 1} rx={70} ry={8} fill={[52, 112, 90]} />            {/* épaisseur de l'herbe (lèvre sombre) */}
      <Ell cx={cx} cy={g - 2} rx={70} ry={8} fill={[92, 168, 126]} />
      <Ring cx={cx} cy={g - 2} rx={70} ry={8} fill={[150, 214, 160]} />
      <Cyl cx={cx} cy={g - 7} rx={50} ry={6} h={3} side={STONE} top={[218, 194, 166]} ring={mix([236, 214, 178], GOLD, 0.3 + 0.6 * beat)} />
      <Cyl cx={cx} cy={g - 12} rx={32} ry={4} h={2} side={STONE} top={[232, 210, 178]} ring={mix([240, 222, 190], GOLD, 0.3 + 0.6 * beat)} />
      {[0, 1, 2].map((i) => <rect key={`st${i}`} x={cx - 66 + i * 4} y={g - 1 + i} width={8 - i * 2 + 4} height={1 + (i === 2 ? 1 : 0)} fill={col(STONE[i])} />)}   {/* escalier */}
      <rect x={cx + 55} y={g - 8} width={2} height={5} fill="#6a4a3a" />                                              {/* arbre andin (queñua) */}
      {[[0, 3], [-1, 5], [-2, 7], [-3, 9]].map(([o, w], k) => <rect key={`tr${k}`} x={cx + 56 + o - (w >> 1) + 1} y={g - 20 + k * 3} width={w} height={3} fill={col(k % 2 ? [78, 150, 112] : [104, 178, 128])} />)}
      {[[-58, 0, 0], [-40, 4, 1], [44, 2, 0], [62, 3, 1], [30, 5, 1], [-26, 6, 0], [18, 2, 0]].map(([x, y, k], i) => <g key={`fl${i}`}><rect x={cx + x} y={g + y - 3} width={1} height={2} fill="#78c486" /><rect x={cx + x - (k ? 0 : 0)} y={g + y - 4} width={2} height={1} fill={col(k ? mix(FRAMB, [255, 255, 255], beat * 0.5) : mix(GOLD, [255, 255, 255], beat * 0.5))} /></g>)}
      {[0, 1, 2, 3, 4].map((i) => { const t = (f * (0.35 + hash(i) * 0.3) + hash(i + 7) * 90) % 90, a = 1 - t / 90; return a > 0.15 && <rect key={`ff${i}`} x={Math.round(cx - 74 + hash(i + 3) * 148 + Math.sin(t / 7 + i) * 4)} y={Math.round(g - 4 - t * 0.34)} width={1} height={1} fill={col(mix([40, 34, 90], [255, 236, 160], a))} />; })}
    </g>
  );
};
// herbes et fleurs devant la mascotte : cachent le bas coupé net des poses en buste et la posent sur l'îlot
const IslandFront: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4);
  return (
    <g transform={`translate(0 ${bob})`}>
      {Array.from({length: 23}, (_, i) => { const x = MX - 33 + i * 3, h = 2 + Math.floor(hash(i * 2.3) * 3), sw = Math.round(Math.sin(f / 9 + i)) * (h > 3 ? 1 : 0);
        return <g key={i}><rect x={x} y={g - h + 1} width={1} height={h} fill={col(i % 3 ? [104, 184, 132] : [64, 134, 100])} /><rect x={x + sw} y={g - h} width={1} height={1} fill={col([150, 214, 160])} /></g>; })}
      {[-24, -6, 15, 27].map((x, i) => <rect key={i} x={MX + x} y={g - 4} width={2} height={2} fill={col(i % 2 ? mix(FRAMB, [255, 255, 255], beat * 0.5) : mix(GOLD, [255, 255, 255], beat * 0.5))} />)}
    </g>
  );
};

// ---------- SAISON « FÊTES » (rouge & or) : collines, chalets, sapins, guirlande, neige, traîneau — props.season === 'fetes' ----------
// Même moteur que drawBg (canvas pixel, tramage Bayer, signaux musicaux) mais décor de Noël. Le rendu standard n'est pas touché.
const FRED: C = [205, 36, 56], FGOLD: C = [248, 190, 70], FGREEN: C = [26, 110, 72], FICE: C = [178, 214, 246], FSNOW: C = [250, 252, 255];
const FACC: Record<string, C> = {neutre: [214, 60, 72], perplexe: [150, 200, 240], reflechit: [90, 190, 130], victorieux: [248, 190, 70]};   // accent par état (liseré mascotte, onde de sol)
const BULBS: C[] = [FRED, FGOLD, FGREEN, FICE];
type FPal = {sky: C[]; hills: C[]; tree: C; ground: C; shade: C; glow: C};
const FP: Record<string, FPal> = {
  night: {sky: [[52, 6, 22], [104, 16, 34], [160, 34, 46], [232, 128, 74]], hills: [[132, 52, 74], [178, 100, 116], [222, 170, 182]], tree: [20, 96, 64], ground: [196, 138, 152], shade: [150, 88, 106], glow: [255, 206, 120]},
  day: {sky: [[226, 108, 104], [240, 150, 132], [250, 196, 164], [255, 232, 196]], hills: [[240, 186, 180], [252, 216, 208], [255, 244, 240]], tree: [32, 116, 80], ground: [255, 246, 244], shade: [240, 208, 206], glow: [255, 232, 170]},
};
const drawFetes = (ctx: CanvasRenderingContext2D, f: number, si: number, lf: number) => {
  const P = DAY ? FP.day : FP.night, S = sig(f, REACT), nm = STATES[si].name, G = GROUND, k = G / 395, buf = new Uint8ClampedArray(W * H * 4);
  const set = (x: number, y: number, c: C) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] = c[0]; buf[o + 1] = c[1]; buf[o + 2] = c[2]; buf[o + 3] = 255; };
  const bl = (x: number, y: number, c: C, a: number) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] += (c[0] - buf[o]) * a; buf[o + 1] += (c[1] - buf[o + 1]) * a; buf[o + 2] += (c[2] - buf[o + 2]) * a; };
  const rect = (x: number, y: number, w: number, h: number, c: C) => { x = Math.round(x); y = Math.round(y); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) set(x + i, y + j, c); };
  const pq = q(S.beat * 0.6 + S.bass * 0.4), bi = Math.floor(f / FPB), acc: C = ACC_OVERRIDE ?? FACC[nm];
  // 1. ciel dithéré + lueur d'horizon qui respire sur les basses
  for (let y = 0; y < H; y++) { const t = Math.min(1, y / G) * 3, i = Math.min(2, Math.floor(t)), fr = t - i; for (let x = 0; x < W; x++) set(x, y, bayer(x, y) < fr ? P.sky[i + 1] : P.sky[i]); }
  const gh = Math.round(130 * k);
  for (let y = G - gh; y < G; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < ((y - (G - gh)) / gh) * 0.5) bl(x, y, P.glow, (DAY ? 0.22 : 0.3) + 0.08 * pq);
  // 2. étoiles qui scintillent (nuit) · nuages qui dérivent (jour)
  if (!DAY) for (let i = 0; i < 50; i++) {
    const x = Math.floor(hash(i * 1.7) * W), y = 26 + Math.floor(hash(i * 2.9 + 0.5) * Math.max(10, G - 166)), tw = (Math.floor(f / 8) + i) % 6, c: C = tw === 0 ? [255, 255, 255] : i % 3 === 0 ? [255, 240, 190] : [200, 214, 240];
    set(x, y, c); if (tw === 0) { set(x - 1, y, c); set(x + 1, y, c); set(x, y - 1, c); set(x, y + 1, c); }
  } else for (let i = 0; i < 5; i++) {
    const cx = Math.round(((hash(i * 2.7) * (W + 80) + f * 0.05 * (1 + i * 0.35)) % (W + 80)) - 40), cy = 28 + Math.floor(hash(i + 9) * 45), sc = 0.8 + hash(i + 4) * 0.6;
    [[-14, 2, 28], [-22, 5, 44], [-10, 8, 22]].forEach(([ox, oy, w]) => rect(cx + ox * sc, cy + oy, w * sc, 4, [255, 252, 250]));
  }
  // 3. lune / soleil d'hiver : halo qui pulse sur les basses
  const mx = W > H ? W - 56 : W - 32, my = W > H ? 46 : 70, hr = 24 + Math.round(4 * pq);
  for (let y = -hr; y <= hr; y++) for (let x = -hr; x <= hr; x++) {
    const r = Math.hypot(x, y);
    if (r <= 14) set(mx + x, my + y, DAY ? [255, 236, 160] : [252, 244, 214]);
    else if (r < hr && bayer(mx + x, my + y) < (1 - (r - 14) / (hr - 14)) * (0.3 + 0.12 * pq)) set(mx + x, my + y, mix(P.glow, [255, 255, 255], 0.2));
  }
  // 4. traîneau du Père Noël : traverse le ciel en boucle, renne aux pattes animées, traînée dorée qui scintille
  {
    const sx = Math.round((f % (W + 120)) - 70), sy = (W > H ? 28 : 44) + Math.round(Math.sin(f / 18) * 2), rc: C = DAY ? [150, 100, 70] : [236, 204, 160];
    for (let j = 0; j < 14; j++) if ((f + j) % 4 < 3) set(sx - 4 - j * 2, sy + 6 + Math.floor(j / 3), j % 2 ? FGOLD : [255, 244, 190]);
    rect(sx - 2, sy + 4, 11, 3, FRED); rect(sx - 3, sy + 2, 3, 3, FRED); rect(sx + 8, sy + 2, 1, 3, FRED); rect(sx - 4, sy + 8, 14, 1, FGOLD); set(sx - 4, sy + 7, FGOLD); set(sx + 10, sy + 7, FGOLD);
    rect(sx + 2, sy + 1, 3, 3, FSNOW); rect(sx + 3, sy, 2, 1, FRED);
    for (const dx of [13, 24]) {
      rect(sx + dx, sy + 4, 6, 2, rc); rect(sx + dx + 5, sy + 2, 3, 2, rc); set(sx + dx + 8, sy + 3, FRED); set(sx + dx + 6, sy, rc); set(sx + dx + 7, sy + 1, rc);
      for (const lx of [0, 1, 4, 5]) { set(sx + dx + lx, sy + 6, rc); set(sx + dx + lx + (((f >> 2) + lx) % 2 ? 1 : -1), sy + 7, rc); }
    }
    rect(sx + 9, sy + 5, 5, 1, FGOLD); rect(sx + 19, sy + 5, 5, 1, FGOLD);
  }
  // 5. feux d'artifice (état « victorieux » = Nouvel An), derrière les collines
  if (nm === 'victorieux') { const B = f - S.bAge; for (const j of [0, 1]) {
    const n = Math.round(B / FPB) - j, age = S.bAge + j * FPB; if (age > 26) continue;
    const cx = 40 + Math.floor(hash(n * 3.7) * (W - 80)), cy = 60 + Math.floor(hash(n * 9.1) * 110), c = ([[255, 215, 106], [230, 58, 74], [255, 255, 255], [60, 180, 110]] as C[])[((n % 4) + 4) % 4];
    for (let p = 0; p < 18; p++) { if (age > 16 && (p + age) % 2) continue; const a = (p / 18) * Math.PI * 2, r = age * 1.5 + 2; rect(Math.round(cx + Math.cos(a) * r), Math.round(cy + Math.sin(a) * r + age * age * 0.012), 2, 2, mix(c, [255, 255, 255], age < 4 ? 0.7 : 0.1)); } } }
  // 6. sapin : 2 à 4 étages, neige sur les bords, guirlande dont les boules s'allument en chenille sur les temps
  const tree = (x: number, base: number, h: number, c: C, lights: boolean, star: boolean) => {
    rect(x, base - 3, 2, 3, [92, 58, 48]);
    const tiers = h >= 22 ? 4 : h >= 14 ? 3 : 2, th = Math.floor((h - 2) / tiers) + 2;
    for (let t = 0; t < tiers; t++) {
      const top = base - 3 - h + 2 + t * (th - 3), wmax = 3 + t * 3 + Math.floor(h / 9);
      for (let r = 0; r < th; r++) {
        const w = Math.max(1, Math.floor((wmax * (r + 1)) / th));
        rect(x + 1 - w, top + r, 2 * w, 1, (r + t) % 2 ? mix(c, [8, 48, 36], 0.25) : mix(c, [90, 170, 110], 0.15));
        if (r % 2 === 0 && w > 1) { set(x + 1 - w, top + r, FSNOW); set(x + w, top + r, FSNOW); }
      }
      rect(x, top, 2, 1, FSNOW);
      if (lights) { const n = Math.max(2, Math.floor(wmax / 2)); for (let j = 0; j < n * 2; j++) {
        const lx = x + 1 - wmax + 1 + Math.floor((j * (2 * wmax - 2)) / (n * 2)), ly = top + th - 2 - (j % 2) * 2, b = BULBS[(j + t) % 4];
        set(lx, ly, (bi + j + t) % 3 !== 0 ? b : mix(b, c, 0.6)); } }
    }
    if (star) { const sy = base - 3 - h - 2, sc = mix(FGOLD, [255, 255, 255], 0.6 * pq); rect(x, sy, 2, 2, sc); set(x - 1, sy, FGOLD); set(x + 2, sy, FGOLD); set(x, sy - 1, [255, 240, 170]); set(x + 1, sy + 2, FGOLD); }
  };
  // 7. chalet : rondins, toit rouge enneigé, fenêtre dorée (vacille parfois), cheminée qui fume
  const house = (x: number, base: number, w: number, h: number, id: number) => {
    const wall: C = DAY ? [150, 98, 70] : [104, 62, 46], chx = x + w - 5, cht = base - h - Math.floor(w / 2) - 3, lit = Math.floor((f + id * 40) / 90) % 5 !== 0, wx = x + 3;
    rect(x, base - h, w, h, wall); for (let r = 0; r < h; r += 3) rect(x, base - h + r, w, 1, mix(wall, [40, 24, 20], 0.25));
    for (let r = 0; r < Math.floor(w / 2) + 3; r++) rect(x - 2 + r, base - h - 1 - r, w + 4 - 2 * r, 1, r % 2 ? mix(FRED, [120, 16, 30], 0.3) : FRED);
    rect(x - 3, base - h - 2, w + 6, 2, FSNOW); rect(x + Math.floor(w / 2) - 1, base - h - Math.floor(w / 2) - 3, 3, 1, FSNOW);
    rect(chx, cht, 3, 5, [120, 70, 60]); rect(chx, cht - 1, 3, 1, FSNOW);
    rect(wx, base - h + 4, 4, 4, lit ? P.glow : mix(wall, [30, 20, 20], 0.3)); rect(wx - 1, base - h + 3, 6, 1, FSNOW);
    rect(x + w - 8, base - 7, 4, 7, [70, 40, 34]); set(x + w - 5, base - 4, FGOLD);
    if (!DAY && lit) for (let dy = -5; dy <= 5; dy++) for (let dx = -5; dx <= 5; dx++) if (Math.hypot(dx, dy) < 5.5 && bayer(wx + 2 + dx, base - h + 6 + dy) < 0.3) bl(wx + 2 + dx, base - h + 6 + dy, P.glow, 0.45);
    for (let j = 0; j < 4; j++) { const t = (f * 0.5 + j * 15 + id * 9) % 60; bl(chx + 1 + Math.sin(t / 9 + j) * 2 + t * 0.04, cht - 2 - t * 0.35, DAY ? [230, 236, 246] : [200, 208, 224], 0.75 * (1 - t / 60)); }
  };
  // 8. collines (3 couches) : crête claire, ombrage tramé, scintillements sur les temps ; chalets et sapins posés sur la couche 2
  const offs = [118, 70, 24], amps = [34, 30, 22], f1 = [0.021, 0.034, 0.05], f2 = [0.06, 0.09, 0.13], sd = [0.7, 2.0, 3.4];
  for (let L = 0; L < 3; L++) {
    const c = P.hills[L], arr: number[] = [];
    for (let x = 0; x < W; x++) {
      const top = Math.round(G - offs[L] * k - amps[L] * k * (0.5 + 0.5 * Math.sin(x * f1[L] + sd[L])) - amps[L] * k * 0.35 * Math.sin(x * f2[L] + sd[L] * 2.3)); arr.push(top);
      rect(x, top, 1, G - top, c); rect(x, top, 1, 2, mix(c, [255, 255, 255], 0.55)); if (bayer(x, top + 3) < 0.5) set(x, top + 2, mix(c, [255, 255, 255], 0.3));
      for (let j = 3; j < 14; j++) if (top + j < G && bayer(x, top + j) < 0.22 * (1 - j / 14)) set(x, top + j, mix(c, P.shade, 0.6));
    }
    for (let i = 0; i < 12; i++) { const x = Math.floor(hash(i * 3.7 + L * 11) * W); if ((Math.floor(f / (FPB / 2)) + i) % 5 === 0) set(x, arr[x] - 1, FSNOW); }
    if (L === 0) for (let tx = 8; tx < W; tx += 17) tree(tx + Math.round((hash(tx) - 0.5) * 6), arr[Math.min(W - 1, tx)] + 3, 11 + Math.floor(hash(tx + 1) * 6), mix(P.tree, P.hills[0], 0.45), false, false);
    if (L === 1) {
      ([[0.074, 22, 13], [0.763, 24, 14], [0.385, 16, 10]] as [number, number, number][]).forEach(([fx, w, h], id) => { const x = Math.round(fx * W); house(x, arr[Math.min(W - 1, x + (w >> 1))] + 5, w, h, id); });
      [6, 50, 78, 164, 186, 236, 256].forEach((tx, i) => { const x = Math.round((tx / 270) * W); tree(x, arr[Math.min(W - 1, x)] + 4, 18 + Math.floor(hash(i + 3) * 8), P.tree, i % 2 === 0, false); });
    }
  }
  // 9. brume tramée (dense à l'état « réfléchit »)
  for (let y = G - Math.round(55 * k); y < G; y++) for (let x = 0; x < W; x++) {
    const n = 0.5 + 0.5 * Math.sin(x * 0.045 + f * 0.05 + Math.sin(y * 0.12) * 1.6) * Math.sin(x * 0.021 - f * 0.03 + y * 0.05), d = ((y - (G - Math.round(55 * k))) / (55 * k)) * n * (0.35 + 0.35 * q(S.mid)) * (nm === 'reflechit' ? 1.6 : 0.7);
    if (bayer(x, y) < d) bl(x, y, DAY ? [255, 236, 228] : [250, 206, 196], DAY ? 0.3 : 0.35);
  }
  // 10. sol de neige : plis, scintillements, onde de lumière à chaque temps
  rect(0, G, W, H - G, P.ground);
  for (let r = 0, y = G + 3; y < H; y += 6, r++) for (let x = 0; x < W; x++) if (bayer(x, y) < 0.5 && Math.sin(x * 0.09 + r * 6) > 0.2) set(x, y, P.shade);
  for (let i = 0; i < 60; i++) if ((Math.floor(f / 4) + i) % 4 !== 0) set(hash(i * 5.3) * W, G + 2 + hash(i * 8.1) * (H - G - 2), FSNOW);
  rect(0, G, W, 1, FSNOW);
  for (let y = G + 1; y < H; y++) for (let x = 0; x < W; x++) { const d = Math.hypot((x - MX) / 1.6, (y - G) * 1.4), ring = S.bAge * 6; if (Math.abs(d - ring) < 7 && bayer(x, y) < 0.5 * (1 - S.bAge / 26)) bl(x, y, mix(acc, [255, 255, 255], 0.4), 0.5); }
  // 11. premier plan : grands sapins sur les bords, cadeaux, cannes de Noël
  tree(Math.round(W * 0.063), G + 8, 54, P.tree, true, true); tree(Math.round(W * 0.933), G + 6, 46, P.tree, true, true);
  tree(Math.round(W * 0.148), G + 4, 28, mix(P.tree, [10, 70, 50], 0.2), true, false); tree(Math.round(W * 0.859), G + 3, 26, mix(P.tree, [10, 70, 50], 0.2), true, false);
  ([[-83, FRED], [-75, FGOLD], [73, FGOLD], [81, FRED]] as [number, C][]).forEach(([dx, c]) => { const gx = MX + dx; rect(gx, G - 5, 7, 6, c); rect(gx + 3, G - 5, 1, 6, FSNOW); rect(gx, G - 3, 7, 1, FSNOW); rect(gx + 1, G - 7, 2, 2, FSNOW); rect(gx + 4, G - 7, 2, 2, FSNOW); });
  [Math.round(W * 0.104), Math.round(W * 0.911)].forEach((cx) => { for (let r = 0; r < 12; r++) rect(cx, G - r, 2, 1, Math.floor(r / 2) % 2 === 0 ? FRED : FSNOW); [[1, -12], [2, -13], [3, -13], [4, -12], [4, -11]].forEach(([dx, dy], j) => set(cx + dx, G + dy, j % 2 ? FSNOW : FRED)); });
  // 12. guirlande lumineuse en haut (zone toujours visible) : 2 fils, ampoules en chenille sur les temps (≤ 1,5 Hz, petites surfaces)
  ([[3, 9, 0], [11, 7, 3]] as [number, number, number][]).forEach(([y0, sag, off], s) => {
    const pt = (x: number) => y0 + Math.round(sag * Math.sin(Math.PI * ((x % 90) / 90)));
    for (let x = 0; x < W; x++) set(x, pt(x), DAY ? [70, 90, 80] : [40, 52, 60]);
    for (let x = off + 2, n = 0; x < W; x += 9, n++) {
      const y = pt(x) + 1, c = BULBS[(n + s) % 4], on = (bi + n * 2 + s) % 3 !== 0 || nm === 'victorieux', cc = on ? c : mix(c, [30, 30, 40], 0.65);
      rect(x, y, 2, 3, cc); set(x, y + 3, cc);
      if (!DAY && on) for (let dy = -3; dy <= 5; dy++) for (let dx = -3; dx <= 4; dx++) if (Math.hypot(dx - 0.5, dy - 1) < 3.6 && bayer(x + dx, y + dy) < 0.3) bl(x + dx, y + dy, c, 0.5);
    }
  });
  // 13. neige : 3 couches en parallaxe, tempête à l'état « perplexe », atténuée derrière les sous-titres (Short)
  const storm = nm === 'perplexe', ar = (W * H) / (270 * 480);
  ([[110, 0.35, [200, 220, 245], 1], [80, 0.6, [255, 255, 255], 1], [26, 1.0, [255, 255, 255], 2]] as [number, number, C, number][]).forEach(([n0, v, c, size], L) => {
    for (let i = 0, n = Math.round(n0 * ar * (storm ? 1.8 : 1)); i < n; i++) {
      const y = (hash(i * 3.3 + L * 100 + 0.5) * H + f * v * (storm ? 1.6 : 1)) % H, x = (((hash(i * 7.1 + L * 100) * W + Math.sin(f / 30 + i) * 4 + (storm ? f * 0.5 * v : 0)) % W) + W) % W;
      if (W < H && y > H * 0.5375 && y < H * 0.596 && x > W * 0.2 && x < W * 0.8 && hash(i + L * 17) < 0.75) continue;
      set(x, y, c); if (size === 2) { set(x - 1, y, c); set(x + 1, y, c); set(x, y - 1, c); set(x, y + 1, c); }
    }
  });
  // 14. transition d'état : balayage tramé doux (jamais plein écran) · vignette tramée
  if (lf < 8 && f >= 8) { const cov = [0.5, 0.4, 0.3, 0.22, 0.15, 0.09, 0.04, 0.01][lf]; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < cov) bl(x, y, mix(acc, [255, 255, 255], 0.25), 0.7); }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const r2 = ((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2; if (r2 > 0.8 && bayer(x, y) < (r2 - 0.8) * 1.6) { const o = (y * W + x) * 4, vk = DAY ? 0.92 : 0.68; buf[o] *= vk; buf[o + 1] *= vk; buf[o + 2] *= vk; } }
  ctx.putImageData(new ImageData(buf, W, H), 0, 0);
};

// îlot enneigé (sapin décoré, cadeaux, glaçons, étincelles dorées) et neige devant la mascotte
const FROCK: C[][] = [[[124, 146, 188], [96, 118, 160], [72, 92, 130]], [[168, 190, 224], [140, 164, 204], [112, 138, 182]]];
const IslandF: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, cx = MX, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), bi = Math.floor(f / FPB), px: React.JSX.Element[] = [], rk = FROCK[DAY ? 1 : 0];
  for (let yy = 0; yy < 9; yy++) {                                              // roche glacée en strates, bas déchiqueté
    const w = Math.round(68 - yy * 3.6 + (hash(yy * 3.1) - 0.5) * 3);
    for (let x = -w; x < w; x++) { if (yy > 5 && hash(x * 1.7 + yy) > 1 - (yy - 5) * 0.2) continue; const t = rk[x < -w * 0.35 ? 0 : x < w * 0.3 ? 1 : 2], sp = (x + yy * 2) % 5 === 0 && hash(x + yy * 9) > 0.45;
      px.push(<rect key={`r${yy}-${x}`} x={cx + x} y={g + 6 + yy} width={1} height={1} fill={col(sp ? t.map((v) => v * 1.25) : t.map((v) => v * (yy % 3 === 0 ? 0.86 : 1)))} />); }
  }
  [-46, -22, 8, 34, 52].forEach((x, i) => { const len = 3 + Math.floor(hash(i * 4.4) * 3);                       // glaçons qui pendent
    for (let k = 0; k < len; k++) px.push(<rect key={`t${i}-${k}`} x={cx + x} y={g + 13 + k - (i % 2)} width={1} height={1} fill={col(k === len - 1 ? FSNOW : FICE)} />); });
  px.push(<rect key="cry" x={cx + 20} y={g + 9} width={2} height={3} fill={col(mix(FGOLD, [255, 255, 255], 0.2 + 0.6 * beat))} />);
  return (
    <g transform={`translate(0 ${bob})`}>
      {px}
      <Ell cx={cx} cy={g - 1} rx={70} ry={8} fill={[150, 176, 214]} />
      <Ell cx={cx} cy={g - 2} rx={70} ry={8} fill={[236, 244, 255]} />
      <Ring cx={cx} cy={g - 2} rx={70} ry={8} fill={FSNOW} />
      <Cyl cx={cx} cy={g - 7} rx={50} ry={6} h={3} side={STONE} top={[236, 244, 255]} ring={mix(FSNOW, FGOLD, 0.3 + 0.6 * beat)} />
      <Cyl cx={cx} cy={g - 12} rx={32} ry={4} h={2} side={STONE} top={[240, 248, 255]} ring={mix(FSNOW, FGOLD, 0.3 + 0.6 * beat)} />
      {[0, 1, 2].map((i) => <rect key={`st${i}`} x={cx - 66 + i * 4} y={g - 1 + i} width={8 - i * 2 + 4} height={1 + (i === 2 ? 1 : 0)} fill={col(STONE[i])} />)}
      <rect x={cx + 55} y={g - 8} width={2} height={5} fill="#5c3a30" />                                                {/* sapin décoré */}
      {[[0, 3], [-1, 5], [-2, 7], [-3, 9]].map(([o, w], k) => <g key={`tr${k}`}><rect x={cx + 56 + o - (w >> 1) + 1} y={g - 20 + k * 3} width={w} height={3} fill={col(k % 2 ? [20, 96, 64] : [34, 120, 80])} /><rect x={cx + 56 + o - (w >> 1) + 1} y={g - 20 + k * 3} width={Math.min(w, 3)} height={1} fill={col(FSNOW)} /></g>)}
      {[[-1, -9], [2, -12], [-2, -15], [1, -18]].map(([dx, dy], i) => <rect key={`bu${i}`} x={cx + 56 + dx} y={g + dy} width={1} height={1} fill={col((bi + i) % 3 ? BULBS[i % 4] : [60, 60, 70])} />)}
      <rect x={cx + 55} y={g - 24} width={2} height={2} fill={col(mix(FGOLD, [255, 255, 255], 0.6 * q(S.down)))} />
      {[[-58, FRED], [-49, FGOLD]].map(([x, c], i) => <g key={`gf${i}`}><rect x={cx + (x as number)} y={g - 6} width={6} height={5} fill={col(c as C)} /><rect x={cx + (x as number) + 2} y={g - 6} width={2} height={5} fill={col(FSNOW)} /><rect x={cx + (x as number)} y={g - 4} width={6} height={1} fill={col(FSNOW)} /></g>)}
      {[0, 1, 2, 3, 4].map((i) => { const t = (f * (0.35 + hash(i) * 0.3) + hash(i + 7) * 90) % 90, a = 1 - t / 90; return a > 0.15 && <rect key={`ff${i}`} x={Math.round(cx - 74 + hash(i + 3) * 148 + Math.sin(t / 7 + i) * 4)} y={Math.round(g - 4 - t * 0.34)} width={1} height={1} fill={col(mix([120, 40, 50], [255, 236, 160], a))} />; })}
    </g>
  );
};
const IslandFrontF: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4);
  return (
    <g transform={`translate(0 ${bob})`}>
      {Array.from({length: 23}, (_, i) => { const x = MX - 33 + i * 3, h = 2 + Math.floor(hash(i * 2.3) * 3), sw = Math.round(Math.sin(f / 9 + i)) * (h > 3 ? 1 : 0);
        return <g key={i}><rect x={x} y={g - h + 1} width={1} height={h} fill={col(i % 3 ? [226, 236, 252] : [176, 198, 232])} /><rect x={x + sw} y={g - h} width={1} height={1} fill={col(FSNOW)} /></g>; })}
      {[-24, -6, 15, 27].map((x, i) => <rect key={i} x={MX + x} y={g - 4} width={2} height={2} fill={col(i % 2 ? mix(FRED, [255, 255, 255], beat * 0.5) : mix(FGOLD, [255, 255, 255], beat * 0.5))} />)}
    </g>
  );
};

// ---------- SAISON « SAINT-VALENTIN » (rose poudré) : cerisiers, chalets, guirlande de cœurs, colombes, ballons, pétales — props.season === 'valentin' ----------
// Même moteur que drawBg/drawFetes (canvas pixel, tramage Bayer, signaux musicaux). Pas de violet : rose, rouge, crème, or, vert tendre.
const VRED: C = [214, 40, 74], VROSE: C = [240, 110, 150], VPINK: C = [252, 190, 208], VCREAM: C = [255, 246, 236], VGOLD: C = [248, 190, 70];
const VACC: Record<string, C> = {neutre: [236, 96, 140], perplexe: [255, 160, 120], reflechit: [120, 190, 150], victorieux: [248, 190, 70]};
type VPal = {sky: C[]; hills: C[]; canopy: C; ground: C; shade: C; glow: C; grass: C};
const VP: Record<string, VPal> = {
  night: {sky: [[58, 10, 34], [112, 26, 62], [176, 56, 88], [244, 150, 120]], hills: [[150, 52, 92], [196, 92, 126], [236, 150, 170]], canopy: [222, 104, 142], ground: [206, 146, 164], shade: [160, 96, 120], glow: [255, 196, 150], grass: [40, 100, 80]},
  day: {sky: [[250, 176, 190], [252, 204, 208], [254, 226, 214], [255, 244, 226]], hills: [[248, 190, 204], [252, 214, 220], [255, 238, 238]], canopy: [246, 150, 180], ground: [255, 238, 240], shade: [246, 208, 216], glow: [255, 236, 190], grass: [96, 170, 110]},
};
const HEART = ['0110110', '1111111', '1111111', '0111110', '0011100', '0001000'];
const drawValentin = (ctx: CanvasRenderingContext2D, f: number, si: number, lf: number) => {
  const P = DAY ? VP.day : VP.night, S = sig(f, REACT), nm = STATES[si].name, G = GROUND, k = G / 395, buf = new Uint8ClampedArray(W * H * 4);
  const set = (x: number, y: number, c: C) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] = c[0]; buf[o + 1] = c[1]; buf[o + 2] = c[2]; buf[o + 3] = 255; };
  const bl = (x: number, y: number, c: C, a: number) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] += (c[0] - buf[o]) * a; buf[o + 1] += (c[1] - buf[o + 1]) * a; buf[o + 2] += (c[2] - buf[o + 2]) * a; };
  const rect = (x: number, y: number, w: number, h: number, c: C) => { x = Math.round(x); y = Math.round(y); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) set(x + i, y + j, c); };
  const heart = (x: number, y: number, s: number, c: C, hl = true) => { for (let j = 0; j < 6; j++) for (let i = 0; i < 7; i++) if (HEART[j][i] === '1') rect(x + i * s, y + j * s, s, s, c); if (hl) set(x + s, y + s, mix(c, [255, 255, 255], 0.6)); };
  const pq = q(S.beat * 0.6 + S.bass * 0.4), bi = Math.floor(f / FPB), acc: C = ACC_OVERRIDE ?? VACC[nm];
  // 1. ciel dithéré + lueur d'horizon qui respire sur les basses
  for (let y = 0; y < H; y++) { const t = Math.min(1, y / G) * 3, i = Math.min(2, Math.floor(t)), fr = t - i; for (let x = 0; x < W; x++) set(x, y, bayer(x, y) < fr ? P.sky[i + 1] : P.sky[i]); }
  const gh = Math.round(130 * k);
  for (let y = G - gh; y < G; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < ((y - (G - gh)) / gh) * 0.5) bl(x, y, P.glow, (DAY ? 0.22 : 0.3) + 0.08 * pq);
  // 2. étoiles qui scintillent (nuit) · nuages qui dérivent (jour)
  if (!DAY) for (let i = 0; i < 46; i++) {
    const x = Math.floor(hash(i * 1.7) * W), y = 26 + Math.floor(hash(i * 2.9 + 0.5) * Math.max(10, G - 166)), tw = (Math.floor(f / 8) + i) % 6, c: C = tw === 0 ? [255, 255, 255] : i % 3 === 0 ? [255, 236, 220] : [255, 214, 224];
    set(x, y, c); if (tw === 0) { set(x - 1, y, c); set(x + 1, y, c); set(x, y - 1, c); set(x, y + 1, c); }
  } else for (let i = 0; i < 5; i++) {
    const cx = Math.round(((hash(i * 2.7) * (W + 80) + f * 0.05 * (1 + i * 0.35)) % (W + 80)) - 40), cy = 28 + Math.floor(hash(i + 9) * 45), sc = 0.8 + hash(i + 4) * 0.6;
    [[-14, 2, 28], [-22, 5, 44], [-10, 8, 22]].forEach(([ox, oy, w]) => rect(cx + ox * sc, cy + oy, w * sc, 4, [255, 252, 250]));
  }
  // 3. lune / soleil : halo qui pulse sur les basses
  const mx = W > H ? W - 56 : W - 34, my = W > H ? 46 : 74, hr = 24 + Math.round(4 * pq);
  for (let y = -hr; y <= hr; y++) for (let x = -hr; x <= hr; x++) {
    const r = Math.hypot(x, y);
    if (r <= 14) set(mx + x, my + y, DAY ? [255, 240, 190] : [255, 244, 224]);
    else if (r < hr && bayer(mx + x, my + y) < (1 - (r - 14) / (hr - 14)) * (0.3 + 0.12 * pq)) set(mx + x, my + y, mix(P.glow, [255, 255, 255], 0.2));
  }
  // 4. deux colombes qui traversent le ciel en boucle, traînée de petits cœurs
  {
    const dx = Math.round((f * 0.8) % (W + 140)) - 80, dy = (W > H ? 28 : 46) + Math.round(Math.sin(f / 18) * 2), up = (f >> 2) % 2 === 0;
    const dove = (x: number, y: number, wingUp: boolean) => {
      const sh: C = DAY ? [214, 206, 218] : [226, 214, 226];
      rect(x, y + 2, 7, 3, [255, 255, 255]); rect(x + 6, y + 1, 3, 3, [255, 255, 255]); set(x + 9, y + 2, VGOLD); set(x + 7, y + 1, [30, 30, 40]); rect(x - 2, y + 3, 3, 1, sh);
      if (wingUp) { rect(x + 2, y - 2, 4, 4, [255, 255, 255]); rect(x + 1, y - 3, 3, 2, sh); } else rect(x + 2, y + 4, 4, 3, sh);
    };
    for (let j = 0; j < 7; j++) { if (j % 2 === 0 && (f + j) % 6 < 5) heart(dx - 14 - j * 9, dy + 6 + (j % 2) * 2, 1, [VRED, VPINK, VGOLD][j % 3], false); else if (j % 2) set(dx - 12 - j * 9, dy + 8, VPINK); }
    dove(dx, dy, up); dove(dx + 18, dy - 5, !up);
  }
  // 5. feux d'artifice en cœurs (état « victorieux »), derrière les collines
  if (nm === 'victorieux') { const B = f - S.bAge; for (const j of [0, 1]) {
    const n = Math.round(B / FPB) - j, age = S.bAge + j * FPB; if (age > 26) continue;
    const cx = 50 + Math.floor(hash(n * 3.7) * (W - 100)), cy = 70 + Math.floor(hash(n * 9.1) * 100), c = ([[230, 58, 74], [255, 140, 180], [255, 215, 106], [255, 255, 255]] as C[])[((n % 4) + 4) % 4], r = Math.min(1, (age + 2) / 12);
    for (let p = 0; p < 26; p++) { if (age > 16 && (p + age) % 2) continue; const a = (p / 26) * Math.PI * 2, hx = 16 * Math.sin(a) ** 3, hy = -(13 * Math.cos(a) - 5 * Math.cos(2 * a) - 2 * Math.cos(3 * a) - Math.cos(4 * a));
      rect(cx + hx * r, cy + hy * r + age * age * 0.012, 2, 2, mix(c, [255, 255, 255], age < 4 ? 0.7 : 0.1)); } } }
  // 6. cerisier : tronc, houppier tramé qui scintille (étincelles blanches en rotation)
  const cherry = (x: number, base: number, h: number) => {
    const hh = Math.floor(h / 2), r = Math.max(4, hh + 1), cy = base - hh - r + 2;
    rect(x, base - hh, 2, hh, [96, 62, 56]);
    for (let yy = -r; yy <= r; yy++) for (let xx = -r - 2; xx <= r + 2; xx++) if ((xx / (r + 2)) ** 2 + (yy / r) ** 2 <= 1) {
      let c: C = (xx + yy) % 3 ? P.canopy : mix(P.canopy, [255, 255, 255], 0.3);
      if (yy > r * 0.5 && bayer(x + xx, cy + yy) < 0.4) c = mix(P.canopy, [90, 30, 50], 0.3);
      set(x + 1 + xx, cy + yy, c);
    }
    for (let i = 0; i < r; i++) if (((f >> 3) + i + x) % 5 === 0) set(x + 1 + Math.round((hash(i * 3.1 + x) * 2 - 1) * r), cy + Math.round((hash(i * 5.7 + x) * 1.5 - 1) * r * 0.7), [255, 255, 255]);
  };
  // 7. chalet : toit rose, cœur au pignon, fenêtre qui vacille, petits cœurs qui s'échappent de la cheminée
  const house = (x: number, base: number, w: number, h: number, id: number) => {
    const wall: C = DAY ? [255, 230, 226] : [170, 116, 120], chx = x + w - 5, cht = base - h - Math.floor(w / 2) - 3, lit = Math.floor((f + id * 40) / 90) % 5 !== 0, wx = x + 3;
    rect(x, base - h, w, h, wall); for (let r = 0; r < h; r += 4) rect(x, base - h + r, w, 1, mix(wall, [120, 60, 70], 0.12));
    for (let r = 0; r < Math.floor(w / 2) + 3; r++) rect(x - 2 + r, base - h - 1 - r, w + 4 - 2 * r, 1, r % 2 ? mix(VROSE, [60, 10, 30], 0.25) : VROSE);
    rect(chx, cht, 3, 5, [150, 90, 90]);
    rect(wx, base - h + 4, 4, 4, lit ? P.glow : mix(wall, [60, 30, 40], 0.3)); rect(wx - 1, base - h + 8, 6, 1, [255, 255, 255]);
    rect(x + w - 8, base - 7, 4, 7, [110, 50, 60]); heart(x + Math.floor(w / 2) - 3, base - h - Math.floor(w / 4), 1, VRED, false);
    if (!DAY && lit) for (let dy = -5; dy <= 5; dy++) for (let dx = -5; dx <= 5; dx++) if (Math.hypot(dx, dy) < 5.5 && bayer(wx + 2 + dx, base - h + 6 + dy) < 0.3) bl(wx + 2 + dx, base - h + 6 + dy, P.glow, 0.45);
    for (let j = 0; j < 3; j++) { const t = (f * 0.5 + j * 20 + id * 9) % 60; bl(chx + 1 + Math.sin(t / 9 + j) * 2 + t * 0.04, cht - 2 - t * 0.35, VPINK, 0.85 * (1 - t / 60)); }
  };
  // 8. collines (3 couches) : crête herbeuse, ombrage tramé ; cerisiers lointains, chalets et cerisiers sur la couche 2
  const offs = [118, 70, 24], amps = [34, 30, 22], f1 = [0.021, 0.034, 0.05], f2 = [0.06, 0.09, 0.13], sd = [0.7, 2.0, 3.4];
  for (let L = 0; L < 3; L++) {
    const c = P.hills[L], arr: number[] = [];
    for (let x = 0; x < W; x++) {
      const top = Math.round(G - offs[L] * k - amps[L] * k * (0.5 + 0.5 * Math.sin(x * f1[L] + sd[L])) - amps[L] * k * 0.35 * Math.sin(x * f2[L] + sd[L] * 2.3)); arr.push(top);
      rect(x, top, 1, G - top, c); rect(x, top, 1, 2, mix(DAY || L === 2 ? P.grass : c, [255, 255, 255], DAY ? 0.35 : 0.1));
      if (bayer(x, top + 3) < 0.5) set(x, top + 2, mix(c, [255, 255, 255], 0.25));
      for (let j = 3; j < 14; j++) if (top + j < G && bayer(x, top + j) < 0.22 * (1 - j / 14)) set(x, top + j, mix(c, P.shade, 0.6));
    }
    if (L === 0) for (let tx = 8, n = 0; tx < W; tx += 19, n++) cherry(tx + Math.round((hash(tx) - 0.5) * 6), arr[Math.min(W - 1, tx)] + 3, 12 + Math.floor(hash(n + 1) * 5));
    if (L === 1) {
      ([[0.074, 22, 13], [0.763, 24, 14], [0.385, 16, 10]] as [number, number, number][]).forEach(([fx, w, h], id) => { const x = Math.round(fx * W); house(x, arr[Math.min(W - 1, x + (w >> 1))] + 5, w, h, id); });
      [6, 50, 78, 164, 186, 236, 256].forEach((tx, i) => { const x = Math.round((tx / 270) * W); cherry(x, arr[Math.min(W - 1, x)] + 4, 18 + Math.floor(hash(i + 3) * 8)); });
    }
  }
  // 9. brume rosée tramée (dense à l'état « réfléchit »)
  for (let y = G - Math.round(55 * k); y < G; y++) for (let x = 0; x < W; x++) {
    const n = 0.5 + 0.5 * Math.sin(x * 0.045 + f * 0.05 + Math.sin(y * 0.12) * 1.6) * Math.sin(x * 0.021 - f * 0.03 + y * 0.05), d = ((y - (G - Math.round(55 * k))) / (55 * k)) * n * (0.35 + 0.35 * q(S.mid)) * (nm === 'reflechit' ? 1.6 : 0.7);
    if (bayer(x, y) < d) bl(x, y, DAY ? [255, 236, 236] : [250, 196, 200], DAY ? 0.3 : 0.35);
  }
  // 10. sol clair : plis, pétales, onde rose à chaque temps
  rect(0, G, W, H - G, P.ground);
  for (let r = 0, y = G + 3; y < H; y += 6, r++) for (let x = 0; x < W; x++) if (bayer(x, y) < 0.5 && Math.sin(x * 0.09 + r * 6) > 0.2) set(x, y, P.shade);
  for (let i = 0; i < 70; i++) if ((Math.floor(f / 4) + i) % 4 !== 0) set(hash(i * 5.3) * W, G + 2 + hash(i * 8.1) * (H - G - 2), i % 5 < 3 ? VPINK : [255, 255, 255]);
  rect(0, G, W, 1, P.grass);
  for (let y = G + 1; y < H; y++) for (let x = 0; x < W; x++) { const d = Math.hypot((x - MX) / 1.6, (y - G) * 1.4), ring = S.bAge * 6; if (Math.abs(d - ring) < 7 && bayer(x, y) < 0.5 * (1 - S.bAge / 26)) bl(x, y, mix(acc, [255, 255, 255], 0.4), 0.5); }
  // 11. premier plan : grands cerisiers sur les bords, rosiers, cadeaux
  cherry(Math.round(W * 0.063), G + 8, 54); cherry(Math.round(W * 0.933), G + 6, 46); cherry(Math.round(W * 0.148), G + 4, 28); cherry(Math.round(W * 0.859), G + 3, 26);
  [MX - 77, MX + 77].forEach((bx, bi2) => {
    for (let yy = -11; yy <= 0; yy++) { const ww = Math.round(9 * (1 - (Math.abs(yy + 6) / 7.7) ** 2 * 0.6)); for (let xx = -ww; xx <= ww; xx++) if ((xx / 9) ** 2 + ((yy + 5.5) / 6.6) ** 2 <= 1.05) set(bx + xx, G + 2 + yy, (xx + yy) % 4 ? P.grass : mix(P.grass, [0, 40, 30], 0.25)); }
    for (let i = 0; i < 8; i++) { const rx = bx + Math.round((hash(i * 2.3 + bi2) * 2 - 1) * 8), ry = G + 2 - 2 - Math.floor(hash(i * 4.1 + bi2) * 8), cc = i % 3 === 2 ? VROSE : VRED; rect(rx, ry, 3, 3, cc); set(rx + 1, ry + 1, mix(cc, [90, 0, 30], 0.5)); set(rx, ry, mix(cc, [255, 255, 255], 0.45)); }
  });
  ([[-65, VRED], [63, VROSE]] as [number, C][]).forEach(([dx, c]) => { const gx = MX + dx; rect(gx, G - 5, 7, 6, c); rect(gx + 3, G - 5, 1, 6, VCREAM); rect(gx, G - 3, 7, 1, VCREAM); heart(gx + 1, G - 12, 1, VGOLD, false); });
  // 12. ballons-cœurs qui montent doucement sur les bords (zones libres)
  ([[5, VRED], [251, VROSE], [8, VGOLD], [254, VRED]] as [number, C][]).forEach(([bx, bc], i) => {
    const by = Math.round(H + 20 - ((f * 0.22 + i * 130) % (H + 60))), sx = bx + Math.round(Math.sin(f / 25 + i) * 3);
    heart(sx, by, 2, bc); rect(sx + 6, by + 12, 1, 14, DAY ? [150, 120, 130] : [235, 200, 210]);
  });
  // 13. guirlande de cœurs en haut (zone toujours visible) : 2 fils, cœurs allumés en chenille sur les temps (≤ 1,5 Hz)
  ([[3, 9, 0], [12, 7, 4]] as [number, number, number][]).forEach(([y0, sag, off], s) => {
    const pt = (x: number) => y0 + Math.round(sag * Math.sin(Math.PI * ((x % 90) / 90)));
    for (let x = 0; x < W; x++) set(x, pt(x), DAY ? [170, 110, 120] : [120, 70, 80]);
    for (let x = off + 2, n = 0; x < W; x += 11, n++) {
      const y = pt(x) + 1, c = [VRED, VGOLD, VPINK, VCREAM][(n + s) % 4], on = (bi + n * 2 + s) % 3 !== 0 || nm === 'victorieux', cc = on ? c : mix(c, [90, 60, 70], 0.6);
      heart(x - 3, y, 1, cc, false);
      if (!DAY && on) for (let dy = -3; dy <= 8; dy++) for (let dx = -5; dx <= 5; dx++) if (Math.hypot(dx, dy - 2) < 4.5 && bayer(x + dx, y + dy) < 0.25) bl(x + dx, y + dy, c, 0.45);
    }
  });
  // 14. pétales (3 couches en parallaxe, vent à l'état « perplexe », atténués derrière les sous-titres) + quelques petits cœurs qui montent
  const storm = nm === 'perplexe', ar = (W * H) / (270 * 480), inBand = (x: number, y: number) => W < H && y > H * 0.5375 && y < H * 0.596 && x > W * 0.2 && x < W * 0.8;
  ([[90, 0.35, VPINK, 1], [60, 0.6, [255, 255, 255], 1], [22, 1.0, VROSE, 2]] as [number, number, C, number][]).forEach(([n0, v, c, size], L) => {
    for (let i = 0, n = Math.round(n0 * ar * (storm ? 1.8 : 1)); i < n; i++) {
      const y = (hash(i * 3.3 + L * 100 + 0.5) * H + f * v * (storm ? 1.6 : 1)) % H, x = (((hash(i * 7.1 + L * 100) * W + Math.sin(f / 30 + i) * 4 + (storm ? f * 0.5 * v : 0)) % W) + W) % W;
      if (inBand(x, y) && hash(i + L * 17) < 0.75) continue;
      set(x, y, c); set(x + 1, y, c); if (size === 2) { set(x, y + 1, c); set(x - 1, y, c); }
    }
  });
  for (let i = 0; i < 7; i++) {
    const y = H - ((f * 0.3 + hash(i * 6.1) * H) % (H - 40)), x = 14 + hash(i * 9.7) * (W - 28) + Math.sin(f / 20 + i) * 5;
    if (inBand(x, y) || (y < 262 && y > 90 && x > 22 && x < 247)) continue;
    heart(x, y, 1, [VRED, VROSE, VPINK][i % 3], false);
  }
  // 15. transition d'état : balayage tramé doux (jamais plein écran) · vignette tramée
  if (lf < 8 && f >= 8) { const cov = [0.5, 0.4, 0.3, 0.22, 0.15, 0.09, 0.04, 0.01][lf]; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < cov) bl(x, y, mix(acc, [255, 255, 255], 0.25), 0.7); }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const r2 = ((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2; if (r2 > 0.8 && bayer(x, y) < (r2 - 0.8) * 1.6) { const o = (y * W + x) * 4, vk = DAY ? 0.93 : 0.7; buf[o] *= vk; buf[o + 1] *= vk; buf[o + 2] *= vk; } }
  ctx.putImageData(new ImageData(buf, W, H), 0, 0);
};

// îlot herbeux (motte, fleurs, cœur topiaire qui pulse, cadeaux, petits cœurs qui montent) et herbe devant la mascotte
const VEARTH: C[][] = [[[160, 108, 104], [130, 82, 84], [100, 62, 66]], [[214, 166, 160], [190, 138, 136], [162, 112, 116]]];
const IslandV: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, cx = MX, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), px: React.JSX.Element[] = [], er = VEARTH[DAY ? 1 : 0], gr = (DAY ? VP.day : VP.night).grass;
  for (let yy = 0; yy < 9; yy++) {                                              // strates de terre, bas déchiqueté
    const w = Math.round(68 - yy * 3.6 + (hash(yy * 3.1) - 0.5) * 3);
    for (let x = -w; x < w; x++) { if (yy > 5 && hash(x * 1.7 + yy) > 1 - (yy - 5) * 0.2) continue; const t = er[x < -w * 0.35 ? 0 : x < w * 0.3 ? 1 : 2];
      px.push(<rect key={`r${yy}-${x}`} x={cx + x} y={g + 6 + yy} width={1} height={1} fill={col(t.map((v) => v * (yy % 3 === 0 ? 0.86 : 1)))} />); }
  }
  [-46, -22, 8, 34, 52].forEach((x, i) => { const len = 3 + Math.floor(hash(i * 4.4) * 3);                       // racines qui pendent
    for (let k = 0; k < len; k++) px.push(<rect key={`t${i}-${k}`} x={cx + x} y={g + 13 + k - (i % 2)} width={1} height={1} fill={col(k === len - 1 ? VPINK : er[0])} />); });
  px.push(<rect key="cry" x={cx + 20} y={g + 9} width={2} height={3} fill={col(mix(VROSE, [255, 255, 255], 0.2 + 0.6 * beat))} />);
  return (
    <g transform={`translate(0 ${bob})`}>
      {px}
      <Ell cx={cx} cy={g - 1} rx={70} ry={8} fill={er[0]} />
      <Ell cx={cx} cy={g - 2} rx={70} ry={8} fill={gr} />
      <Ring cx={cx} cy={g - 2} rx={70} ry={8} fill={mix(gr, [255, 255, 255], 0.35)} />
      <Cyl cx={cx} cy={g - 7} rx={50} ry={6} h={3} side={er} top={mix(gr, [255, 255, 255], 0.25)} ring={mix(VPINK, VGOLD, 0.3 + 0.6 * beat)} />
      <Cyl cx={cx} cy={g - 12} rx={32} ry={4} h={2} side={er} top={mix(gr, [255, 255, 255], 0.3)} ring={mix(VPINK, VGOLD, 0.3 + 0.6 * beat)} />
      {[-58, -44, -30, 34, 48, 60].map((x, i) => <g key={`fl${i}`}><rect x={cx + x} y={g - 4 + (i % 2)} width={2} height={2} fill={col(i % 2 ? VRED : VPINK)} /><rect x={cx + x} y={g - 2 + (i % 2)} width={1} height={2} fill={col(gr)} /></g>)}
      <rect x={cx + 55} y={g - 9} width={1} height={8} fill={col([60, 120, 70])} />                                {/* cœur topiaire */}
      {HEART.map((row, j) => row.split('').map((ch, i) => ch === '1' ? <rect key={`h${j}-${i}`} x={cx + 52 + i * 2 - 6} y={g - 21 + j * 2} width={2} height={2} fill={col(mix(VRED, [255, 255, 255], 0.35 * beat))} /> : null))}
      {[[-58, VRED], [-49, VROSE]].map(([x, c], i) => <g key={`gf${i}`}><rect x={cx + (x as number)} y={g - 6} width={6} height={5} fill={col(c as C)} /><rect x={cx + (x as number) + 2} y={g - 6} width={2} height={5} fill={col(VCREAM)} /><rect x={cx + (x as number)} y={g - 4} width={6} height={1} fill={col(VCREAM)} /></g>)}
      {[0, 1, 2, 3, 4].map((i) => { const t = (f * (0.35 + hash(i) * 0.3) + hash(i + 7) * 90) % 90, a = 1 - t / 90; return a > 0.15 && <rect key={`ff${i}`} x={Math.round(cx - 74 + hash(i + 3) * 148 + Math.sin(t / 7 + i) * 4)} y={Math.round(g - 4 - t * 0.34)} width={2} height={2} fill={col(mix([160, 70, 100], VPINK, a))} />; })}
    </g>
  );
};
const IslandFrontV: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), gr = (DAY ? VP.day : VP.night).grass;
  return (
    <g transform={`translate(0 ${bob})`}>
      {Array.from({length: 23}, (_, i) => { const x = MX - 33 + i * 3, h = 2 + Math.floor(hash(i * 2.3) * 3), sw = Math.round(Math.sin(f / 9 + i)) * (h > 3 ? 1 : 0);
        return <g key={i}><rect x={x} y={g - h + 1} width={1} height={h} fill={col(i % 3 ? mix(gr, [255, 255, 255], 0.2) : gr)} /><rect x={x + sw} y={g - h} width={1} height={1} fill={col(VPINK)} /></g>; })}
      {[-24, -6, 15, 27].map((x, i) => <rect key={i} x={MX + x} y={g - 4} width={2} height={2} fill={col(i % 2 ? mix(VRED, [255, 255, 255], beat * 0.5) : mix(VGOLD, [255, 255, 255], beat * 0.5))} />)}
    </g>
  );
};

// ---------- SAISON « PRINTEMPS ET PÂQUES » : plaine de tulipes en perspective, moulins, cloches, œufs — props.season === 'paques' ----------
// Lieu distinct de Noël (village de montagne) et Saint-Valentin (collines/cerisiers) : une plaine ouverte, sans collines ni chalets.
// Même moteur que drawBg/drawFetes/drawValentin (canvas pixel, tramage Bayer, signaux musicaux). Pas de violet : bleu tendre, vert, jaune, rose, rouge.
const PGOLD: C = [248, 190, 70], PCREAM: C = [255, 248, 232];
const PACC: Record<string, C> = {neutre: [255, 130, 170], perplexe: [255, 150, 60], reflechit: [120, 200, 150], victorieux: [248, 190, 70]};
const PEGGC: C[] = [[255, 214, 102], [255, 150, 186], [140, 206, 250], [140, 228, 184], [255, 255, 255], [255, 176, 120]];
const PTUL: C[] = [[232, 52, 74], [255, 206, 60], [255, 130, 170], [255, 255, 255], [255, 150, 60]];
const PEGG = ['01110', '11111', '11111', '11111', '11111', '01110'], PBELL = ['0011100', '0111110', '0111110', '0111110', '1111111', '1111111', '0001000'];
type PPal = {sky: C[]; far: C; grass: C; path: C; ground: C; shade: C; glow: C; wall: C; roof: C};
const PP: Record<string, PPal> = {
  night: {sky: [[10, 36, 60], [18, 70, 92], [40, 120, 120], [200, 214, 150]], far: [48, 110, 96], grass: [40, 110, 70], path: [52, 130, 80], ground: [150, 196, 160], shade: [96, 146, 116], glow: [255, 230, 150], wall: [176, 164, 140], roof: [150, 56, 52]},
  day: {sky: [[150, 208, 240], [190, 228, 248], [226, 242, 238], [255, 250, 224]], far: [176, 218, 176], grass: [90, 176, 90], path: [124, 192, 94], ground: [240, 250, 226], shade: [200, 230, 186], glow: [255, 244, 190], wall: [255, 248, 232], roof: [214, 76, 66]},
};
const drawPaques = (ctx: CanvasRenderingContext2D, f: number, si: number, lf: number) => {
  const P = DAY ? PP.day : PP.night, S = sig(f, REACT), nm = STATES[si].name, G = GROUND, k = G / 395, buf = new Uint8ClampedArray(W * H * 4);
  const set = (x: number, y: number, c: C) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] = c[0]; buf[o + 1] = c[1]; buf[o + 2] = c[2]; buf[o + 3] = 255; };
  const bl = (x: number, y: number, c: C, a: number) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] += (c[0] - buf[o]) * a; buf[o + 1] += (c[1] - buf[o + 1]) * a; buf[o + 2] += (c[2] - buf[o + 2]) * a; };
  const rect = (x: number, y: number, w: number, h: number, c: C) => { x = Math.round(x); y = Math.round(y); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) set(x + i, y + j, c); };
  const bmp = (pat: string[], x: number, y: number, s: number, c: C, hl = true) => { for (let j = 0; j < pat.length; j++) for (let i = 0; i < pat[j].length; i++) if (pat[j][i] === '1') rect(x + i * s, y + j * s, s, s, c); if (hl) set(x + s, y + s, mix(c, [255, 255, 255], 0.6)); };
  const egg = (x: number, y: number, s: number, n: number) => { const c = PEGGC[((n % 6) + 6) % 6], st = c[0] === 255 && c[1] === 255 ? PEGGC[1] : PEGGC[(((n + 2) % 6) + 6) % 6]; bmp(PEGG, x, y, s, c, false); rect(x, y + 3 * s, 5 * s, Math.max(1, s >> 1), st); set(x + s, y + s, mix(c, [255, 255, 255], 0.6)); };
  const tulip = (x: number, base: number, h: number, c: C, s: number, sway: number) => {
    rect(x + s, base - h, s, h, P.grass); rect(x - 2 * s, base - (h >> 1), 3 * s, s, P.grass); rect(x + 2 * s, base - (h >> 1) - s, 3 * s, s, P.grass);
    const hx = x + sway; rect(hx - s, base - h - 4 * s, 5 * s, 4 * s, c); rect(hx - s, base - h - 5 * s, s, s, c); rect(hx + s, base - h - 5 * s, s, s, c); rect(hx + 3 * s, base - h - 5 * s, s, s, c); rect(hx, base - h - 3 * s, s, s, mix(c, [255, 255, 255], 0.5));
  };
  const chick = (x: number, y: number) => { const c: C = [255, 220, 70], o: C = [255, 150, 60]; rect(x, y + 2, 6, 4, c); rect(x + 4, y, 4, 4, c); set(x + 8, y + 2, o); set(x + 6, y + 1, [40, 30, 30]); set(x + 1, y + 3, [255, 236, 130]); set(x + 1, y + 6, o); set(x + 4, y + 6, o); };
  const butterfly = (x: number, y: number, c: C, up: boolean) => { if (up) { rect(x, y, 2, 2, c); rect(x + 3, y, 2, 2, c); } else { rect(x + 1, y + 1, 1, 2, c); rect(x + 3, y + 1, 1, 2, c); } set(x + 2, y + 1, [60, 40, 40]); };
  const pq = q(S.beat * 0.6 + S.bass * 0.4), bi = Math.floor(f / FPB), acc: C = ACC_OVERRIDE ?? PACC[nm], HZ = G - Math.round(95 * k), VX = W / 2;
  // 1. ciel dithéré + lueur d'horizon qui respire sur les basses
  for (let y = 0; y < H; y++) { const t = Math.min(1, y / HZ) * 3, i = Math.min(2, Math.floor(t)), fr = t - i; for (let x = 0; x < W; x++) set(x, y, bayer(x, y) < fr ? P.sky[i + 1] : P.sky[i]); }
  const gh = Math.round(90 * k);
  for (let y = HZ - gh; y < HZ; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < ((y - (HZ - gh)) / gh) * 0.55) bl(x, y, P.glow, (DAY ? 0.24 : 0.32) + 0.08 * pq);
  // 2. étoiles qui scintillent (nuit) · nuages qui dérivent (jour)
  if (!DAY) for (let i = 0; i < 46; i++) {
    const x = Math.floor(hash(i * 1.7) * W), y = 26 + Math.floor(hash(i * 2.9 + 0.5) * Math.max(10, HZ - 130)), tw = (Math.floor(f / 8) + i) % 6, c: C = tw === 0 ? [255, 255, 255] : i % 3 === 0 ? [255, 246, 214] : [200, 232, 230];
    set(x, y, c); if (tw === 0) { set(x - 1, y, c); set(x + 1, y, c); set(x, y - 1, c); set(x, y + 1, c); }
  } else for (let i = 0; i < 5; i++) {
    const cx = Math.round(((hash(i * 2.7) * (W + 80) + f * 0.05 * (1 + i * 0.35)) % (W + 80)) - 40), cy = 28 + Math.floor(hash(i + 9) * 45), sc = 0.8 + hash(i + 4) * 0.6;
    [[-14, 2, 28], [-22, 5, 44], [-10, 8, 22]].forEach(([ox, oy, w]) => rect(cx + ox * sc, cy + oy, w * sc, 4, [255, 255, 255]));
  }
  // 3. lune / soleil : halo qui pulse sur les basses
  const mx = W > H ? W - 56 : W - 34, my = W > H ? 46 : 74, hr = 24 + Math.round(4 * pq);
  for (let y = -hr; y <= hr; y++) for (let x = -hr; x <= hr; x++) {
    const r = Math.hypot(x, y);
    if (r <= 14) set(mx + x, my + y, DAY ? [255, 238, 150] : [250, 246, 220]);
    else if (r < hr && bayer(mx + x, my + y) < (1 - (r - 14) / (hr - 14)) * (0.3 + 0.12 * pq)) set(mx + x, my + y, mix(P.glow, [255, 255, 255], 0.2));
  }
  // 4. deux cloches dorées qui traversent le ciel en boucle, traînée de petits œufs
  {
    const dx = Math.round((f * 0.8) % (W + 150)) - 90, dy = (W > H ? 28 : 44) + Math.round(Math.sin(f / 18) * 2);
    for (let j = 0; j < 7; j++) { if (j % 2 === 0) { if ((f + j) % 6 < 5) egg(dx - 16 - j * 9, dy + 7, 1, j); } else set(dx - 12 - j * 9, dy + 9, [255, 214, 232]); }
    bmp(PBELL, dx, dy, 2, PGOLD); rect(dx + 6, dy + 14, 2, 2, [200, 130, 40]); bmp(PBELL, dx + 24, dy - 6, 2, [255, 214, 102]); rect(dx + 30, dy + 8, 2, 2, [200, 130, 40]);
  }
  // 5. feux d'artifice en œufs (état « victorieux »), derrière l'horizon
  if (nm === 'victorieux') { const B = f - S.bAge; for (const j of [0, 1]) {
    const n = Math.round(B / FPB) - j, age = S.bAge + j * FPB; if (age > 26) continue;
    const cx = 50 + Math.floor(hash(n * 3.7) * (W - 100)), cy = 70 + Math.floor(hash(n * 9.1) * 100), r = Math.min(1, (age + 2) / 12);
    for (let p = 0; p < 24; p++) { if (age > 16 && (p + age) % 2) continue; const a = (p / 24) * Math.PI * 2, c = PEGGC[(p + n + 60) % 6];
      rect(cx + Math.cos(a) * 18 * r, cy + Math.sin(a) * 18 * r + age * age * 0.012, 2, 2, mix(c, [255, 255, 255], age < 4 ? 0.7 : 0.1)); } } }
  // 6. horizon lointain : bande pâle, peupliers, deux moulins dont les ailes tournent (plus vite avec le vent / la victoire)
  for (let x = 0; x < W; x++) rect(x, HZ - 5 - Math.round(2 * Math.sin(x * 0.09) + 1.5 * Math.sin(x * 0.23)), 1, 8, P.far);
  for (let px = 4; px < W; px += 11) { const x = px + Math.round((hash(px) - 0.5) * 5), h = 10 + Math.floor(hash(px + 1) * 7), c = mix(P.far, P.grass, 0.55);
    for (let yy = 0; yy < h; yy++) { const w = 1 + Math.floor(2 * Math.sin((Math.PI * (yy + 3)) / (h + 6))); rect(x - w, HZ + 1 - 2 - h + yy, 2 * w + 1, 1, yy % 3 ? c : mix(c, [255, 255, 255], 0.15)); } }
  const spin = nm === 'perplexe' ? 3 : nm === 'victorieux' ? 2 : 1;
  const windmill = (x: number, base: number, h: number, ang: number) => {
    for (let yy = 0; yy < h; yy++) { const w = 3 + Math.floor((5 * yy) / h); for (let xx = -w; xx <= w; xx++) { let c: C = xx < w * 0.3 ? P.wall : mix(P.wall, [90, 80, 90], 0.25); if (Math.floor(yy / 3) % 2 === 0 && Math.abs(xx) % 4 === 0) c = mix(c, [150, 110, 90], 0.12); set(x + xx, base - h + yy, c); } }
    for (let r = 0; r < 5; r++) rect(x - 5 + r, base - h - 1 - r, 11 - 2 * r, 1, r % 2 === 0 ? P.roof : mix(P.roof, [60, 20, 20], 0.25));
    rect(x - 1, base - 6, 3, 6, [110, 76, 56]); rect(x - 1, base - h + 8, 3, 3, DAY ? [150, 190, 230] : [255, 226, 130]);
    const hx = x, hy = base - h - 1, L = h * 0.62;
    for (let a4 = 0; a4 < 4; a4++) { const a = ang + (a4 * Math.PI) / 2, ca = Math.cos(a), sa = Math.sin(a);
      for (let t = 0; t <= L; t += 0.7) set(hx + ca * t, hy + sa * t, [120, 86, 60]);
      for (let t = L * 0.3; t < L; t += 1) for (let w = 1; w <= 3; w++) set(hx + ca * t - sa * w, hy + sa * t + ca * w, (Math.floor(t) + w) % 4 ? [255, 252, 240] : [214, 206, 190]); }
    rect(hx - 1, hy - 1, 3, 3, [150, 40, 40]);
  };
  const wh = Math.max(26, Math.round(40 * k));
  windmill(Math.round(W * 0.089), HZ + 1, wh, f * 0.02 * spin); windmill(Math.round(W * 0.911), HZ + 1, Math.round(wh * 0.85), f * 0.02 * spin + 0.7);
  // 7. champ de tulipes en perspective : rangées qui convergent, chemins herbeux, reflet qui voyage et brille sur les temps
  for (let y = HZ; y < G; y++) {
    const dy = y - HZ + 5, ring = Math.floor(Math.log(dy) * 6), ph = y * 0.25 - f * 0.12 * (nm === 'perplexe' ? 2 : 1);
    for (let x = 0; x < W; x++) {
      const a = ((x - VX) / dy) * 3.4, s = Math.floor(a), fr = a - s; let c: C;
      if (fr < 0.1) c = P.path;
      else { const base = PTUL[((s % 5) + 5) % 5]; c = ((((ring + s) % 2) + 2) % 2 === 0 || bayer(x, y) < 0.55) ? base : mix(base, P.grass, 0.3); if (!DAY) c = mix(c, [10, 40, 60], 0.3); if (Math.sin(ph + s * 0.9) > 0.94) c = mix(c, [255, 255, 255], 0.22 + 0.2 * pq); }
      set(x, y, c);
    }
  }
  // 8. brume verte tramée (dense à l'état « réfléchit »)
  for (let y = G - Math.round(45 * k); y < G; y++) for (let x = 0; x < W; x++) {
    const n = 0.5 + 0.5 * Math.sin(x * 0.045 + f * 0.05 + Math.sin(y * 0.12) * 1.6) * Math.sin(x * 0.021 - f * 0.03 + y * 0.05), d = ((y - (G - Math.round(45 * k))) / (45 * k)) * n * (0.3 + 0.3 * q(S.mid)) * (nm === 'reflechit' ? 1.7 : 0.6);
    if (bayer(x, y) < d) bl(x, y, DAY ? [240, 255, 240] : [190, 240, 210], DAY ? 0.3 : 0.35);
  }
  // 9. sol clair : plis, fleurettes, onde à chaque temps
  rect(0, G, W, H - G, P.ground);
  for (let r = 0, y = G + 3; y < H; y += 6, r++) for (let x = 0; x < W; x++) if (bayer(x, y) < 0.5 && Math.sin(x * 0.09 + r * 6) > 0.2) set(x, y, P.shade);
  for (let i = 0; i < 80; i++) if ((Math.floor(f / 4) + i) % 4 !== 0) set(hash(i * 5.3) * W, G + 2 + hash(i * 8.1) * (H - G - 2), i % 5 < 2 ? PTUL[i % 5] : [255, 255, 255]);
  rect(0, G, W, 1, P.grass);
  for (let y = G + 1; y < H; y++) for (let x = 0; x < W; x++) { const d = Math.hypot((x - MX) / 1.6, (y - G) * 1.4), ring = S.bAge * 6; if (Math.abs(d - ring) < 7 && bayer(x, y) < 0.5 * (1 - S.bAge / 26)) bl(x, y, mix(acc, [255, 255, 255], 0.4), 0.5); }
  // 10. premier plan : grandes tulipes qui se balancent, œufs, poussins qui sautillent sur les temps
  [2, 14, 26, 38, 50, 62, 74, 188, 200, 212, 224, 236, 248, 260].forEach((tx, i) => { const x = tx < 135 ? tx : tx + W - 270; tulip(x, G + 5 + (i % 2) * 3, 22 + ((i * 5) % 9), PTUL[i % 5], 2, Math.round(Math.sin(f / 22 + i * 0.8) * 1.2)); });
  [[-61, 0], [61, 3]].forEach(([dx, n]) => egg(MX + dx, G - 4, 2, n));
  [-35, 33].forEach((dx, i) => chick(MX + dx, G + 4 - (S.beat > 0.55 && (bi + i) % 2 === 0 ? 2 : 0)));
  // 11. guirlande d'œufs en haut (zone toujours visible) : 2 fils, œufs allumés en chenille sur les temps (≤ 1,5 Hz)
  ([[3, 9, 0], [12, 7, 4]] as [number, number, number][]).forEach(([y0, sag, off], s) => {
    const pt = (x: number) => y0 + Math.round(sag * Math.sin(Math.PI * ((x % 90) / 90)));
    for (let x = 0; x < W; x++) set(x, pt(x), DAY ? [120, 170, 110] : [80, 120, 80]);
    for (let x = off + 2, n = 0; x < W; x += 11, n++) {
      const y = pt(x) + 1, c = PEGGC[(n + s * 2) % 6], on = (bi + n * 2 + s) % 3 !== 0 || nm === 'victorieux', cc = on ? c : mix(c, [90, 100, 90], 0.6);
      egg(x - 2, y, 1, (n + s * 2) % 6); if (!on) rect(x - 2, y, 5, 6, cc);
      if (!DAY && on) for (let dy = -3; dy <= 8; dy++) for (let dx = -5; dx <= 5; dx++) if (Math.hypot(dx, dy - 2) < 4.5 && bayer(x + dx, y + dy) < 0.25) bl(x + dx, y + dy, c, 0.4);
    }
  });
  // 12. papillons sur les marges libres · pétales (3 couches en parallaxe, vent à l'état « perplexe », atténués derrière les sous-titres)
  ([[8, [255, 170, 60]], [258, [255, 130, 170]], [14, [250, 250, 140]], [252, [140, 206, 250]]] as [number, C][]).forEach(([bx, c], i) => butterfly(bx + Math.round(Math.sin(f / 30 + i * 2) * 3), 120 + i * 28 + Math.round(Math.sin(f / 40 + i) * 12), c, ((f >> 2) + i) % 2 === 0));
  const storm = nm === 'perplexe', ar = (W * H) / (270 * 480), inBand = (x: number, y: number) => W < H && y > H * 0.5375 && y < H * 0.596 && x > W * 0.2 && x < W * 0.8;
  ([[80, 0.35, [255, 214, 232], 1], [50, 0.6, [255, 255, 255], 1], [18, 1.0, [255, 232, 110], 2]] as [number, number, C, number][]).forEach(([n0, v, c, size], L) => {
    for (let i = 0, n = Math.round(n0 * ar * (storm ? 1.8 : 1)); i < n; i++) {
      const y = (hash(i * 3.3 + L * 100 + 0.5) * H + f * v * (storm ? 1.6 : 1)) % H, x = (((hash(i * 7.1 + L * 100) * W + Math.sin(f / 30 + i) * 4 + (storm ? f * 0.5 * v : 0)) % W) + W) % W;
      if (inBand(x, y) && hash(i + L * 17) < 0.75) continue;
      set(x, y, c); set(x + 1, y, c); if (size === 2) { set(x, y + 1, c); set(x - 1, y, c); }
    }
  });
  // 13. transition d'état : balayage tramé doux (jamais plein écran) · vignette tramée
  if (lf < 8 && f >= 8) { const cov = [0.5, 0.4, 0.3, 0.22, 0.15, 0.09, 0.04, 0.01][lf]; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < cov) bl(x, y, mix(acc, [255, 255, 255], 0.25), 0.7); }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const r2 = ((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2; if (r2 > 0.8 && bayer(x, y) < (r2 - 0.8) * 1.6) { const o = (y * W + x) * 4, vk = DAY ? 0.93 : 0.7; buf[o] *= vk; buf[o + 1] *= vk; buf[o + 2] *= vk; } }
  ctx.putImageData(new ImageData(buf, W, H), 0, 0);
};

// îlot herbeux (motte, pâquerettes, panier d'œufs qui brillent sur les temps) et herbe devant la mascotte
const IslandP: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, cx = MX, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), px: React.JSX.Element[] = [], er = VEARTH[DAY ? 1 : 0], gr = (DAY ? PP.day : PP.night).grass;
  for (let yy = 0; yy < 9; yy++) {                                              // strates de terre, bas déchiqueté
    const w = Math.round(68 - yy * 3.6 + (hash(yy * 3.1) - 0.5) * 3);
    for (let x = -w; x < w; x++) { if (yy > 5 && hash(x * 1.7 + yy) > 1 - (yy - 5) * 0.2) continue; const t = er[x < -w * 0.35 ? 0 : x < w * 0.3 ? 1 : 2];
      px.push(<rect key={`r${yy}-${x}`} x={cx + x} y={g + 6 + yy} width={1} height={1} fill={col(t.map((v) => v * (yy % 3 === 0 ? 0.86 : 1)))} />); }
  }
  [-46, -22, 8, 34].forEach((x, i) => { const len = 3 + Math.floor(hash(i * 4.4) * 3);                       // racines qui pendent
    for (let kk = 0; kk < len; kk++) px.push(<rect key={`t${i}-${kk}`} x={cx + x} y={g + 13 + kk - (i % 2)} width={1} height={1} fill={col(kk === len - 1 ? PEGGC[3] : er[0])} />); });
  const eggEl = (key: string, x: number, y: number, c: C) => PEGG.map((row, j) => row.split('').map((ch, i) => ch === '1' ? <rect key={`${key}${j}-${i}`} x={x + i} y={y + j} width={1} height={1} fill={col(j === 3 ? mix(c, [255, 255, 255], 0.35) : c)} /> : null));
  return (
    <g transform={`translate(0 ${bob})`}>
      {px}
      <Ell cx={cx} cy={g - 1} rx={70} ry={8} fill={er[0]} />
      <Ell cx={cx} cy={g - 2} rx={70} ry={8} fill={gr} />
      <Ring cx={cx} cy={g - 2} rx={70} ry={8} fill={mix(gr, [255, 255, 255], 0.35)} />
      <Cyl cx={cx} cy={g - 7} rx={50} ry={6} h={3} side={er} top={mix(gr, [255, 255, 255], 0.25)} ring={mix([255, 214, 232], PGOLD, 0.3 + 0.6 * beat)} />
      <Cyl cx={cx} cy={g - 12} rx={32} ry={4} h={2} side={er} top={mix(gr, [255, 255, 255], 0.3)} ring={mix([255, 214, 232], PGOLD, 0.3 + 0.6 * beat)} />
      {[-58, -44, -30, 34, 48].map((x, i) => <g key={`fl${i}`}><rect x={cx + x} y={g - 4 + (i % 2)} width={2} height={2} fill={col(i % 2 ? [255, 255, 255] : PTUL[1])} /><rect x={cx + x} y={g - 2 + (i % 2)} width={1} height={2} fill={col(gr)} /></g>)}
      <rect x={cx + 46} y={g - 8} width={18} height={8} fill={col([176, 120, 70])} /><rect x={cx + 46} y={g - 8} width={18} height={1} fill={col([210, 160, 100])} />   {/* panier d'œufs */}
      {[0, 1, 2].map((i) => eggEl(`pe${i}`, cx + 47 + i * 6, g - 14, mix(PEGGC[i + 1], [255, 255, 255], 0.4 * beat)))}
      {[47, 50, 53, 56, 59, 62].map((x) => <rect key={`bw${x}`} x={cx + x} y={g - 6} width={1} height={5} fill={col([140, 92, 54])} />)}
      {[0, 1, 2, 3, 4].map((i) => { const t = (f * (0.35 + hash(i) * 0.3) + hash(i + 7) * 90) % 90, a = 1 - t / 90; return a > 0.15 && <rect key={`ff${i}`} x={Math.round(cx - 74 + hash(i + 3) * 148 + Math.sin(t / 7 + i) * 4)} y={Math.round(g - 4 - t * 0.34)} width={2} height={2} fill={col(mix([120, 170, 110], PEGGC[i % 6], a))} />; })}
    </g>
  );
};
const IslandFrontP: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), gr = (DAY ? PP.day : PP.night).grass;
  return (
    <g transform={`translate(0 ${bob})`}>
      {Array.from({length: 23}, (_, i) => { const x = MX - 33 + i * 3, h = 2 + Math.floor(hash(i * 2.3) * 3), sw = Math.round(Math.sin(f / 9 + i)) * (h > 3 ? 1 : 0);
        return <g key={i}><rect x={x} y={g - h + 1} width={1} height={h} fill={col(i % 3 ? mix(gr, [255, 255, 255], 0.2) : gr)} /><rect x={x + sw} y={g - h} width={1} height={1} fill={col([255, 255, 255])} /></g>; })}
      {[-24, -6, 15, 27].map((x, i) => <rect key={i} x={MX + x} y={g - 4} width={2} height={2} fill={col(i % 2 ? mix(PTUL[2], [255, 255, 255], beat * 0.5) : mix(PGOLD, [255, 255, 255], beat * 0.5))} />)}
    </g>
  );
};

// ---------- SAISON « FÊTE DE LA MUSIQUE » : concert sur la plage (mer, tours de scène, palmiers, égaliseur) — props.season === 'musique' ----------
// Lieu distinct des autres thèmes (bord de mer). Même moteur que drawBg/drawFetes/drawValentin/drawPaques. Pas de violet : bleu, turquoise, jaune, corail, rose, vert.
const MLC: C[] = [[80, 220, 230], [255, 214, 80], [255, 120, 100], [255, 140, 190], [120, 220, 140], [255, 160, 60]];
const MACC: Record<string, C> = {neutre: [80, 220, 230], perplexe: [255, 160, 60], reflechit: [120, 220, 140], victorieux: [255, 214, 80]};
const MNOTE = ['000110', '000101', '000100', '000100', '011100', '111100', '011100'];
type MPal = {sky: C[]; glow: C; sea: C[]; sand: C; shade: C};
const MP: Record<string, MPal> = {
  night: {sky: [[8, 28, 60], [14, 64, 104], [30, 120, 140], [255, 170, 110]], glow: [255, 190, 120], sea: [[10, 70, 110], [20, 110, 140], [40, 150, 160]], sand: [176, 162, 124], shade: [130, 120, 96]},
  day: {sky: [[110, 200, 240], [160, 222, 248], [214, 240, 244], [255, 240, 200]], glow: [255, 240, 190], sea: [[40, 170, 210], [80, 200, 226], [140, 226, 236]], sand: [250, 232, 190], shade: [228, 206, 160]},
};
const drawMusique = (ctx: CanvasRenderingContext2D, f: number, si: number, lf: number) => {
  const P = DAY ? MP.day : MP.night, S = sig(f, REACT), nm = STATES[si].name, G = GROUND, k = G / 395, buf = new Uint8ClampedArray(W * H * 4);
  const set = (x: number, y: number, c: C) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] = c[0]; buf[o + 1] = c[1]; buf[o + 2] = c[2]; buf[o + 3] = 255; };
  const bl = (x: number, y: number, c: C, a: number) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] += (c[0] - buf[o]) * a; buf[o + 1] += (c[1] - buf[o + 1]) * a; buf[o + 2] += (c[2] - buf[o + 2]) * a; };
  const rect = (x: number, y: number, w: number, h: number, c: C) => { x = Math.round(x); y = Math.round(y); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) set(x + i, y + j, c); };
  const line = (x0: number, y0: number, x1: number, y1: number, c: C) => { const n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0)) + 1; for (let i = 0; i <= n; i++) set(x0 + ((x1 - x0) * i) / n, y0 + ((y1 - y0) * i) / n, c); };
  const note = (x: number, y: number, c: C, s: number) => { for (let j = 0; j < MNOTE.length; j++) for (let i = 0; i < 6; i++) if (MNOTE[j][i] === '1') rect(x + i * s, y + j * s, s, s, c); };
  const beam = (x0: number, y0: number, ang: number, L: number, wf: number, c: C, a: number) => { const ca = Math.cos(ang), sa = Math.sin(ang);
    for (let t = 0; t < L; t++) { const hw = (t / L) * wf; for (let w = -hw; w <= hw; w++) { const x = x0 + ca * t - sa * w, y = y0 + sa * t + ca * w; if (bayer(Math.round(x), Math.round(y)) < 0.34) bl(x, y, c, a * (1 - (t / L) * 0.6)); } } };
  const pq = q(S.beat * 0.6 + S.bass * 0.4), bi = Math.floor(f / FPB), acc: C = ACC_OVERRIDE ?? MACC[nm], HZ = G - Math.round(95 * k), SEAB = G - Math.round(33 * k);
  // 1. ciel dithéré + lueur d'horizon qui respire sur les basses
  for (let y = 0; y < H; y++) { const t = Math.min(1, y / HZ) * 3, i = Math.min(2, Math.floor(t)), fr = t - i; for (let x = 0; x < W; x++) set(x, y, bayer(x, y) < fr ? P.sky[i + 1] : P.sky[i]); }
  const gh = Math.round(100 * k);
  for (let y = HZ - gh; y < HZ; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < ((y - (HZ - gh)) / gh) * 0.5) bl(x, y, P.glow, (DAY ? 0.24 : 0.32) + 0.08 * pq);
  // 2. étoiles qui scintillent (nuit) · nuages qui dérivent (jour)
  if (!DAY) for (let i = 0; i < 46; i++) {
    const x = Math.floor(hash(i * 1.7) * W), y = 26 + Math.floor(hash(i * 2.9 + 0.5) * Math.max(10, HZ - 146)), tw = (Math.floor(f / 8) + i) % 6, c: C = tw === 0 ? [255, 255, 255] : i % 3 === 0 ? [255, 246, 214] : [200, 232, 230];
    set(x, y, c); if (tw === 0) { set(x - 1, y, c); set(x + 1, y, c); set(x, y - 1, c); set(x, y + 1, c); }
  } else for (let i = 0; i < 5; i++) {
    const cx = Math.round(((hash(i * 2.7) * (W + 80) + f * 0.05 * (1 + i * 0.35)) % (W + 80)) - 40), cy = 28 + Math.floor(hash(i + 9) * 45), sc = 0.8 + hash(i + 4) * 0.6;
    [[-14, 2, 28], [-22, 5, 44], [-10, 8, 22]].forEach(([ox, oy, w]) => rect(cx + ox * sc, cy + oy, w * sc, 4, [255, 255, 255]));
  }
  // 3. lune / soleil : halo qui pulse sur les basses
  const mx = W > H ? W - 56 : W - 34, my = W > H ? 46 : 74, hr = 24 + Math.round(4 * pq);
  for (let y = -hr; y <= hr; y++) for (let x = -hr; x <= hr; x++) {
    const r = Math.hypot(x, y);
    if (r <= 14) set(mx + x, my + y, DAY ? [255, 238, 150] : [250, 246, 220]);
    else if (r < hr && bayer(mx + x, my + y) < (1 - (r - 14) / (hr - 14)) * (0.3 + 0.12 * pq)) set(mx + x, my + y, mix(P.glow, [255, 255, 255], 0.2));
  }
  // 4. feux d'artifice en notes (état « victorieux »), derrière la mer
  if (nm === 'victorieux') { const B = f - S.bAge; for (const j of [0, 1]) {
    const n = Math.round(B / FPB) - j, age = S.bAge + j * FPB; if (age > 26) continue;
    const cx = 50 + Math.floor(hash(n * 3.7) * (W - 100)), cy = 70 + Math.floor(hash(n * 9.1) * 100), r = Math.min(1, (age + 2) / 12);
    for (let p = 0; p < 24; p++) { if (age > 16 && (p + age) % 2) continue; const a = (p / 24) * Math.PI * 2, c = MLC[(p + n + 60) % 6];
      rect(cx + Math.cos(a) * 18 * r, cy + Math.sin(a) * 18 * r + age * age * 0.012, 2, 2, mix(c, [255, 255, 255], age < 4 ? 0.7 : 0.1)); }
    if (age < 14) note(cx - 3, cy - 4 - age * 0.3, MLC[(n + 60) % 6], 1); } }
  // 5. faisceaux des deux tours de scène qui balaient le ciel (plus vifs la nuit, plus rapides à « perplexe »)
  const sw = nm === 'perplexe' ? 2.2 : nm === 'reflechit' ? 0.5 : 1;
  [[9, -1.15, 1], [W - 9, -2.0, -1]].forEach(([sx, a0, dir]) => [0, 1].forEach((kk) => beam(sx, HZ - 40 * k, a0 + kk * 0.28 * dir + Math.sin(f / 45 * sw + kk * 2 + sx) * 0.3, 190 * k + 40, 34, MLC[kk === 0 ? 0 : 1], DAY ? 0.05 : 0.16 + 0.05 * pq)));
  // 6. mer : bandes, vaguelettes qui glissent, reflet du soleil / de la lune qui scintille, voiliers qui dérivent, écume qui respire
  for (let y = HZ; y < SEAB; y++) { const t = (y - HZ) / (SEAB - HZ), cc = P.sea[Math.min(2, Math.floor(t * 3))], ph = Math.floor(f / 6) * (nm === 'perplexe' ? 2 : 1);
    for (let x = 0; x < W; x++) set(x, y, ((x + y * 3 + ph) % 11 < 2 && bayer(x, y) < 0.6) ? mix(cc, [255, 255, 255], 0.22) : cc); }
  for (let y = HZ + 2; y < SEAB - 4; y += 2) { const w = 4 + Math.floor((y - HZ) / 5); for (let x = -w; x <= w; x += 2) if (bayer(mx + x, y) < 0.55 && (Math.floor(f / 6) + y) % 3 !== 0) set(mx + x, y, mix(P.glow, [255, 255, 255], 0.4)); }
  [[48, 18, 0.05], [206, 30, -0.04]].forEach(([bx0, by0, v], i) => {
    const bx = Math.round(((bx0 + f * v + W) % (W + 30)) - 10), by = HZ + Math.round(by0 * k) + Math.round(Math.sin(f / 30 + i * 3) * 1);
    rect(bx - 6, by + 8, 14, 2, [150, 100, 70]); line(bx, by, bx, by + 8, [110, 80, 60]);
    for (let r = 0; r < 8; r++) rect(bx + 1, by + r, (r >> 1) + 1, 1, [255, 255, 255]); for (let r = 0; r < 6; r++) rect(bx - 1 - (r >> 1), by + 2 + r, (r >> 1) + 1, 1, MLC[2]);
  });
  rect(0, SEAB - 2 + Math.round(Math.sin(f / 20) * 1), W, 3, mix([255, 255, 255], P.sea[2], DAY ? 0.1 : 0.3));
  // 7. brume marine tramée (dense à l'état « réfléchit »)
  for (let y = SEAB - Math.round(40 * k); y < SEAB; y++) for (let x = 0; x < W; x++) {
    const n = 0.5 + 0.5 * Math.sin(x * 0.045 + f * 0.05 + Math.sin(y * 0.12) * 1.6) * Math.sin(x * 0.021 - f * 0.03 + y * 0.05), d = ((y - (SEAB - Math.round(40 * k))) / (40 * k)) * n * (0.3 + 0.3 * q(S.mid)) * (nm === 'reflechit' ? 1.7 : 0.5);
    if (bayer(x, y) < d) bl(x, y, DAY ? [240, 250, 255] : [190, 225, 235], DAY ? 0.3 : 0.35);
  }
  // 8. sable : plis, paillettes, onde à chaque temps
  rect(0, SEAB + 1, W, H - SEAB, P.sand);
  for (let r = 0, y = SEAB + 4; y < H; y += 6, r++) for (let x = 0; x < W; x++) if (bayer(x, y) < 0.5 && Math.sin(x * 0.09 + r * 6) > 0.2) set(x, y, P.shade);
  for (let i = 0; i < 60; i++) if ((Math.floor(f / 4) + i) % 4 !== 0) set(hash(i * 5.3) * W, SEAB + 4 + hash(i * 8.1) * (H - SEAB - 4), i % 2 ? [255, 255, 255] : MLC[i % 6]);
  for (let y = G + 1; y < H; y++) for (let x = 0; x < W; x++) { const d = Math.hypot((x - MX) / 1.6, (y - G) * 1.4), ring = S.bAge * 6; if (Math.abs(d - ring) < 7 && bayer(x, y) < 0.5 * (1 - S.bAge / 26)) bl(x, y, mix(acc, [255, 255, 255], 0.4), 0.5); }
  // 9. deux tours de scène (enceintes, projecteurs qui changent de couleur sur les temps ≤ 1,5 Hz)
  [2, W - 18].forEach((tx, ti) => {
    const th = Math.round(62 * k) + 6, ty = HZ - Math.round(50 * k);
    rect(tx, ty, 16, th, DAY ? [120, 126, 146] : [70, 74, 92]); rect(tx - 2, ty - 4, 20, 4, [40, 44, 60]);
    for (let r = 0; r < th - 4; r += 6) line(tx, ty + 2 + r, tx + 15, ty + 8 + r, [150, 156, 176]);
    for (let r = 0; r < 3; r++) { const c = MLC[(bi + r * 2 + ti) % 6]; rect(tx + 3, ty + 10 + r * 14, 10, 10, [20, 22, 30]); rect(tx + 5, ty + 12 + r * 14, 6, 6, mix(c, [30, 30, 40], 0.3 - 0.3 * pq)); }
    rect(tx + 6, ty - 10, 4, 6, [255, 240, 180]);
  });
  // 10. palmiers qui se balancent, parasol
  const palm = (x: number, base: number, h: number, lean: number) => {
    for (let t = 0; t < h; t++) rect(x + Math.round(lean * (t / h) ** 1.6 * 14), base - t, 3, 1, t % 3 ? [150, 100, 70] : [105, 70, 49]);
    const tx = x + Math.round(lean * 14), ty = base - h, g: C = DAY ? [44, 140, 80] : [30, 110, 80], sway = Math.sin(f / 25 + x) * 0.07;
    for (let a = -2.9; a <= -0.2; a += 0.37) for (let t = 1; t < 22; t++) { const px = tx + Math.cos(a + sway) * t, py = ty + Math.sin(a + sway) * t * 0.55 + (t / 21) ** 2 * 12; set(px, py, t % 3 ? g : mix(g, [255, 255, 255], 0.2)); set(px, py + 1, mix(g, [0, 30, 20], 0.25)); }
    for (let kk = 0; kk < 3; kk++) rect(tx - 1 + kk * 2, ty + 2, 2, 2, [120, 80, 50]);
  };
  palm(Math.round(W * 0.111), G + 15, 70, 0.8); palm(Math.round(W * 0.904), G + 13, 62, -0.9); palm(Math.round(W * 0.207), G + 9, 40, 0.6);
  rect(Math.round(W * 0.326), G - 23, 2, 24, [180, 180, 190]);
  for (let r = 0; r < 12; r++) rect(Math.round(W * 0.26) + r, G - 23 - ((12 - r) >> 1) + 6, 40 - 2 * r, 1, MLC[(((r >> 1) % 3) * 2)]);
  // 11. égaliseur coloré en bas : une barre par bande audio (paliers), jamais en fondu
  const nb = Math.ceil(W / 9), maxh = Math.round(40 * Math.min(1, W / 270 + 0.3));
  for (let i = 0; i < nb; i++) {
    const v = Math.min(1, S.bands[Math.min(S.bands.length - 1, Math.floor((i * S.bands.length) / nb))] ?? 0), h = 6 + Math.round(q(v, 10) * (maxh - 6)), c = MLC[i % 6];
    for (let j = 0; j < h; j++) rect(2 + i * 9, H - 2 - j, 7, 1, j === h - 1 ? mix(c, [255, 255, 255], 0.35) : j % 3 ? c : mix(c, [0, 0, 0], 0.15));
  }
  // 12. fanions en haut (zone toujours visible) : 2 fils, fanions qui s'illuminent en chenille sur les temps
  ([[3, 9, 0], [12, 7, 4]] as [number, number, number][]).forEach(([y0, sag, off], s) => {
    const pt = (x: number) => y0 + Math.round(sag * Math.sin(Math.PI * ((x % 90) / 90)));
    for (let x = 0; x < W; x++) set(x, pt(x), DAY ? [120, 110, 100] : [160, 150, 130]);
    for (let x = off + 2, n = 0; x < W; x += 11, n++) { const y = pt(x) + 1, c = MLC[(n + s * 2) % 6], on = (bi + n * 2 + s) % 3 !== 0 || nm === 'victorieux', cc = on ? c : mix(c, [90, 100, 110], 0.5), sh = Math.round(Math.sin(f / 15 + n) * 0.6);
      for (let r = 0; r < 5; r++) rect(x - 2 + (r >> 1) + sh * (r > 2 ? 1 : 0), y + r, 5 - r, 1, cc); }
  });
  // 13. notes de musique qui montent sur les marges (jamais derrière la carte)
  for (let i = 0; i < 7; i++) {
    const y = H - 20 - ((f * 0.45 + i * 70) % (H - 10)), x = [10, 254, 16, 248, 6, 258, 20][i] + Math.sin(f / 18 + i) * 3;
    if (x > 22 && x < W - 23 && W < H) continue; if (y < 20) continue; note(Math.round(x), Math.round(y), MLC[i % 6], 2);
  }
  // 14. confettis (rafale à « perplexe », atténués derrière les sous-titres)
  const storm = nm === 'perplexe', ar = (W * H) / (270 * 480), inBand = (x: number, y: number) => W < H && y > H * 0.5375 && y < H * 0.596 && x > W * 0.2 && x < W * 0.8;
  for (let i = 0, n = Math.round(60 * ar * (storm ? 1.8 : 1)); i < n; i++) {
    const y = (hash(i * 3.3 + 0.5) * H + f * 0.6 * (storm ? 1.6 : 1)) % H, x = (((hash(i * 7.1) * W + Math.sin(f / 30 + i) * 4 + (storm ? f * 0.4 : 0)) % W) + W) % W;
    if (inBand(x, y) && hash(i + 17) < 0.75) continue; set(x, y, MLC[i % 6]); set(x + 1, y, MLC[(i + 2) % 6]);
  }
  // 15. transition d'état : balayage tramé doux (jamais plein écran) · vignette tramée
  if (lf < 8 && f >= 8) { const cov = [0.5, 0.4, 0.3, 0.22, 0.15, 0.09, 0.04, 0.01][lf]; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < cov) bl(x, y, mix(acc, [255, 255, 255], 0.25), 0.7); }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const r2 = ((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2; if (r2 > 0.8 && bayer(x, y) < (r2 - 0.8) * 1.6) { const o = (y * W + x) * 4, vk = DAY ? 0.93 : 0.7; buf[o] *= vk; buf[o + 1] *= vk; buf[o + 2] *= vk; } }
  ctx.putImageData(new ImageData(buf, W, H), 0, 0);
};

// îlot de sable (motte, enceinte dont le haut-parleur pulse, guitare, coquillages) et herbes de plage devant la mascotte
const MSAND: C[][] = [[[160, 140, 104], [134, 116, 86], [108, 94, 70]], [[236, 208, 160], [214, 184, 136], [190, 160, 116]]];
const IslandM: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, cx = MX, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), px: React.JSX.Element[] = [], er = MSAND[DAY ? 1 : 0], top = (DAY ? MP.day : MP.night).sand;
  for (let yy = 0; yy < 9; yy++) {
    const w = Math.round(68 - yy * 3.6 + (hash(yy * 3.1) - 0.5) * 3);
    for (let x = -w; x < w; x++) { if (yy > 5 && hash(x * 1.7 + yy) > 1 - (yy - 5) * 0.2) continue; const t = er[x < -w * 0.35 ? 0 : x < w * 0.3 ? 1 : 2];
      px.push(<rect key={`r${yy}-${x}`} x={cx + x} y={g + 6 + yy} width={1} height={1} fill={col(t.map((v) => v * (yy % 3 === 0 ? 0.86 : 1)))} />); }
  }
  return (
    <g transform={`translate(0 ${bob})`}>
      {px}
      <Ell cx={cx} cy={g - 1} rx={70} ry={8} fill={er[0]} />
      <Ell cx={cx} cy={g - 2} rx={70} ry={8} fill={mix(top, [255, 255, 255], 0.12)} />
      <Ring cx={cx} cy={g - 2} rx={70} ry={8} fill={mix(top, [255, 255, 255], 0.4)} />
      <Cyl cx={cx} cy={g - 7} rx={50} ry={6} h={3} side={er} top={mix(top, [255, 255, 255], 0.2)} ring={mix(MLC[1], MLC[0], 0.5 * (1 - beat))} />
      <Cyl cx={cx} cy={g - 12} rx={32} ry={4} h={2} side={er} top={mix(top, [255, 255, 255], 0.25)} ring={mix(MLC[3], MLC[1], 0.5 * beat)} />
      <rect x={cx + 44} y={g - 18} width={16} height={20} fill={col([40, 44, 56])} /><rect x={cx + 46} y={g - 15} width={12} height={12} fill={col([20, 22, 30])} />   {/* enceinte */}
      <rect x={cx + 50 - Math.round(beat)} y={g - 12 - Math.round(beat)} width={4 + 2 * Math.round(beat)} height={4 + 2 * Math.round(beat)} fill={col(mix(MLC[1], [255, 255, 255], beat * 0.5))} />
      <rect x={cx - 62} y={g - 12} width={5} height={12} fill={col([200, 120, 60])} /><rect x={cx - 63} y={g - 14} width={7} height={3} fill={col([210, 130, 70])} /><rect x={cx - 60} y={g - 24} width={1} height={12} fill={col([120, 80, 50])} />   {/* guitare */}
      {[-40, -28, 20, 30].map((x, i) => <rect key={`sh${i}`} x={cx + x} y={g - 3 + (i % 2)} width={2} height={2} fill={col(i % 2 ? [255, 214, 232] : [255, 255, 255])} />)}
      {[0, 1, 2, 3, 4].map((i) => { const t = (f * (0.35 + hash(i) * 0.3) + hash(i + 7) * 90) % 90, a = 1 - t / 90; return a > 0.15 && <rect key={`nt${i}`} x={Math.round(cx - 74 + hash(i + 3) * 148 + Math.sin(t / 7 + i) * 4)} y={Math.round(g - 4 - t * 0.34)} width={2} height={2} fill={col(mix(er[0], MLC[i % 6], a))} />; })}
    </g>
  );
};
const IslandFrontM: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), gr: C = DAY ? [120, 170, 90] : [70, 120, 80];
  return (
    <g transform={`translate(0 ${bob})`}>
      {Array.from({length: 23}, (_, i) => { const x = MX - 33 + i * 3, h = 2 + Math.floor(hash(i * 2.3) * 3), sw = Math.round(Math.sin(f / 9 + i)) * (h > 3 ? 1 : 0);
        return <g key={i}><rect x={x} y={g - h + 1} width={1} height={h} fill={col(i % 3 ? mix(gr, [255, 255, 255], 0.2) : gr)} /><rect x={x + sw} y={g - h} width={1} height={1} fill={col([255, 255, 255])} /></g>; })}
      {[-24, -6, 15, 27].map((x, i) => <rect key={i} x={MX + x} y={g - 4} width={2} height={2} fill={col(i % 2 ? mix(MLC[3], [255, 255, 255], beat * 0.5) : mix(MLC[1], [255, 255, 255], beat * 0.5))} />)}
    </g>
  );
};

// ---------- SAISON « FÊTE NATIONALE » : pont sur le fleuve (feux d'artifice la nuit, Patrouille de France le jour, bateau-mouche, drapeaux) — props.season === 'nationale' ----------
// Lieu distinct des autres thèmes (quai et pont de ville). Même moteur que drawMusique. Laïque, sans violet : bleu, blanc, rouge, or. Clignotements ≤ 1,5 Hz, jamais plein écran.
const NTRI: C[] = [[0, 60, 170], [255, 255, 255], [232, 52, 52]], NGOLD: C = [248, 196, 70], NFC: C[] = [[232, 52, 52], [248, 196, 70], [255, 255, 255], [70, 140, 255]];
const NACC: Record<string, C> = {neutre: [70, 140, 255], perplexe: [255, 110, 90], reflechit: [170, 210, 255], victorieux: [255, 214, 80]};
const NFIRE: [number, number, number, number][] = [[26, 60, 22, 0], [246, 72, 22, 1], [6, 126, 28, 2], [264, 154, 30, 3], [14, 232, 24, 1], [256, 240, 24, 0]];   // x, y, rayon, couleur (repère Short 270×480) : alternance gauche/droite
type NPal = {sky: C[]; glow: C; wall: C; far: C; roof: C; water: C[]; quay: C; shade: C};
const NP: Record<string, NPal> = {
  night: {sky: [[6, 18, 56], [10, 44, 96], [24, 84, 132], [240, 150, 110]], glow: [255, 190, 130], wall: [120, 128, 150], far: [120, 128, 150], roof: [60, 76, 108], water: [[10, 36, 84], [16, 60, 112]], quay: [120, 126, 142], shade: [86, 92, 110]},
  day: {sky: [[60, 150, 232], [110, 190, 246], [176, 222, 246], [255, 228, 176]], glow: [255, 214, 150], wall: [224, 178, 120], far: [196, 124, 98], roof: [64, 84, 126], water: [[20, 104, 190], [50, 150, 222]], quay: [160, 168, 190], shade: [112, 120, 148]},
};
const drawNationale = (ctx: CanvasRenderingContext2D, f: number, si: number, lf: number) => {
  const P = DAY ? NP.day : NP.night, S = sig(f, REACT), nm = STATES[si].name, G = GROUND, k = G / 395, buf = new Uint8ClampedArray(W * H * 4), WH: C = [255, 255, 255];
  const set = (x: number, y: number, c: C) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] = c[0]; buf[o + 1] = c[1]; buf[o + 2] = c[2]; buf[o + 3] = 255; };
  const bl = (x: number, y: number, c: C, a: number) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] += (c[0] - buf[o]) * a; buf[o + 1] += (c[1] - buf[o + 1]) * a; buf[o + 2] += (c[2] - buf[o + 2]) * a; };
  const rect = (x: number, y: number, w: number, h: number, c: C) => { x = Math.round(x); y = Math.round(y); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) set(x + i, y + j, c); };
  const line = (x0: number, y0: number, x1: number, y1: number, c: C) => { const n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0)) + 1; for (let i = 0; i <= n; i++) set(x0 + ((x1 - x0) * i) / n, y0 + ((y1 - y0) * i) / n, c); };
  const sv = (v: number) => Math.max(1, Math.round(v * k));   // dimensions verticales ramenées au format (Short k≈1, Long k≈0,53)
  const pq = q(S.beat * 0.6 + S.bass * 0.4), bi = Math.floor(f / FPB), acc: C = ACC_OVERRIDE ?? NACC[nm], victo = nm === 'victorieux', storm = nm === 'perplexe';
  const HZ = G - Math.round(95 * k), DY = G - Math.round(73 * k), RB = G - Math.round(3 * k), Q0 = G - sv(7), Q1 = G + 1;
  const flagN = (x: number, y: number, w: number, h: number) => {
    const amp = 0.8 + 0.8 * pq;
    for (let i = 0; i < w; i++) rect(x + i, y + Math.round(Math.sin(f / 7 + i * 0.7 + x) * amp), 1, h, NTRI[Math.min(2, Math.floor((i * 3) / w))]);
    rect(x - 1, y - 1, 1, h + 8, [150, 150, 160]);
  };
  // 1. ciel dithéré + lueur d'horizon qui respire sur les basses
  for (let y = 0; y < H; y++) { const t = Math.min(1, y / HZ) * 3, i = Math.min(2, Math.floor(t)), fr = t - i; for (let x = 0; x < W; x++) set(x, y, bayer(x, y) < fr ? P.sky[i + 1] : P.sky[i]); }
  const gh = Math.round(100 * k);
  for (let y = HZ - gh; y < HZ; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < ((y - (HZ - gh)) / gh) * 0.5) bl(x, y, P.glow, (DAY ? 0.24 : 0.32) + 0.08 * pq);
  // 2. étoiles qui scintillent (nuit) · nuages qui dérivent (jour)
  if (!DAY) for (let i = 0; i < 46; i++) {
    const x = Math.floor(hash(i * 1.7) * W), y = 26 + Math.floor(hash(i * 2.9 + 0.5) * Math.max(10, HZ - 146)), tw = (Math.floor(f / 8) + i) % 6, c: C = tw === 0 ? WH : i % 3 === 0 ? [255, 246, 214] : [200, 224, 240];
    set(x, y, c); if (tw === 0) { set(x - 1, y, c); set(x + 1, y, c); set(x, y - 1, c); set(x, y + 1, c); }
  } else for (let i = 0; i < 5; i++) {
    const cx = Math.round(((hash(i * 2.7) * (W + 80) + f * 0.05 * (1 + i * 0.35)) % (W + 80)) - 40), cy = 28 + Math.floor(hash(i + 9) * 45), sc = 0.8 + hash(i + 4) * 0.6;
    [[-14, 2, 28], [-22, 5, 44], [-10, 8, 22]].forEach(([ox, oy, w]) => rect(cx + ox * sc, cy + oy, w * sc, 4, WH));
  }
  // 3. lune / soleil : halo qui pulse sur les basses
  const mx = W > H ? W - 56 : W - 34, my = W > H ? 46 : 74, hr = 24 + Math.round(4 * pq);
  for (let y = -hr; y <= hr; y++) for (let x = -hr; x <= hr; x++) {
    const r = Math.hypot(x, y);
    if (r <= 14) set(mx + x, my + y, DAY ? [255, 238, 150] : [250, 246, 220]);
    else if (r < hr && bayer(mx + x, my + y) < (1 - (r - 14) / (hr - 14)) * (0.3 + 0.12 * pq)) set(mx + x, my + y, mix(P.glow, WH, 0.2));
  }
  // 4. feux d'artifice sur les marges, lancés par paires (gauche/droite) tous les 2 temps (chaque temps à « victorieux »)
  //    de jour : mêmes explosions avec panaches de fumée qui montent. Fusée qui monte, éclosion, retombée.
  const act: {x: number; y: number; c: C; a: number}[] = [], cyc = FPB * (victo ? 1 : 2), ys = H / 480, rsz = Math.max(0.65, ys);
  for (let j = 3; j >= 0; j--) {
    for (const hf of [0, 1]) {   // deux volées décalées d'un demi-cycle : jusqu'à 4 explosions à l'écran
    const n = Math.floor((f - (hf * cyc) / 2) / cyc) - j, raw = f - (hf * cyc) / 2 - n * cyc; if (n < 0 || raw > (DAY ? 72 : 44)) continue;
    for (const p of [0, 1]) {
      const slot = (((2 * n + p + 3 * hf) % 6) + 6) % 6, [px0, py0, r0, ci] = NFIRE[slot], bx = px0 < 135 ? px0 : W - (270 - px0), by = py0 * ys, r = r0 * rsz * (victo ? 1.15 : 1), c = NFC[ci], age = raw - 10;
      if (age < 0) { const t = (age + 10) / 10, ry = by + (1 - t) * 70 * ys; rect(bx, ry, 1, 3, NGOLD); set(bx, ry + 4, mix(NGOLD, P.sky[0], 0.4)); set(bx, ry + 6, mix(NGOLD, P.sky[0], 0.7)); continue; }
      if (age <= 32) {
        const rr = Math.min(1, (age + 2) / 12);
        for (let i = 0; i < 36; i++) {
          if ((age > 16 && (i + age) % 2) || (age > 24 && (i + age) % 3)) continue;
          const a = (i / 36) * Math.PI * 2, gx = bx + Math.cos(a) * r * rr, gy = by + Math.sin(a) * r * rr + age * age * 0.012;
          rect(gx, gy, 2, 2, mix(c, WH, age < 4 ? 0.7 : i % 2 ? 0 : 0.5));
          if (age < 14) set(bx + Math.cos(a) * r * 0.6 * rr, by + Math.sin(a) * r * 0.6 * rr, mix(c, WH, 0.3));
        }
        act.push({x: bx, y: by, c, a: 1 - age / 32});
      }
      if (DAY && age >= 3 && age < 70) {
        const al = 0.55 * (1 - age / 70);
        for (let i = 0; i < 14; i++) {
          const a = hash(n * 13 + p * 5 + i * 1.7) * Math.PI * 2, rd = r * (0.5 + hash(n * 7 + p * 3 + i) * 0.5) * Math.min(1, age / 12), sx = bx + Math.cos(a) * rd, sy = by + Math.sin(a) * rd - age * 0.04;
          for (let dy = -3; dy <= 3; dy++) for (let dx = -4; dx <= 4; dx++) if (Math.hypot(dx, dy) < 3.6 && bayer(Math.round(sx) + dx, Math.round(sy) + dy) < 0.55) bl(sx + dx, sy + dy, WH, al);
        }
      }
    }
    }
  }
  // 5. Patrouille de France (jour) : trois jets à traînées bleu-blanc-rouge qui traversent le ciel (≈ 10 s toutes les 14 s)
  if (DAY) {
    const PL = 420, t = f % PL;
    if (t < 300) {
      const jx0 = -40 + (t * (W + 120)) / 300;
      ([[0, 52, 0], [-12, 57, 1], [-24, 62, 2]] as [number, number, number][]).forEach(([dx, jy, ti]) => {
        const jx = Math.round(jx0 + dx), tc = NTRI[ti];
        for (let x = Math.max(0, jx - 130); x < jx - 6; x++) if (bayer(x, jy) < Math.min(1, 0.2 + (x - (jx - 130)) / 130)) rect(x, jy, 1, 3, x % 7 ? tc : mix(tc, WH, 0.35));
        rect(jx - 6, jy, 10, 2, [240, 244, 255]); rect(jx + 4, jy, 2, 1, NTRI[2]); rect(jx - 3, jy - 3, 3, 3, [210, 216, 232]); rect(jx - 3, jy + 2, 3, 3, [210, 216, 232]); rect(jx - 7, jy - 2, 2, 2, [240, 244, 255]); set(jx + 1, jy - 1, [60, 120, 200]);
      });
    }
  }
  // 6. rive lointaine (toits, fenêtres qui scintillent) + tour métallique
  const hs = Math.max(k, 0.6);
  for (let x = 0; x < W; x += 9) {
    const h = Math.round((12 + Math.floor(10 * Math.abs(Math.sin(x * 0.7)))) * hs), top = DY - 8 - h;
    rect(x, top, 9, h + 8, mix(P.far, P.sky[3], DAY ? 0.12 : 0.35)); rect(x + 1, top - 3, 7, 3, mix(P.roof, P.sky[3], DAY ? 0.05 : 0.3));
    if (DAY) { rect(x + 2, top + 4, 2, 3, [250, 236, 200]); rect(x + 5, top + 4, 2, 3, [250, 236, 200]); rect(x + 6, top - 6, 1, 3, [90, 80, 80]); }
    else if (hash(x * 3.1) > 0.4 && (Math.floor(f / 40) + x / 9) % 5 !== 0) rect(x + 3, top + 4, 2, 3, [255, 220, 130]);
  }
  { const tx = W - 12, th = Math.round(96 * Math.max(k, 0.7)), tb = DY - 8, tt = tb - th, tcol: C = DAY ? [70, 74, 90] : [30, 40, 60];
    for (let y = tt; y < tb; y++) {
      const t = (y - tt) / th, hw = 1 + Math.floor(11 * t ** 1.5); set(tx - hw, y, tcol); set(tx + hw, y, tcol);
      if ((y - tt) % 9 === 0) { line(tx - hw, y, tx + hw, y, tcol); line(tx - hw, y, tx + hw - 4, y + 9, tcol); if (!DAY && (Math.floor((y - tt) / 9) + Math.floor(f / 20)) % 2 === 0) { bl(tx - hw - 1, y, NGOLD, 0.9); bl(tx + hw + 1, y, NGOLD, 0.9); } }
    }
    for (let i = 0; i < 6; i++) rect(tx - 1, tt - i, 2, 1, tcol);
    if (!DAY && bi % 2 === 0) { rect(tx - 1, tt - 8, 3, 3, NGOLD); } }
  // 7. fleuve : bandes, vaguelettes qui glissent, reflets des feux (nuit), brume à « réfléchit »
  const ph = Math.floor(f / 6) * (storm ? 2 : 1);
  for (let y = DY; y < RB; y++) for (let x = 0; x < W; x++) { const cc = P.water[Math.floor(y / 5) % 2]; set(x, y, ((x + y * 3 + ph) % 11 < 2 && bayer(x, y) < 0.6) ? mix(cc, WH, 0.2) : cc); }
  if (!DAY) for (const b of act) for (let y = DY + 14; y < RB - 2; y += 2) if (bayer(Math.round(b.x), y) < 0.75 && (Math.floor(f / 3) + y) % 3 !== 0) bl(b.x + Math.sin(y * 0.8 + f * 0.2) * 2, y, b.c, 0.5 * b.a);
  if (nm === 'reflechit') for (let y = DY; y < RB; y++) for (let x = 0; x < W; x++) {
    const n = 0.5 + 0.5 * Math.sin(x * 0.045 + f * 0.05 + Math.sin(y * 0.12) * 1.6) * Math.sin(x * 0.021 - f * 0.03 + y * 0.05);
    if (bayer(x, y) < ((y - DY) / (RB - DY)) * n * 0.55) bl(x, y, DAY ? [240, 250, 255] : [190, 215, 235], 0.3);
  }
  // 8. pont : tablier, corps, arches, lampadaires (halo qui respire sur les temps), drapeaux qui flottent
  const wall = P.wall, dk = sv(9), bh = sv(42);
  rect(0, DY, W, dk, mix(wall, WH, DAY ? 0.3 : 0.12)); rect(0, DY + dk, W, bh, wall);
  if (DAY) rect(0, DY + dk - 2, W, 2, mix(wall, [60, 30, 10], 0.45));
  for (let xs = 0; xs < W; xs += 9) rect(xs, DY + sv(11), 1, sv(40), mix(wall, DAY ? [80, 40, 10] : [0, 0, 0], DAY ? 0.14 : 0.06));
  const ah = sv(19), ay0 = DY + sv(33), alim = DY + sv(52);
  for (let ai = 0, cx = 27; cx - 19 < W; ai++, cx = 27 + ai * 54) for (let yy = -ah; yy <= ah; yy++) for (let xx = -19; xx <= 19; xx++) {
    const inside = yy < 0 ? (xx / 19) ** 2 + (yy / ah) ** 2 <= 1 : true; if (inside && ay0 + yy < alim) set(cx + xx, ay0 + yy, yy > -sv(6) ? P.water[0] : mix(P.water[1], P.sky[3], 0.35));
  }
  rect(0, DY + sv(50), W, sv(3), mix(wall, [0, 0, 0], 0.25));
  for (let lx = 14; lx < W; lx += 54) {
    rect(lx, DY - sv(22), 2, sv(22), [60, 64, 78]); rect(lx - 2, DY - sv(26), 6, 4, DAY ? [255, 250, 220] : [255, 236, 160]);
    if (!DAY) for (let dy = -6; dy < 8; dy++) for (let dx = -7; dx < 8; dx++) if (Math.hypot(dx, dy) < 6.5 && bayer(lx + dx, DY - sv(24) + dy) < 0.25) bl(lx + dx, DY - sv(24) + dy, [255, 226, 150], 0.4 + 0.15 * pq);
  }
  for (let fx = 41; fx < W - 12; fx += 108) flagN(fx, DY - sv(36), 11, 7);
  // 9. bateau-mouche qui avance lentement devant le pont (éclairé la nuit, fenêtres qui scintillent), sillage
  { const bx = Math.round(((f * 0.3 + W * 0.55) % (W + 90)) - 50), by = G - sv(23) + Math.round(Math.sin(f / 22));
    for (let i = 0; i < 14; i++) if ((i + Math.floor(f / 5)) % 2 === 0) bl(bx - 3 - i * 2, by + 5 + (i >> 2), WH, 0.55);
    if (!DAY) {
      for (let dy = -16; dy < 10; dy++) for (let dx = -6; dx < 48; dx++) if (Math.hypot((dx - 20) / 1.6, dy + 4) < 14 && bayer(bx + dx, by + dy) < 0.22) bl(bx + dx, by + dy, [255, 220, 130], 0.4);
      rect(bx - 1, by - 1, 42, 8, [20, 30, 56]); rect(bx, by, 40, 6, [248, 250, 255]); rect(bx, by + 4, 40, 2, NTRI[2]); rect(bx + 3, by - 7, 28, 7, [248, 250, 255]); rect(bx + 2, by - 8, 30, 1, [20, 30, 56]);
      for (let i = 0; i < 6; i++) rect(bx + 5 + i * 4, by - 5, 3, 4, (Math.floor(f / 20) + i * 3) % 7 === 0 ? [255, 250, 220] : [255, 232, 130]);
      for (let i = 0; i < 10; i++) set(bx + 1 + i * 4, by - 12 + (Math.abs(i - 5) >> 1), (Math.floor(f / 20) + i) % 3 === 0 ? WH : NGOLD);
    } else {
      rect(bx, by, 40, 6, [250, 250, 255]); rect(bx, by + 4, 40, 2, NTRI[2]); rect(bx + 4, by - 6, 26, 6, [250, 250, 255]);
      for (let i = 0; i < 6; i++) rect(bx + 6 + i * 4, by - 4, 2, 3, [120, 160, 210]);
    }
    rect(bx + 32, by - 10, 2, 4, NTRI[2]); flagN(bx + 34, by - 14, 6, 4); }
  // 10. quai : pierre, joints, rambarde ; platanes qui bruissent
  rect(0, Q0, W, Q1 - Q0, mix(P.quay, [0, 0, 0], 0.15)); rect(0, Q1, W, H - Q1, P.quay);
  for (let r = Q1 + 4, rw = 0; r < H; r += 7, rw++) for (let x0 = (rw % 2) * 7; x0 < W; x0 += 14) rect(x0, r, 13, 1, P.shade);
  for (let rx = 0; rx < W; rx += 6) rect(rx, Q0 - sv(8), 1, sv(8), [50, 54, 66]); rect(0, Q0 - sv(8), W, 1, [50, 54, 66]);
  const platane = (x: number, base: number, h: number) => {
    rect(x, base - (h >> 1), 3, h >> 1, DAY ? [110, 90, 70] : [150, 112, 80]);
    const r = (h >> 1) + 4, cy = base - (h >> 1) - r + 4, g: C = DAY ? [34, 112, 58] : [14, 58, 44];
    for (let yy = -r; yy <= r; yy++) { const sw = Math.round(Math.sin(f / 25 + x) * 0.9 * ((r - yy) / (2 * r)));
      for (let xx = -r - 2; xx <= r + 2; xx++) {
        if ((xx / (r + 2)) ** 2 + (yy / r) ** 2 > 1) continue;
        let c = (xx + yy + 3 * r) % 3 ? g : mix(g, WH, 0.2);
        if (!DAY && ((x < W / 2 && xx > r * 0.35) || (x >= W / 2 && xx < -r * 0.35)) && ((xx + yy) & 1)) c = [84, 172, 112];
        if (yy > r * 0.4 && bayer(xx + x, yy + cy) < 0.4) c = mix(g, [0, 30, 20], 0.35);
        set(x + 1 + xx + sw, cy + yy, c);
      } }
  };
  const tk = Math.max(k, 0.7); platane(10, G + Math.round(22 * k), Math.round(56 * tk)); platane(W - 12, G + Math.round(20 * k), Math.round(50 * tk));
  // 11. fanions tricolores en haut (zone toujours visible) : 2 fils, fanions qui s'illuminent en chenille sur les temps
  ([[3, 9, 0], [12, 7, 4]] as [number, number, number][]).forEach(([y0, sag, off], s) => {
    const pt = (x: number) => y0 + Math.floor(sag * Math.sin(Math.PI * ((x % 90) / 90)));
    for (let x = 0; x < W; x++) set(x, pt(x), DAY ? [120, 110, 100] : [170, 160, 140]);
    for (let x = off + 2, n = 0; x < W; x += 11, n++) { const y = pt(x) + 1, c = NTRI[(n + s) % 3], on = (bi + n * 2 + s) % 3 !== 0 || victo, cc = on ? c : mix(c, [90, 100, 110], 0.5), sh = Math.round(Math.sin(f / 15 + n) * 0.6);
      for (let r = 0; r < 5; r++) rect(x - 2 + (r >> 1) + sh * (r > 2 ? 1 : 0), y + r, 5 - r, 1, cc); }
  });
  // 12. confettis tricolores (rafale à « perplexe », atténués derrière les sous-titres)
  const ar = (W * H) / (270 * 480), inBand = (x: number, y: number) => W < H && y > H * 0.5375 && y < H * 0.596 && x > W * 0.2 && x < W * 0.8;
  for (let i = 0, n = Math.round(70 * ar * (storm ? 1.8 : 1)); i < n; i++) {
    const y = (hash(i * 3.3 + 0.5) * H + f * 0.6 * (storm ? 1.6 : 1)) % H, x = (((hash(i * 7.1) * W + Math.sin(f / 30 + i) * 4 + (storm ? f * 0.4 : 0)) % W) + W) % W;
    if (inBand(x, y) && hash(i + 17) < 0.75) continue; set(x, y, NTRI[i % 3]); set(x + 1, y, WH);
  }
  // 13. transition d'état : balayage tramé doux (jamais plein écran) · vignette tramée
  if (lf < 8 && f >= 8) { const cov = [0.5, 0.4, 0.3, 0.22, 0.15, 0.09, 0.04, 0.01][lf]; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < cov) bl(x, y, mix(acc, WH, 0.25), 0.7); }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const r2 = ((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2; if (r2 > 0.8 && bayer(x, y) < (r2 - 0.8) * 1.6) { const o = (y * W + x) * 4, vk = DAY ? 0.96 : 0.86; buf[o] *= vk; buf[o + 1] *= vk; buf[o + 2] *= vk; } }
  ctx.putImageData(new ImageData(buf, W, H), 0, 0);
};

// îlot de pierre (quai) : drapeau qui flotte, trois ballons tricolores qui se balancent, marches dont l'anneau passe du bleu au rouge sur les temps
const NSTONE: C[][] = [[[96, 102, 120], [80, 86, 102], [62, 68, 84]], [[150, 158, 186], [126, 134, 164], [100, 108, 140]]];
const IslandN: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, cx = MX, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), px: React.JSX.Element[] = [], er = NSTONE[DAY ? 1 : 0], top = (DAY ? NP.day : NP.night).quay;
  for (let yy = 0; yy < 9; yy++) {
    const w = Math.round(68 - yy * 3.6 + (hash(yy * 3.1) - 0.5) * 3);
    for (let x = -w; x < w; x++) { if (yy > 5 && hash(x * 1.7 + yy) > 1 - (yy - 5) * 0.2) continue; const t = er[x < -w * 0.35 ? 0 : x < w * 0.3 ? 1 : 2];
      px.push(<rect key={`r${yy}-${x}`} x={cx + x} y={g + 6 + yy} width={1} height={1} fill={col(t.map((v) => v * (yy % 3 === 0 ? 0.86 : 1)))} />); }
  }
  return (
    <g transform={`translate(0 ${bob})`}>
      {px}
      <Ell cx={cx} cy={g - 1} rx={70} ry={8} fill={er[0]} />
      <Ell cx={cx} cy={g - 2} rx={70} ry={8} fill={mix(top, [255, 255, 255], 0.15)} />
      <Ring cx={cx} cy={g - 2} rx={70} ry={8} fill={mix(top, [255, 255, 255], 0.4)} />
      <Cyl cx={cx} cy={g - 7} rx={50} ry={6} h={3} side={er} top={mix(top, [255, 255, 255], 0.2)} ring={mix(NTRI[0], NTRI[2], beat)} />
      <Cyl cx={cx} cy={g - 12} rx={32} ry={4} h={2} side={er} top={mix(top, [255, 255, 255], 0.25)} ring={mix([255, 255, 255], NGOLD, beat)} />
      <rect x={cx - 62} y={g - 34} width={1} height={34} fill={col([150, 150, 160])} />   {/* mât + drapeau */}
      {Array.from({length: 12}, (_, i) => <rect key={`fl${i}`} x={cx - 61 + i} y={g - 34 + Math.round(Math.sin(f / 7 + i * 0.7) * (0.8 + 0.8 * beat))} width={1} height={8} fill={col(NTRI[Math.min(2, Math.floor(i / 4))])} />)}
      {NTRI.map((c, i) => { const yb = Math.round(Math.sin(f / 12 + i * 2) * 1.5);
        return <g key={`ba${i}`}><rect x={cx + 50 + i * 4} y={g - 20 + i + yb} width={6} height={7} fill={col(c)} /><rect x={cx + 52 + i * 4} y={g - 19 + i + yb} width={1} height={1} fill={col(i === 1 ? [200, 210, 230] : [255, 255, 255])} /><rect x={cx + 53 + i * 4} y={g - 13 + i + yb} width={1} height={6 + (2 - i) - yb} fill={col([160, 160, 170])} /></g>; })}
      {[-40, -28, 20, 30].map((x, i) => <rect key={`sh${i}`} x={cx + x} y={g - 3 + (i % 2)} width={2} height={2} fill={col(i % 2 ? NTRI[2] : [255, 255, 255])} />)}
      {[0, 1, 2, 3, 4].map((i) => { const t = (f * (0.35 + hash(i) * 0.3) + hash(i + 7) * 90) % 90, a = 1 - t / 90; return a > 0.15 && <rect key={`nt${i}`} x={Math.round(cx - 74 + hash(i + 3) * 148 + Math.sin(t / 7 + i) * 4)} y={Math.round(g - 4 - t * 0.34)} width={2} height={2} fill={col(mix(er[0], NTRI[i % 3], a))} />; })}
    </g>
  );
};
const IslandFrontN: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), gr: C = DAY ? [120, 170, 90] : [70, 120, 80];
  return (
    <g transform={`translate(0 ${bob})`}>
      {Array.from({length: 23}, (_, i) => { const x = MX - 33 + i * 3, h = 2 + Math.floor(hash(i * 2.3) * 3), sw = Math.round(Math.sin(f / 9 + i)) * (h > 3 ? 1 : 0);
        return <g key={i}><rect x={x} y={g - h + 1} width={1} height={h} fill={col(i % 3 ? mix(gr, [255, 255, 255], 0.2) : gr)} /><rect x={x + sw} y={g - h} width={1} height={1} fill={col([255, 255, 255])} /></g>; })}
      {[-24, -6, 15, 27].map((x, i) => <rect key={i} x={MX + x} y={g - 4} width={2} height={2} fill={col(mix(NTRI[[0, 1, 2, 0][i]], [255, 255, 255], beat * 0.5))} />)}   {/* bleuets, marguerites, coquelicots */}
    </g>
  );
};

// ---------- SAISON « HALLOWEEN » : forêt d'automne (feuillage orange, lanternes, hibou, chauves-souris, citrouilles) — props.season === 'halloween' ----------
// Lieu distinct des autres thèmes (sous-bois). Même moteur que drawMusique/drawNationale. Sans violet : orange, vert, bleu-vert, crème. Clignotements ≤ 3 Hz, jamais plein écran.
const HWO: C = [255, 140, 30], HWO2: C = [230, 96, 20], HWCR: C = [255, 236, 190], HWBK: C = [24, 20, 24];
const HWL: C[] = [[236, 120, 30], [210, 78, 24], [250, 190, 60], [255, 140, 30]];
const HWACC: Record<string, C> = {neutre: [255, 140, 30], perplexe: [150, 200, 90], reflechit: [90, 200, 190], victorieux: [255, 214, 80]};
type HWPal = {sky: C[]; glow: C; moon: C; hills: C[]; gr: C; gr2: C; leaf: C[]; trunk: C};
const HWP: Record<string, HWPal> = {
  night: {sky: [[6, 26, 46], [10, 54, 74], [22, 92, 100], [244, 140, 66]], glow: [255, 160, 80], moon: [255, 196, 96], hills: [[14, 52, 58], [22, 76, 70], [34, 100, 76]], gr: [36, 78, 60], gr2: [24, 56, 46], leaf: [[30, 70, 60], [20, 52, 52], [150, 70, 24]], trunk: [50, 36, 34]},
  day: {sky: [[96, 176, 226], [150, 206, 238], [232, 226, 190], [255, 214, 140]], glow: [255, 206, 130], moon: [255, 236, 170], hills: [[208, 132, 70], [226, 160, 66], [200, 96, 52]], gr: [150, 150, 60], gr2: [186, 120, 50], leaf: [[236, 120, 30], [210, 78, 24], [250, 170, 50]], trunk: [96, 62, 44]},
};
const drawHalloween = (ctx: CanvasRenderingContext2D, f: number, si: number, lf: number) => {
  const P = DAY ? HWP.day : HWP.night, S = sig(f, REACT), nm = STATES[si].name, G = GROUND, k = G / 395, buf = new Uint8ClampedArray(W * H * 4), WH: C = [255, 255, 255];
  const set = (x: number, y: number, c: C) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] = c[0]; buf[o + 1] = c[1]; buf[o + 2] = c[2]; buf[o + 3] = 255; };
  const bl = (x: number, y: number, c: C, a: number) => { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return; const o = (y * W + x) * 4; buf[o] += (c[0] - buf[o]) * a; buf[o + 1] += (c[1] - buf[o + 1]) * a; buf[o + 2] += (c[2] - buf[o + 2]) * a; };
  const rect = (x: number, y: number, w: number, h: number, c: C) => { x = Math.round(x); y = Math.round(y); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) set(x + i, y + j, c); };
  const sv = (v: number) => Math.max(1, Math.round(v * k));
  const pq = q(S.beat * 0.6 + S.bass * 0.4), bi = Math.floor(f / FPB), acc: C = ACC_OVERRIDE ?? HWACC[nm], victo = nm === 'victorieux', storm = nm === 'perplexe', misty = nm === 'reflechit';
  const HZ = G - Math.round(95 * k), tk = Math.max(k, 0.7);
  const bat = (x: number, y: number, c: C, wing: boolean) => { rect(x - 1, y, 3, 2, c); set(x - 1, y - 1, c); set(x + 1, y - 1, c); for (let i = 1; i <= 4; i++) { const dy = wing ? i : i >> 1; set(x - 1 - i, y - dy, c); set(x + 1 + i, y - dy, c); } };
  const pumpkin = (x: number, y: number, s: number, lit: boolean, fl: number) => {
    const body: C = lit || DAY ? HWO : [200, 100, 24], hh = Math.floor(s * 0.85);
    for (let yy = -hh; yy <= 0; yy++) { const w = Math.floor(s * Math.sqrt(Math.max(0, 1 - (yy / (s * 0.85)) ** 2))); rect(x - w, y + yy, 2 * w, 1, body); for (const kk of [-Math.floor(w * 0.5), 0, Math.floor(w * 0.5)]) set(x + kk, y + yy, HWO2); }
    rect(x - 1, y - hh - 3, 3, 3, [60, 90, 40]);
    if (s >= 5) {
      const ey = y - Math.floor(s * 0.5), ec: C = lit ? mix([255, 232, 110], WH, fl) : [60, 30, 10];
      rect(x - (s >> 1) - 1, ey, 2, 2, ec); rect(x + (s >> 1) - 1, ey, 2, 2, ec); rect(x - (s >> 1), ey + 4, s, 2, ec);
      if (lit) for (let dy = -s; dy < s; dy++) for (let dx = -s - 3; dx <= s + 3; dx++) if (Math.hypot(dx, dy) < s + 3 && bayer(x + dx, ey + dy) < 0.2 + 0.08 * fl) bl(x + dx, ey + dy, [255, 190, 80], 0.35);
    }
  };
  // 1. ciel dithéré + lueur d'horizon qui respire
  for (let y = 0; y < H; y++) { const t = Math.min(1, y / HZ) * 3, i = Math.min(2, Math.floor(t)), fr = t - i; for (let x = 0; x < W; x++) set(x, y, bayer(x, y) < fr ? P.sky[i + 1] : P.sky[i]); }
  const gh = Math.round(100 * k);
  for (let y = HZ - gh; y < HZ; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < ((y - (HZ - gh)) / gh) * 0.5) bl(x, y, P.glow, (DAY ? 0.24 : 0.32) + 0.08 * pq);
  // 2. étoiles (nuit)
  if (!DAY) for (let i = 0; i < 46; i++) {
    const x = Math.floor(hash(i * 1.7) * W), y = 26 + Math.floor(hash(i * 2.9 + 0.5) * Math.max(10, HZ - 146)), tw = (Math.floor(f / 8) + i) % 6, c: C = tw === 0 ? WH : i % 3 === 0 ? [255, 240, 200] : [190, 224, 220];
    set(x, y, c); if (tw === 0) { set(x - 1, y, c); set(x + 1, y, c); set(x, y - 1, c); set(x, y + 1, c); }
  }
  // 3. grande lune orange / soleil : halo qui pulse sur les basses
  const mx = W - 56, my = W > H ? 46 : 86, hr = 26 + Math.round(3 * pq);
  for (let y = -hr; y <= hr; y++) for (let x = -hr; x <= hr; x++) {
    const r = Math.hypot(x, y);
    if (r <= 15) set(mx + x, my + y, P.moon);
    else if (r < hr && bayer(mx + x, my + y) < (1 - (r - 15) / (hr - 15)) * (0.3 + 0.1 * pq)) set(mx + x, my + y, mix(P.glow, WH, 0.15));
  }
  // 4. chauves-souris (nuit) / oiseaux (jour) qui traversent le ciel ; essaim plus rapide à « perplexe »
  for (let i = 0; i < 6; i++) {
    const sp = (0.35 + hash(i + 3) * 0.5) * (storm ? 2.2 : 1), dir = i % 2 ? -1 : 1, x = ((((hash(i * 4.1) * (W + 60) + f * sp * dir) % (W + 60)) + (W + 60)) % (W + 60)) - 30, y = 44 + hash(i + 9) * 110 + Math.sin(f / 14 + i * 2) * 5;
    if (!DAY) bat(Math.round(x), Math.round(y), HWBK, (Math.floor(f / 10) + i) % 2 === 0);
    else if (i < 3) for (let d = -3; d <= 3; d++) set(x + d, y - (Math.abs(d) >> 1) + ((Math.floor(f / 14) + i) % 2 ? 1 : 0), [60, 50, 50]);
  }
  // 5. feux d'artifice orange à « victorieux » (étincelles dans le ciel des marges)
  if (victo) for (const j of [0, 1]) {
    const n = bi - j, age = S.bAge + j * FPB; if (age > 26) continue;
    const bx = [30, W - 30, 22, W - 24][((n % 4) + 4) % 4], by = [66, 90, 150, 176][((n % 4) + 4) % 4] * (H / 480), rr = Math.min(1, (age + 2) / 12);
    for (let i = 0; i < 24; i++) { if (age > 16 && (i + age) % 2) continue; const a = (i / 24) * Math.PI * 2; rect(bx + Math.cos(a) * 18 * rr, by + Math.sin(a) * 18 * rr + age * age * 0.012, 2, 2, mix(HWL[(i + n) % 4], WH, age < 4 ? 0.7 : 0.1)); }
  }
  // 6. collines de forêt lointaines (3 plans) puis sol d'herbe et de feuilles mortes
  [[96, 22], [82, 18], [66, 14]].forEach(([off, amp], lay) => {
    const base = G - sv(off), a = amp * Math.max(k, 0.6);
    for (let x = 0; x < W; x++) { const top = base - Math.floor(a * (0.55 + 0.45 * Math.sin(x * 0.05 + lay * 2) * Math.sin(x * 0.021 + lay))) - ((Math.floor(x / 4) + lay) % 3 === 0 ? 5 : 0); rect(x, top, 1, G - top + 2, P.hills[lay]); }
  });
  const GY = G - sv(45);
  rect(0, GY, W, G + 10 - GY, P.gr);
  for (let y = GY + 2; y < H; y++) for (let x = 0; x < W; x += 2) if (bayer(x, y) < 0.22 && (x + y) % 5 === 0) set(x, y, P.gr2);
  for (let y = G + 1; y < H; y++) rect(0, y, W, 1, Math.floor(y / 3) % 2 ? mix(P.gr, [0, 0, 0], 0.12) : P.gr);
  // 7. grands arbres de marge : feuillage qui ondule, ombre tramée
  [[8, 74], [W - 8, 66]].forEach(([tx, th0]) => {
    const th = Math.round(th0 * tk), r = Math.round(30 * tk), cy = G - th - Math.round(20 * tk);
    rect(tx - 3, G - th, 7, th + 20, P.trunk);
    for (let yy = -r; yy <= r; yy++) { const sw = Math.round(Math.sin(f / 30 + yy * 0.1 + tx) * 1);
      for (let xx = -r - 3; xx <= r + 3; xx++) {
        if ((xx / (r + 3)) ** 2 + (yy / r) ** 2 > 1) continue;
        let c = P.leaf[(((Math.floor(xx / 3) + Math.floor(yy / 3)) % 3) + 3) % 3];
        if (yy > r * 0.35 && bayer(xx + tx, yy + cy) < 0.45) c = mix(c, [20, 30, 20], 0.35);
        set(tx + xx + sw, cy + yy, c);
      } }
  });
  // 8. lanternes suspendues qui se balancent (halo qui respire la nuit)
  [[34, 73], [W - 34, 65]].forEach(([x0, off], i) => {
    const lx = Math.round(x0 + Math.sin(f / 22 + i * 2) * 1.5), ly = G - sv(off);
    rect(lx, ly - sv(16), 1, sv(16), [90, 70, 50]); rect(lx - 2, ly, 5, 6, [255, 210, 90]); rect(lx - 3, ly - 1, 7, 1, [60, 40, 30]);
    if (!DAY) for (let dy = -8; dy < 12; dy++) for (let dx = -8; dx <= 8; dx++) if (Math.hypot(dx, dy) < 8 && bayer(lx + dx, ly + 3 + dy) < 0.22 + 0.08 * pq) bl(lx + dx, ly + 3 + dy, [255, 190, 80], 0.4);
  });
  // 9. hibou sur sa branche (cligne des yeux, yeux grands ouverts à « victorieux »), champignons, citrouilles au sol
  { const ox = W - 48, oy = G - sv(57), closed = f % 130 < 8 && !victo, ey: C = victo ? mix([255, 220, 100], WH, pq) : [255, 220, 100];
    rect(ox, oy, 32, 3, [80, 56, 40]); rect(ox + 12, oy - 12, 8, 12, [150, 110, 70]);
    if (closed) { rect(ox + 13, oy - 10, 2, 1, [60, 40, 30]); rect(ox + 17, oy - 10, 2, 1, [60, 40, 30]); } else { rect(ox + 13, oy - 10, 2, 2, ey); rect(ox + 17, oy - 10, 2, 2, ey); }
    set(ox + 15, oy - 7, HWO); set(ox + 16, oy - 7, HWO); }
  [[120, -1], [150, 3]].forEach(([mxx, dy]) => { const myy = G + dy; rect(mxx - 3, myy - 3, 7, 3, [220, 50, 40]); set(mxx - 1, myy - 3, WH); set(mxx + 2, myy - 2, WH); rect(mxx - 1, myy, 3, 3, HWCR); });
  [[56, -3, 8, 1], [210, -1, 9, 1], [26, 9, 6, 0], [246, 11, 5, 1]].forEach(([px0, dy, s, lit], i) => pumpkin(px0 < 135 ? px0 : W - (270 - px0), G + dy, s, !!lit && !DAY, 0.35 * (0.5 + 0.5 * hash(Math.floor(f / 10) + i)) + (victo ? 0.5 * pq : 0)));
  // 10. brume au ras du sol (nuit ; dense à « réfléchit »), voile léger de jour
  const f0 = G - sv(35);
  for (let y = f0; y < G - 3; y++) for (let x = 0; x < W; x++) {
    const n = 0.5 + 0.5 * Math.sin(x * 0.05 + f * 0.05 + y * 0.2) * Math.sin(x * 0.021 - f * 0.03 + y * 0.05), d = ((y - f0) / sv(32)) * n * (DAY ? 0.15 : 0.4) * (misty ? 1.8 : 1);
    if (bayer(x, y) < d) bl(x, y, DAY ? [255, 240, 210] : [170, 210, 210], 0.3);
  }
  // 11. lucioles (nuit) qui dérivent et clignotent doucement
  if (!DAY) for (let i = 0; i < (misty ? 22 : 14); i++) {
    const x = hash(i * 5.1) * W + Math.sin(f / 40 + i) * 9, y = G - sv(110) + hash(i * 2.3) * sv(95) + Math.cos(f / 33 + i * 2) * 5;
    if ((Math.floor(f / 10) + i) % 4 !== 0) { const c: C = i % 2 ? [190, 255, 170] : [255, 230, 120]; set(x, y, c); if (misty) set(x + 1, y, mix(c, P.gr, 0.5)); }
  }
  // 12. fanions orange / verts / crème, chauves-souris suspendues, chenille lumineuse sur les temps
  const FCO: C[] = [HWO, [40, 120, 90], HWCR, [255, 190, 50]];
  ([[3, 9, 0], [12, 7, 4]] as [number, number, number][]).forEach(([y0, sag, off], s) => {
    const pt = (x: number) => y0 + Math.floor(sag * Math.sin(Math.PI * ((x % 90) / 90)));
    for (let x = 0; x < W; x++) set(x, pt(x), DAY ? [90, 70, 50] : [170, 150, 120]);
    for (let x = off + 2, n = 0; x < W; x += 11, n++) { const y = pt(x) + 1;
      if (Math.floor(x / 11) % 5 === 2) { bat(x, y + 3, HWBK, (bi + n) % 2 === 0); continue; }
      const c = FCO[(n + s) % 4], on = (bi + n * 2 + s) % 3 !== 0 || victo, cc = on ? c : mix(c, [90, 100, 100], 0.5), sh = Math.round(Math.sin(f / 15 + n) * 0.6);
      for (let r = 0; r < 5; r++) rect(x - 2 + (r >> 1) + sh * (r > 2 ? 1 : 0), y + r, 5 - r, 1, cc); }
  });
  // 13. feuilles mortes qui tombent (rafale de vent à « perplexe », atténuées derrière les sous-titres)
  const ar = (W * H) / (270 * 480), inBand = (x: number, y: number) => W < H && y > H * 0.5375 && y < H * 0.596 && x > W * 0.2 && x < W * 0.8;
  for (let i = 0, n = Math.round(46 * ar * (storm ? 2 : 1)); i < n; i++) {
    const y = (hash(i * 3.3 + 0.5) * H + f * (0.45 + hash(i) * 0.4) * (storm ? 1.8 : 1)) % H, x = (((hash(i * 7.1) * W + Math.sin(f / 25 + i) * 6 + (storm ? f * 0.9 : 0)) % W) + W) % W;
    if (inBand(x, y) && hash(i + 17) < 0.75) continue; const c = HWL[i % 4]; set(x, y, c); set(x + 1, y, c); if (i % 3 === 0) set(x + 1, y + 1, mix(c, [60, 30, 10], 0.3));
  }
  // 14. transition d'état : balayage tramé doux (jamais plein écran) · vignette tramée
  if (lf < 8 && f >= 8) { const cov = [0.5, 0.4, 0.3, 0.22, 0.15, 0.09, 0.04, 0.01][lf]; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (bayer(x, y) < cov) bl(x, y, mix(acc, WH, 0.25), 0.7); }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const r2 = ((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2; if (r2 > 0.8 && bayer(x, y) < (r2 - 0.8) * 1.6) { const o = (y * W + x) * 4, vk = DAY ? 0.95 : 0.8; buf[o] *= vk; buf[o + 1] *= vk; buf[o + 2] *= vk; } }
  ctx.putImageData(new ImageData(buf, W, H), 0, 0);
};

// îlot de terre et d'herbe d'automne : grosse citrouille dont le visage pulse sur les temps, lanterne sur piquet, petites citrouilles, champignons, étincelles orange
const HWEARTH: C[][] = [[[70, 52, 40], [54, 40, 34], [40, 30, 28]], [[176, 124, 72], [148, 100, 58], [120, 80, 48]]];
const IslandH: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, cx = MX, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), px: React.JSX.Element[] = [], er = HWEARTH[DAY ? 1 : 0], top: C = DAY ? [198, 178, 80] : [88, 128, 86];
  for (let yy = 0; yy < 9; yy++) {
    const w = Math.round(68 - yy * 3.6 + (hash(yy * 3.1) - 0.5) * 3);
    for (let x = -w; x < w; x++) { if (yy > 5 && hash(x * 1.7 + yy) > 1 - (yy - 5) * 0.2) continue; const t = er[x < -w * 0.35 ? 0 : x < w * 0.3 ? 1 : 2];
      px.push(<rect key={`r${yy}-${x}`} x={cx + x} y={g + 6 + yy} width={1} height={1} fill={col(t.map((v) => v * (yy % 3 === 0 ? 0.86 : 1)))} />); }
  }
  const pcx = cx + 46, glow: C = DAY ? [90, 40, 10] : mix([255, 214, 100], [255, 255, 255], beat * 0.6);
  return (
    <g transform={`translate(0 ${bob})`}>
      {px}
      <Ell cx={cx} cy={g - 1} rx={70} ry={8} fill={er[0]} />
      <Ell cx={cx} cy={g - 2} rx={70} ry={8} fill={mix(top, [255, 255, 255], 0.1)} />
      <Ring cx={cx} cy={g - 2} rx={70} ry={8} fill={mix(top, [255, 255, 255], 0.35)} />
      <Cyl cx={cx} cy={g - 7} rx={50} ry={6} h={3} side={er} top={mix(top, [255, 255, 255], 0.1)} ring={mix(HWO, [255, 214, 100], beat)} />
      <Cyl cx={cx} cy={g - 12} rx={32} ry={4} h={2} side={er} top={mix(top, [255, 255, 255], 0.15)} ring={mix([60, 140, 90], HWO, beat)} />
      {Array.from({length: 14}, (_, yy) => { const w = Math.round(9 * Math.sqrt(Math.max(0, 1 - ((yy - 7) / 7) ** 2)));
        return <g key={`pk${yy}`}><rect x={pcx - w} y={g - 17 + yy} width={2 * w} height={1} fill={col(yy % 2 ? HWO : mix(HWO, HWO2, 0.3))} /><rect x={pcx - Math.floor(w / 2)} y={g - 17 + yy} width={1} height={1} fill={col(HWO2)} /><rect x={pcx + Math.floor(w / 2)} y={g - 17 + yy} width={1} height={1} fill={col(HWO2)} /></g>; })}
      <rect x={pcx - 1} y={g - 20} width={3} height={3} fill={col([60, 90, 40])} />
      <rect x={pcx - 5} y={g - 13} width={3} height={3} fill={col(glow)} /><rect x={pcx + 2} y={g - 13} width={3} height={3} fill={col(glow)} /><rect x={pcx - 4} y={g - 8} width={8} height={2} fill={col(glow)} />
      <rect x={cx - 62} y={g - 30} width={1} height={30} fill={col([90, 70, 50])} />
      <rect x={cx - 64} y={g - 36 + Math.round(Math.sin(f / 18) * 1)} width={5} height={6} fill={col([255, 210, 90])} /><rect x={cx - 65} y={g - 37 + Math.round(Math.sin(f / 18) * 1)} width={7} height={1} fill={col([60, 40, 30])} />
      {[[-46, 6], [-34, 4]].map(([x, s], i) => Array.from({length: s}, (_, yy) => { const w = Math.round(s * Math.sqrt(Math.max(0, 1 - ((yy - s / 2) / (s / 2)) ** 2))); return <rect key={`sp${i}-${yy}`} x={cx + x - w} y={g - s + yy + 1} width={2 * w} height={1} fill={col(HWO)} />; }))}
      {[-24, 12].map((x, i) => <g key={`mu${i}`}><rect x={cx + x - 3} y={g - 6} width={7} height={3} fill={col([220, 50, 40])} /><rect x={cx + x - 1} y={g - 6} width={1} height={1} fill={col([255, 255, 255])} /><rect x={cx + x - 1} y={g - 3} width={3} height={3} fill={col(HWCR)} /></g>)}
      {[0, 1, 2, 3, 4].map((i) => { const t = (f * (0.35 + hash(i) * 0.3) + hash(i + 7) * 90) % 90, a = 1 - t / 90; return a > 0.15 && <rect key={`nt${i}`} x={Math.round(cx - 74 + hash(i + 3) * 148 + Math.sin(t / 7 + i) * 4)} y={Math.round(g - 4 - t * 0.34)} width={2} height={2} fill={col(mix(er[0], HWL[i % 4], a))} />; })}
    </g>
  );
};
const IslandFrontH: React.FC<{f: number; S: ReturnType<typeof sig>}> = ({f, S}) => {
  const g = GROUND, bob = Math.round(Math.sin(f / 15) * 1.2), beat = q(S.beat, 4), gr: C = DAY ? [150, 150, 60] : [50, 100, 70];
  return (
    <g transform={`translate(0 ${bob})`}>
      {Array.from({length: 23}, (_, i) => { const x = MX - 33 + i * 3, h = 2 + Math.floor(hash(i * 2.3) * 3), sw = Math.round(Math.sin(f / 9 + i)) * (h > 3 ? 1 : 0);
        return <g key={i}><rect x={x} y={g - h + 1} width={1} height={h} fill={col(i % 3 ? mix(gr, [255, 255, 255], 0.2) : gr)} /><rect x={x + sw} y={g - h} width={1} height={1} fill={col(mix(HWL[i % 4], [255, 255, 255], 0.2))} /></g>; })}
      {[-24, -6, 15, 27].map((x, i) => <rect key={i} x={MX + x} y={g - 4} width={2} height={2} fill={col(mix(HWL[i % 4], [255, 255, 255], beat * 0.5))} />)}
    </g>
  );
};

export const Retro: React.FC<RetroProps> = (props) => {
  W = props.w ?? 270; H = props.h ?? 480; MX = props.mx ?? 135;
  DAY = props.theme === 'day'; FETES = props.season === 'fetes'; VAL = props.season === 'valentin'; PAQ = props.season === 'paques'; MUS = props.season === 'musique'; NAT = props.season === 'nationale'; HAL = props.season === 'halloween'; REACT = props.react ?? 0.6; ACC_OVERRIDE = (props.accent as C | undefined) ?? null;
  FT = props.features; GROUND = props.ground; FPB = FT.framesPerBeat; STATE_LEN = Math.round(FPB * 8); GLYPH_MIN_Y = props.glyphMinY;
  const f = useCurrentFrame(), sch = props.states;
  let ki = 0; sch.forEach((e, i) => { if (f >= e.f0) ki = i; });
  const si = Math.max(0, STATES.findIndex((x) => x.name === sch[ki].name)), lf = f - sch[ki].f0, SL = (sch[ki + 1] ? sch[ki + 1].f0 : FT.frames) - sch[ki].f0;
  const cv = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => { (FETES ? drawFetes : VAL ? drawValentin : PAQ ? drawPaques : MUS ? drawMusique : NAT ? drawNationale : HAL ? drawHalloween : drawBg)(cv.current!.getContext('2d')!, f, si, lf); });
  if (props.bgOnly) return <AbsoluteFill style={{background: '#000'}}><div style={{position: 'absolute', left: 0, top: 0, width: W, height: H, transformOrigin: '0 0', transform: 'scale(4)'}}><canvas ref={cv} width={W} height={H} style={{position: 'absolute', width: W, height: H, imageRendering: 'pixelated'}} /></div></AbsoluteFill>;
  const mh = props.mascotH / 4, s = spriteState(si, lf, f, SL), st = STATES[si], S = sig(f), sw = Math.round((62 - Math.round(-s.dy * 0.7)) * mh / 164), headY = GROUND - mh + s.dy;
  const shake = s.k >= 8 && s.k <= 9 ? ((f % 2) ? 1 : -1) : 0;
  const sz = props.sizes[`${s.name}-${s.pose}-${s.v}`], acc = FETES ? (ACC_OVERRIDE ?? FACC[st.name]) : VAL ? (ACC_OVERRIDE ?? VACC[st.name]) : PAQ ? (ACC_OVERRIDE ?? PACC[st.name]) : MUS ? (ACC_OVERRIDE ?? MACC[st.name]) : NAT ? (ACC_OVERRIDE ?? NACC[st.name]) : HAL ? (ACC_OVERRIDE ?? HWACC[st.name]) : st.accent, rimA = 0.3 + 0.55 * S.beat;
  return (
    <AbsoluteFill style={{background: '#000'}}>
     <div style={{position: 'absolute', left: 0, top: 0, width: W, height: H, transformOrigin: '0 0', transform: `scale(4) translateX(${shake}px)`}}>
      <canvas ref={cv} width={W} height={H} style={{position: 'absolute', width: W, height: H, imageRendering: 'pixelated'}} />
      <svg width={W} height={H} style={{position: 'absolute'}} shapeRendering="crispEdges">
        {FETES ? <IslandF f={f} S={S} /> : VAL ? <IslandV f={f} S={S} /> : PAQ ? <IslandP f={f} S={S} /> : MUS ? <IslandM f={f} S={S} /> : NAT ? <IslandN f={f} S={S} /> : HAL ? <IslandH f={f} S={S} /> : <Island f={f} S={S} />}
        {[0, 1, 2, 3, 4].map((r) => { const w = Math.round(sw * [0.55, 0.85, 1, 0.85, 0.55][r]); return <rect key={r} x={Math.round(MX - w / 2)} y={GROUND - 2 + r} width={w} height={1} fill={FETES || VAL || PAQ || MUS || NAT || HAL ? '#3a1620' : '#2a1f52'} opacity={0.75} />; })}
        {s.k >= 8 && s.k < 12 && [-1, 1].map((d) => { const j = s.k - 8; return <rect key={d} x={MX + d * (16 + j * 5) - 2} y={GROUND - 5 - j} width={4 - (j > 1 ? 1 : 0)} height={3} fill={FETES || VAL || PAQ || MUS || NAT || HAL ? '#d8c8cc' : '#8a84a8'} />; })}
        {st.name === 'perplexe' && s.tp >= 27 && <Glyph g="?" x={MX + (Math.floor((s.tp - 27) / 24) % 2 ? -44 : 30)} y={headY - 6 - (Math.floor(f / 8) % 2)} s={2} c="#ffd76a" />}
        {st.name === 'reflechit' && s.tp >= 27 && [0, 1, 2].map((i) => i <= Math.floor(((s.tp - 27) % 48) / 12) ? <rect key={i} x={MX + 28 + i * 7} y={headY + 6 - i * 2} width={3} height={3} fill={FETES || VAL || PAQ || MUS || NAT || HAL ? '#ffe9c0' : '#cfc9ff'} /> : null)}
        {st.name === 'neutre' && s.tp >= 27 && [0, 1, 2, 3].map((i) => {
          const age = ((s.tp - 27) + i * 12) % 48; if (age > 42 && age % 4 < 2) return null;
          return <Glyph key={i} g={i === 3 ? 'h' : 'n'} x={MX + (i % 2 ? -44 : 36) + Math.round(Math.sin(age / 6 + i) * 4)} y={GROUND - 22 - Math.floor(age / 2) * 2} s={2} c={i % 2 ? '#ff7aa8' : '#ffd76a'} />;
        })}
        {st.name === 'neutre' && s.tp >= 6 && s.tp < 30 && [0, 1, 2, 3, 4, 5].map((i) => { const a = i * 1.047, rr = (s.tp - 6) * 3.2; return Math.floor((s.tp + i) / 3) % 2 ? <Glyph key={i} g="+" x={Math.round(MX + Math.cos(a) * rr) - 2} y={Math.round(GROUND - 42 + Math.sin(a) * rr) - 2} s={1} c="#fff2b0" /> : null; })}
        {st.name === 'victorieux' && Array.from({length: 34}, (_, i) => {
          const t = Math.max(0, lf - 10), y = (hash(i) * 240 + Math.floor(t / 2) * (2 + hash(i + 9) * 3)) % 300 - 20, x = hash(i + 3) * W + Math.round(Math.sin(t / 9 + i) * 3);
          return t > 0 ? <rect key={i} x={Math.round(x)} y={Math.round(y)} width={2} height={hash(i + 5) > 0.5 ? 3 : 2} fill={(FETES ? ['#ffd76a', '#e63a4a', '#3ea86a', '#ffffff'] : VAL ? ['#ffd76a', '#e63a4a', '#f06e96', '#ffffff'] : PAQ ? ['#ffd76a', '#ff96ba', '#8ccefa', '#ffffff'] : MUS ? ['#50dce6', '#ffd650', '#ff7864', '#ff8cbe'] : NAT ? ['#0a3caa', '#ffffff', '#e83434', '#f8c446'] : HAL ? ['#ec7820', '#d24e18', '#fabe3c', '#ff8c1e'] : ['#ffd76a', '#ff7aa8', '#7ad0ff', '#ffffff'])[i % 4]} /> : null;
        })}
        {st.name === 'victorieux' && [[-44, 8], [46, -2], [-34, 44], [40, 36]].map(([ox, oy], i) => Math.floor((f + i * 7) / 6) % 2 ? <Glyph key={i} g="+" x={MX + ox} y={headY + oy} s={2} c="#ffd76a" /> : null)}
      </svg>
      <Img src={staticFile(`${props.spriteDir}/${s.name}-${s.pose}-${s.v}.png`)}
        style={{position: 'absolute', left: MX, bottom: H - GROUND + 1 - s.dy, width: sz[0] / 4, height: sz[1] / 4, transform: `translateX(calc(-50% + ${s.dx}px))`, imageRendering: 'pixelated',
          clipPath: f < 12 ? `inset(${100 - Math.min(100, (Math.floor(f / 2) + 1) * 17)}% 0 0 0)` : undefined,   // apparition par paliers
          filter: `drop-shadow(0.5px 0 0 rgba(${acc.join(',')},${rimA})) drop-shadow(-0.5px 0 0 rgba(${acc.join(',')},${rimA})) brightness(${1 + 0.1 * q(S.beat, 3)})`}} />
      <svg width={W} height={H} style={{position: 'absolute'}} shapeRendering="crispEdges">{FETES ? <IslandFrontF f={f} S={S} /> : VAL ? <IslandFrontV f={f} S={S} /> : PAQ ? <IslandFrontP f={f} S={S} /> : MUS ? <IslandFrontM f={f} S={S} /> : NAT ? <IslandFrontN f={f} S={S} /> : HAL ? <IslandFrontH f={f} S={S} /> : <IslandFront f={f} S={S} />}</svg>
     </div>
    </AbsoluteFill>
  );
};
