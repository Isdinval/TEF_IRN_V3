import React, {useLayoutEffect, useRef} from 'react';
import {AbsoluteFill, Img, staticFile, useCurrentFrame} from 'remotion';

// Fond « ville de nuit » en pixel art + mascotte animée par sprites, calés sur la musique.
// Logique en unités de 4 px : Short = canvas 270×480 (→ 1080×1920), Long = 480×270 (→ 1920×1080), choisi par les props w/h. Tout vient des props (pipeline/retro.py) : rien de statique.
type C = number[];
type Feat = {frames: number; framesPerBeat: number; bands: number[][]; bass: number[]; mid: number[]; high: number[]; beatAge: number[]; barAge: number[]; barIdx: number[]};
export type RetroProps = {features: Feat; states: {f0: number; name: string}[]; sizes: Record<string, number[]>; spriteDir: string; ground: number; mascotH: number; glyphMinY: number; w?: number; h?: number; mx?: number; theme?: string; react?: number; bgOnly?: boolean; accent?: number[]};

let FT: Feat = null as unknown as Feat;
export let W = 270, H = 480, MX = 135;   // taille du canvas logique et x de la mascotte (props)
let GROUND = 395, FPB = 19.5, STATE_LEN = 156, GLYPH_MIN_Y = 290;
let DAY = false, REACT = 0.6, ACC_OVERRIDE: C | null = null;   // thème jour · réactivité du FOND à la musique (calmée pour la lecture) · accent imposé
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

export const Retro: React.FC<RetroProps> = (props) => {
  W = props.w ?? 270; H = props.h ?? 480; MX = props.mx ?? 135;
  DAY = props.theme === 'day'; REACT = props.react ?? 0.6; ACC_OVERRIDE = (props.accent as C | undefined) ?? null;
  FT = props.features; GROUND = props.ground; FPB = FT.framesPerBeat; STATE_LEN = Math.round(FPB * 8); GLYPH_MIN_Y = props.glyphMinY;
  const f = useCurrentFrame(), sch = props.states;
  let ki = 0; sch.forEach((e, i) => { if (f >= e.f0) ki = i; });
  const si = Math.max(0, STATES.findIndex((x) => x.name === sch[ki].name)), lf = f - sch[ki].f0, SL = (sch[ki + 1] ? sch[ki + 1].f0 : FT.frames) - sch[ki].f0;
  const cv = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => { drawBg(cv.current!.getContext('2d')!, f, si, lf); });
  if (props.bgOnly) return <AbsoluteFill style={{background: '#000'}}><div style={{position: 'absolute', left: 0, top: 0, width: W, height: H, transformOrigin: '0 0', transform: 'scale(4)'}}><canvas ref={cv} width={W} height={H} style={{position: 'absolute', width: W, height: H, imageRendering: 'pixelated'}} /></div></AbsoluteFill>;
  const mh = props.mascotH / 4, s = spriteState(si, lf, f, SL), st = STATES[si], S = sig(f), sw = Math.round((62 - Math.round(-s.dy * 0.7)) * mh / 164), headY = GROUND - mh + s.dy;
  const shake = s.k >= 8 && s.k <= 9 ? ((f % 2) ? 1 : -1) : 0;
  const sz = props.sizes[`${s.name}-${s.pose}-${s.v}`], acc = st.accent, rimA = 0.3 + 0.55 * S.beat;
  return (
    <AbsoluteFill style={{background: '#000'}}>
     <div style={{position: 'absolute', left: 0, top: 0, width: W, height: H, transformOrigin: '0 0', transform: `scale(4) translateX(${shake}px)`}}>
      <canvas ref={cv} width={W} height={H} style={{position: 'absolute', width: W, height: H, imageRendering: 'pixelated'}} />
      <svg width={W} height={H} style={{position: 'absolute'}} shapeRendering="crispEdges">
        <Island f={f} S={S} />
        {[0, 1, 2, 3, 4].map((r) => { const w = Math.round(sw * [0.55, 0.85, 1, 0.85, 0.55][r]); return <rect key={r} x={Math.round(MX - w / 2)} y={GROUND - 2 + r} width={w} height={1} fill="#2a1f52" opacity={0.75} />; })}
        {s.k >= 8 && s.k < 12 && [-1, 1].map((d) => { const j = s.k - 8; return <rect key={d} x={MX + d * (16 + j * 5) - 2} y={GROUND - 5 - j} width={4 - (j > 1 ? 1 : 0)} height={3} fill="#8a84a8" />; })}
        {st.name === 'perplexe' && s.tp >= 27 && <Glyph g="?" x={MX + (Math.floor((s.tp - 27) / 24) % 2 ? -44 : 30)} y={headY - 6 - (Math.floor(f / 8) % 2)} s={2} c="#ffd76a" />}
        {st.name === 'reflechit' && s.tp >= 27 && [0, 1, 2].map((i) => i <= Math.floor(((s.tp - 27) % 48) / 12) ? <rect key={i} x={MX + 28 + i * 7} y={headY + 6 - i * 2} width={3} height={3} fill="#cfc9ff" /> : null)}
        {st.name === 'neutre' && s.tp >= 27 && [0, 1, 2, 3].map((i) => {
          const age = ((s.tp - 27) + i * 12) % 48; if (age > 42 && age % 4 < 2) return null;
          return <Glyph key={i} g={i === 3 ? 'h' : 'n'} x={MX + (i % 2 ? -44 : 36) + Math.round(Math.sin(age / 6 + i) * 4)} y={GROUND - 22 - Math.floor(age / 2) * 2} s={2} c={i % 2 ? '#ff7aa8' : '#ffd76a'} />;
        })}
        {st.name === 'neutre' && s.tp >= 6 && s.tp < 30 && [0, 1, 2, 3, 4, 5].map((i) => { const a = i * 1.047, rr = (s.tp - 6) * 3.2; return Math.floor((s.tp + i) / 3) % 2 ? <Glyph key={i} g="+" x={Math.round(MX + Math.cos(a) * rr) - 2} y={Math.round(GROUND - 42 + Math.sin(a) * rr) - 2} s={1} c="#fff2b0" /> : null; })}
        {st.name === 'victorieux' && Array.from({length: 34}, (_, i) => {
          const t = Math.max(0, lf - 10), y = (hash(i) * 240 + Math.floor(t / 2) * (2 + hash(i + 9) * 3)) % 300 - 20, x = hash(i + 3) * W + Math.round(Math.sin(t / 9 + i) * 3);
          return t > 0 ? <rect key={i} x={Math.round(x)} y={Math.round(y)} width={2} height={hash(i + 5) > 0.5 ? 3 : 2} fill={['#ffd76a', '#ff7aa8', '#7ad0ff', '#ffffff'][i % 4]} /> : null;
        })}
        {st.name === 'victorieux' && [[-44, 8], [46, -2], [-34, 44], [40, 36]].map(([ox, oy], i) => Math.floor((f + i * 7) / 6) % 2 ? <Glyph key={i} g="+" x={MX + ox} y={headY + oy} s={2} c="#ffd76a" /> : null)}
      </svg>
      <Img src={staticFile(`${props.spriteDir}/${s.name}-${s.pose}-${s.v}.png`)}
        style={{position: 'absolute', left: MX, bottom: H - GROUND + 1 - s.dy, width: sz[0] / 4, height: sz[1] / 4, transform: `translateX(calc(-50% + ${s.dx}px))`, imageRendering: 'pixelated',
          clipPath: f < 12 ? `inset(${100 - Math.min(100, (Math.floor(f / 2) + 1) * 17)}% 0 0 0)` : undefined,   // apparition par paliers
          filter: `drop-shadow(0.5px 0 0 rgba(${acc.join(',')},${rimA})) drop-shadow(-0.5px 0 0 rgba(${acc.join(',')},${rimA})) brightness(${1 + 0.1 * q(S.beat, 3)})`}} />
      <svg width={W} height={H} style={{position: 'absolute'}} shapeRendering="crispEdges"><IslandFront f={f} S={S} /></svg>
     </div>
    </AbsoluteFill>
  );
};
