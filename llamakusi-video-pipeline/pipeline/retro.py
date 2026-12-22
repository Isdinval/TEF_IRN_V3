"""Fond « ville de nuit » en pixel art + mascotte animée par sprites, calés sur la MUSIQUE (pas sur la voix).

Un seul rendu Remotion (dossier `retro/`) produit le fond ET la mascotte ; le pipeline dessine ensuite cartes,
sous-titres, badge et CTA par-dessus (assemble.render). Étapes, toutes mises en cache :
  1. sprites   : poses de assets/mascot/ → petits sprites pixel art (palette commune, contour, variantes squash/respiration/flash)
  2. musique   : tempo, temps, 1er temps de mesure, énergie par bande (librosa, une fois par morceau)
  3. états     : un état de mascotte par bloc du script (heureux → neutre, via config.MASCOT_MOOD)
  4. rendu     : `npx remotion render` (ProRes) puis ffmpeg → build/<id>/retro_bg.mp4
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from . import config
from .audio import run

RETRO_DIR = config.ROOT / "retro"
CACHE_DIR = config.BUILD_DIR / "_retro"
OUTLINE = (18, 14, 28)
NCOLORS = 160
N_BANDS = 16
LONG_RAISE = 60        # Long : l'îlot remonte de 60 px pour que sa base reste au-dessus du CTA (cta_cy 960)


# --- 1. sprites ---------------------------------------------------------------------------------
def _load_pose(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    a = np.array(im)
    a[..., 3] = (np.clip((a[..., 3].astype(float) - 110) / 80, 0, 1) * 255).astype(np.uint8)   # retire le halo cuit dans l'image
    im = Image.fromarray(a)
    return im.crop(im.getchannel("A").point(lambda v: 255 if v > 140 else 0).getbbox())


def build_sprites(src_dir: Path, dst: Path, rows: int, ncolors: int = NCOLORS) -> dict[str, list[int]]:
    """`{mood}_{n}_transparent.webp` → `dst/{mood}-{n}-{variante}.png` (n normal · i respiration · c écrasée · s étirée ·
    w silhouette blanche). Hauteur = `rows` pixels, affichés 1:1 (le sprite fait la hauteur de la mascotte à l'écran).
    Écrasement/étirement = suppression/duplication de LIGNES de pixels (jamais de ré-échantillonnage : reste net)."""
    files = sorted(src_dir.glob("*_transparent.webp"))
    if not files:
        raise FileNotFoundError(f"aucune pose dans {src_dir} → `python cli.py fetch-assets`")
    dst.mkdir(parents=True, exist_ok=True)
    cr, idl = round(rows * 0.042), max(1, round(rows * 0.0105))
    base: dict[str, np.ndarray] = {}
    for f in files:
        mood, n = f.name.split("_")[:2]
        im = _load_pose(f)
        im = im.convert("RGBa").resize((round(im.width * rows / im.height), rows), Image.LANCZOS).convert("RGBA")
        a = np.array(im)
        a[..., 3] = np.where(a[..., 3] > 128, 255, 0)
        base[f"{mood}-{n}"] = a
    px = np.unique(np.concatenate([a[a[..., 3] > 0][:, :3] for a in base.values()]).reshape(-1, 3), axis=0)
    side = int(np.ceil(np.sqrt(len(px))))
    tile = np.zeros((side * side, 3), np.uint8)
    tile[:len(px)] = px
    pal = Image.fromarray(tile.reshape(side, side, 3)).quantize(colors=ncolors, method=Image.FASTOCTREE, dither=Image.NONE)

    def finish(a: np.ndarray) -> np.ndarray:
        mask = a[..., 3] > 0
        quant = np.array(Image.fromarray(a[..., :3]).quantize(palette=pal, dither=Image.NONE).convert("RGB"))
        m = np.pad(mask, 1)
        ring = (m[:-2, 1:-1] | m[2:, 1:-1] | m[1:-1, :-2] | m[1:-1, 2:]) & ~mask             # contour 1 px
        out = np.zeros((*a.shape[:2], 4), np.uint8)
        out[..., :3], out[..., 3] = quant, np.where(mask, 255, 0)
        out[ring] = (*OUTLINE, 255)
        return np.pad(out, ((1, 1), (1, 1), (0, 0)))

    def squash(a: np.ndarray, d: int) -> np.ndarray:
        r = int(a.shape[0] * 0.60)
        return np.concatenate([a[:r - d], a[r:]], 0) if d > 0 else np.concatenate([a[:r], np.repeat(a[r:r + 1], -d, 0), a[r:]], 0)

    sizes: dict[str, list[int]] = {}
    for name, a in base.items():
        for k, v in {"n": finish(a), "i": finish(squash(a, idl)), "c": finish(squash(a, cr)),
                     "s": finish(squash(a, -cr)), "w": finish(squash(a, cr))}.items():
            if k == "w":
                v = v.copy()
                v[v[..., 3] > 0, :3] = 255
            Image.fromarray(v).save(dst / f"{name}-{k}.png")
            sizes[f"{name}-{k}"] = [v.shape[1], v.shape[0]]
    (dst / "sizes.json").write_text(json.dumps(sizes), encoding="utf-8")
    return sizes


def ensure_sprites() -> tuple[Path, dict[str, list[int]]]:
    """Sprites à la hauteur de la mascotte du profil actif ; régénérés seulement si les poses ou la hauteur changent."""
    rows = config.LAYOUT["mascot_h"]
    dst = RETRO_DIR / "public" / "sprites" / f"h{rows}"
    sig = hashlib.sha1(f"{rows}|{NCOLORS}|".encode() + b"".join(
        f"{p.name}{p.stat().st_size}".encode() for p in sorted(config.MASCOT_DIR.glob("*_transparent.webp")))).hexdigest()
    marker = dst / ".sig"
    if not (marker.exists() and marker.read_text() == sig and (dst / "sizes.json").exists()):
        if dst.exists():
            shutil.rmtree(dst)
        print(f"[retro] sprites pixel art ({rows} px)…")
        build_sprites(config.MASCOT_DIR, dst, rows)
        marker.write_text(sig)
    return dst, json.loads((dst / "sizes.json").read_text())


# --- 2. musique ---------------------------------------------------------------------------------
def analyze_music(music: Path, fps: int) -> dict:
    """Analyse du morceau ENTIER (mis en cache). Nécessite librosa (`pip install -r retro/requirements.txt`)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{music.resolve()}|{music.stat().st_size}|{music.stat().st_mtime_ns}|{fps}|v1".encode()).hexdigest()[:16]
    cache = CACHE_DIR / f"music_{key}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    try:
        import librosa
    except ImportError as e:
        raise RuntimeError("--retro : l'analyse de la musique demande librosa → pip install -r retro/requirements.txt") from e
    print(f"[retro] analyse de la musique ({music.name})…")
    sr = 22050
    wav = CACHE_DIR / f"_{key}.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(music), "-ac", "1", "-ar", str(sr), str(wav)])
    y, _ = librosa.load(str(wav), sr=sr)
    wav.unlink(missing_ok=True)
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
    beats = np.asarray(beats)
    if len(beats) < 8:
        raise RuntimeError("--retro : aucun tempo détecté dans ce morceau")
    ibi = float(np.median(np.diff(beats)))
    spec = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    tl_ = librosa.frames_to_time(np.arange(spec.shape[1]), sr=sr, hop_length=512)
    low = spec[(freqs > 30) & (freqs < 150)].sum(0)                                    # 1er temps de mesure = phase au grave maximal
    lv = np.interp(beats, tl_, low)
    ph = int(np.argmax([lv[k::4].mean() for k in range(4)]))
    downs = beats[ph::4]
    edges = np.geomspace(40, 9000, N_BANDS + 1)
    power = spec ** 2
    db = 10 * np.log10(np.stack([power[(freqs >= edges[i]) & (freqs < edges[i + 1])].mean(0) for i in range(N_BANDS)]) + 1e-10)
    lo, hi = np.percentile(db, 5, axis=1, keepdims=True), np.percentile(db, 99, axis=1, keepdims=True)
    norm = np.clip((db - lo) / (hi - lo), 0, 1)
    n = int(len(y) / sr * fps)
    t = np.arange(n) / fps
    bands = np.stack([np.interp(t, tl_, norm[i]) for i in range(N_BANDS)], 1)
    env = np.zeros_like(bands)                                                          # attaque immédiate, retombée rapide
    for i in range(n):
        env[i] = np.maximum(bands[i], env[i - 1] * 0.86 if i else 0)

    def age(times: np.ndarray) -> list[int]:
        out = []
        for tt in t:
            prev = times[times <= tt + 1 / (2 * fps)]
            out.append(min(99, int(round((tt - prev[-1]) * fps))) if len(prev) else 99)
        return out

    bar = (np.searchsorted(downs, t + 1 / (2 * fps), side="right")).tolist()
    feat = {"fps": fps, "frames": n, "framesPerBeat": ibi * fps, "bpm": float(np.atleast_1d(tempo)[0]),
            "bands": np.round(env, 2).tolist(), "bass": np.round(env[:, 0:4].mean(1), 2).tolist(),
            "mid": np.round(env[:, 4:11].mean(1), 2).tolist(), "high": np.round(env[:, 11:16].mean(1), 2).tolist(),
            "beatAge": age(beats), "barAge": age(downs), "barIdx": bar}
    cache.write_text(json.dumps(feat))
    return feat


def tile_features(feat: dict, n: int) -> dict:
    """Le pipeline relit la musique en boucle (`-stream_loop`) : on répète les mesures du morceau jusqu'à `n` images.
    `barIdx` est ramené à 1..8 (les étoiles filantes tombent aux mesures 3 et 7)."""
    idx = np.arange(n) % feat["frames"]
    pick = lambda k: [feat[k][i] for i in idx]
    out = {k: pick(k) for k in ("bands", "bass", "mid", "high", "beatAge", "barAge")}
    out["barIdx"] = [(feat["barIdx"][i] - 1) % 8 + 1 for i in idx]
    out.update(frames=n, framesPerBeat=feat["framesPerBeat"])
    return out


# --- 3. états -----------------------------------------------------------------------------------
def states_from_timeline(tl: dict, fps: int | None = None) -> list[dict]:
    """Un état par bloc du script : {f0 = image de début, name = neutre|perplexe|reflechit|victorieux}."""
    fps = fps or config.FPS
    return [{"f0": round(b["start"] * fps), "name": config.MASCOT_MOOD[b["mascot"]]} for b in tl["blocks"]]


# --- 4. rendu -----------------------------------------------------------------------------------
def _npx() -> str:
    npx = shutil.which("npx")
    if not npx:
        raise RuntimeError("--retro : Node.js introuvable (https://nodejs.org) → puis `cd retro && npm install`")
    if not (RETRO_DIR / "node_modules").exists():
        raise RuntimeError("--retro : dépendances manquantes → `cd retro && npm install`")
    return npx


def render(build_dir: Path, tl: dict, music: Path, theme: str = "night", log=print) -> Path:
    """Retourne `build_dir/retro_bg.mp4` (1080×1920 en Short, 1920×1080 en Long ; durée de la vidéo) : fond + mascotte, sans cartes ni sous-titres.
    `theme` : « night » (quiz) ou « day » (piliers de config.RETRO_DAY_PILLARS)."""
    npx = _npx()
    land = config.ACTIVE_PROFILE == "long"
    fps, total = config.FPS, tl["duration"]
    n = round(total * fps)
    feat = tile_features(analyze_music(music, fps), n)
    sprite_dir, sizes = ensure_sprites()
    lay = config.LAYOUT
    props = {"features": feat, "states": states_from_timeline(tl, fps), "sizes": sizes,
             "spriteDir": f"sprites/{sprite_dir.name}", "ground": (lay["mascot_bottom"] - (LONG_RAISE if land else 0)) // 4,
             "mascotH": lay["mascot_h"], "glyphMinY": 0 if land else (lay["subs_cy"] + 60) // 4,
             "w": 480 if land else 270, "h": 270 if land else 480, "mx": lay["mascot_cx"] // 4,
             "theme": theme, "season": config.retro_season(), "react": config.RETRO_REACT}
    code = "".join((RETRO_DIR / "src" / f).read_text(encoding="utf-8") for f in ("Retro.tsx", "Root.tsx"))
    sig = hashlib.sha1((json.dumps(props, sort_keys=True) + code).encode()).hexdigest()
    out, marker = build_dir / "retro_bg.mp4", build_dir / "retro_bg.sig"
    if out.exists() and marker.exists() and marker.read_text() == sig:
        log("[retro] fond en cache")
        return out
    props_file, master = build_dir / "retro_props.json", build_dir / "retro_master.mov"
    props_file.write_text(json.dumps(props), encoding="utf-8")
    log(f"[retro] rendu Remotion ({total:.0f} s, ~2 min pour 25 s)…")
    codec = ["--codec=h264", "--crf=6"] if land else ["--codec=prores", "--prores-profile=hq"]   # Long : h264 direct (un ProRes de plusieurs minutes pèse des dizaines de Go)
    cmd = [npx, "remotion", "render", "src/index.ts", "Retro", str((out if land else master).resolve()), *codec,
           f"--props={props_file.resolve()}", "--log=error"]
    if browser := os.environ.get("RETRO_BROWSER"):
        cmd.append(f"--browser-executable={browser}")
    proc = subprocess.run(cmd, cwd=RETRO_DIR, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"rendu Remotion échoué :\n{(proc.stdout + proc.stderr)[-1500:]}")
    if not land:
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(master), "-c:v", "libx264", "-crf", "6", "-preset", "veryfast",
             "-pix_fmt", "yuv420p", "-r", str(fps), str(out)])
        master.unlink(missing_ok=True)
    marker.write_text(sig)
    return out


# --- miniatures ---------------------------------------------------------------------------------
def thumb_background(script_id: str, w: int, h: int, theme: str = "night") -> Image.Image:
    """Fond seul (ville de nuit ou de jour comme la vidéo, accent or) pour les miniatures : une image d'un 1er temps de mesure du morceau, choisie
    d'après l'id du script (≈ 8 variantes), rendue une fois puis mise en cache. Portrait = tel quel ; paysage (Long) =
    rendu natif 480×270 (→ 1920×1080) puis réduit à la taille de la miniature ; Short en paysage = bande centrée sur l'horizon."""
    import zlib
    npx = _npx()
    music = config.find_music()
    if music:
        feat = analyze_music(music, config.FPS)
        downs = [i for i in range(60, feat["frames"]) if feat["barAge"][i] == 0]
        i = downs[zlib.crc32(script_id.encode("utf-8")) % min(8, len(downs))] if downs else 0
        one = {k: [feat[k][i]] for k in ("bands", "bass", "mid", "high", "beatAge", "barAge")}
    else:
        one = {"bands": [[0.5] * N_BANDS], "bass": [0.5], "mid": [0.4], "high": [0.3], "beatAge": [0], "barAge": [0]}
    one.update(frames=1, framesPerBeat=19.5, barIdx=[3])
    land = w > h
    ground = 210 if land else 385
    props = {"features": one, "states": [{"f0": 0, "name": "neutre"}], "sizes": {}, "spriteDir": "", "ground": ground, "mascotH": 0,
             "glyphMinY": 0, "theme": theme, "season": config.retro_season(), "react": 1.0, "bgOnly": True, "accent": [224, 185, 85],
             "w": 480 if land else 270, "h": 270 if land else 480, "mx": 390 if land else 135}
    code = (RETRO_DIR / "src" / "Retro.tsx").read_text(encoding="utf-8")
    key = hashlib.sha1((json.dumps(props, sort_keys=True) + code).encode()).hexdigest()[:16]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    png = CACHE_DIR / f"thumb_{key}.png"
    if not png.exists():
        pf = CACHE_DIR / f"thumb_{key}.json"
        pf.write_text(json.dumps(props), encoding="utf-8")
        cmd = [npx, "remotion", "still", "src/index.ts", "Retro", str(png.resolve()), "--frame=0", f"--props={pf.resolve()}", "--log=error"]
        if browser := os.environ.get("RETRO_BROWSER"):
            cmd.append(f"--browser-executable={browser}")
        proc = subprocess.run(cmd, cwd=RETRO_DIR, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"fond de miniature (Remotion) échoué :\n{(proc.stdout + proc.stderr)[-1500:]}")
    base = Image.open(png).convert("RGB")
    if land:
        return base.resize((w, h), Image.LANCZOS) if (w, h) != base.size else base
    if (w, h) != base.size:
        ch = round(base.width * h / w)
        top = max(0, min(base.height - ch, ground * 4 + 100 - ch))
        base = base.crop((0, top, base.width, top + ch)).resize((w, h), Image.NEAREST)
    return base


def cover_scene(season: str, mood: str = "perplexe") -> Image.Image:
    """Image fixe 1920×1080 « jour » : ville/décor de saison, îlot et mascotte à droite (couverture d'article LinkedIn)."""
    npx = _npx()
    rows = 540                                                     # hauteur de la mascotte en px
    sprite_dir = RETRO_DIR / "public" / "sprites" / f"h{rows}"
    if not (sprite_dir / "sizes.json").exists():
        build_sprites(config.MASCOT_DIR, sprite_dir, rows)
    n = 24                                                         # image 20 : mascotte entièrement apparue, avant les bulles
    one = {"bands": [[0.5] * N_BANDS] * n, "bass": [0.5] * n, "mid": [0.4] * n, "high": [0.3] * n,
           "beatAge": [9] * n, "barAge": [9] * n, "barIdx": [3] * n, "frames": n, "framesPerBeat": 19.5}
    props = {"features": one, "states": [{"f0": 0, "name": mood}], "sizes": json.loads((sprite_dir / "sizes.json").read_text()),
             "spriteDir": f"sprites/{sprite_dir.name}", "ground": 185, "mascotH": rows, "glyphMinY": 0, "theme": "day",
             "season": season, "react": 1.0, "w": 480, "h": 270, "mx": 385}
    code = (RETRO_DIR / "src" / "Retro.tsx").read_text(encoding="utf-8")
    key = hashlib.sha1((json.dumps(props, sort_keys=True) + code).encode()).hexdigest()[:16]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    png = CACHE_DIR / f"cover_{key}.png"
    if not png.exists():
        pf = CACHE_DIR / f"cover_{key}.json"
        pf.write_text(json.dumps(props), encoding="utf-8")
        cmd = [npx, "remotion", "still", "src/index.ts", "Retro", str(png.resolve()), "--frame=20", f"--props={pf.resolve()}", "--log=error"]
        if browser := os.environ.get("RETRO_BROWSER"):
            cmd.append(f"--browser-executable={browser}")
        proc = subprocess.run(cmd, cwd=RETRO_DIR, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"décor de couverture (Remotion) échoué :\n{(proc.stdout + proc.stderr)[-1500:]}")
    return Image.open(png).convert("RGB")
