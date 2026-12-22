"""Carrousel LinkedIn (style « Affiche ») : HTML/SVG → PDF 1080×1350 par Chrome ou Edge en mode headless (aucune dépendance Python).
Décor et couleurs suivent la saison des vidéos (config.SEASONS). La mascotte a sa propre zone : elle ne peut rien masquer."""
from __future__ import annotations

import base64
import html
import math
import os
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from . import config, retro
from .publish import PublishError

BROWSERS = ("chrome", "msedge", "chromium", "google-chrome",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")


def flake(x,y,r,c,o=1):
    arms=''.join(f'<g transform="rotate({a})"><path d="M0 0V{-r}M0 {-r*.55}l{-r*.25} {-r*.22}M0 {-r*.55}l{r*.25} {-r*.22}"/></g>' for a in range(0,360,60))
    return f'<g transform="translate({x},{y})" stroke="{c}" stroke-width="{max(2,r/9)}" stroke-linecap="round" fill="none" opacity="{o}">{arms}</g>'
def bauble(x,l,r,c):
    return f'<line x1="{x}" y1="0" x2="{x}" y2="{l}" stroke="#8C6A10" stroke-width="3"/><rect x="{x-11}" y="{l-4}" width="22" height="18" rx="3" fill="#C9A24A"/><circle cx="{x}" cy="{l+r+10}" r="{r}" fill="{c}"/><path d="M{x-r*.6} {l+r}q{r*.1} {-r*.5} {r*.6} {-r*.55}" stroke="#fff" stroke-width="7" fill="none" opacity=".6" stroke-linecap="round"/>'

def svg(body): return f'<svg class="bg" viewBox="0 0 1080 1350">{body}</svg>'


def star(x,y,r,c,o,n=5):
    pts=' '.join(f'{x+(r if k%2==0 else r*.42)*math.sin(math.pi*k/n)},{y-(r if k%2==0 else r*.42)*math.cos(math.pi*k/n)}' for k in range(2*n))
    return f'<polygon points="{pts}" fill="{c}" opacity="{o}"/>'
def heart(x,y,r,c,o=1): return f'<path transform="translate({x},{y}) scale({r/10})" d="M0 9C-14 -1 -8 -12 0 -5C8 -12 14 -1 0 9Z" fill="{c}" opacity="{o}"/>'
def note(x,y,r,c,o=1): return f'<g transform="translate({x},{y}) scale({r/20})" opacity="{o}"><ellipse cx="-7" cy="14" rx="11" ry="8" fill="{c}"/><path d="M3 14V-22Q10 -12 18 -8" stroke="{c}" stroke-width="4" fill="none"/></g>'
def blossom(x,y,r,c,o=1): return f'<g transform="translate({x},{y})" opacity="{o}">'+''.join(f'<ellipse cy="{-r*.55}" rx="{r*.3}" ry="{r*.55}" fill="{c}" transform="rotate({a})"/>' for a in range(0,360,72))+f'<circle r="{r*.22}" fill="#F2CF6B"/></g>'
def leaf(x,y,r,c,a,o=1): return f'<g transform="translate({x},{y}) rotate({a}) scale({r/20})" opacity="{o}"><path d="M0 -22C16 -12 16 10 0 22C-16 10 -16 -12 0 -22Z" fill="{c}"/><path d="M0 -18V28" stroke="{c}" stroke-width="3"/></g>'
def diamond(x,y,r,c,o=1): return f'<path d="M{x} {y-r}L{x+r*.6} {y}L{x} {y+r}L{x-r*.6} {y}Z" fill="{c}" opacity="{o}"/>'
def cord(x,l): return f'<line x1="{x}" y1="0" x2="{x}" y2="{l}" stroke="#E8CE8A" stroke-width="3"/>'

# nom : (bandeau, liseré, accent titre, chiffres, points du bas)
T={'standard':('#23415C','#E8CE8A','#F2CF6B','#A63D63','#C9A24A'),
 'fetes':('#1F5C45','#E8CE8A','#F2CF6B','#B8343B','#C9A24A'),
 'valentin':('#8E2F55','#F4B8CB','#FFD1DE','#8E2F55','#E08AA8'),
 'paques':('#2F7A76','#F6D98B','#FFE08A','#2F7A76','#8CB8A0'),
 'musique':('#5B3A7E','#E8CE8A','#F2CF6B','#5B3A7E','#A58BC4'),
 'nationale':('#21468B','#C0392B','#F2CF6B','#C0392B','#C0392B'),
 'halloween':('#A8501A','#3A2140','#FFE3A3','#A8501A','#D9942B')}

def theme_decor(name,n):
    head,line,hi,num,dot=T[name]; rng=random.Random(n+5)
    s=f'<rect width="1080" height="560" fill="{head}"/><path d="M0 560Q540 660 1080 560V540H0Z" fill="{head}"/><path d="M0 560Q540 660 1080 560" fill="none" stroke="{line}" stroke-width="12"/>'
    for i in range(34):
        x,y,r=rng.randrange(1080),rng.randrange(30,540),rng.randrange(12,30)
        if name=='fetes': s+=flake(x,y,r,'#fff',.22)
        elif name=='valentin': s+=heart(x,y,r*.8,'#fff',.18)
        elif name=='paques': s+=blossom(x,y,r*.9,'#fff',.22)
        elif name=='musique': s+=note(x,y,r,'#fff',.2)
        elif name=='nationale':
            if i<9: s+=''.join(f'<line x1="{x+12*math.cos(a)}" y1="{y+12*math.sin(a)}" x2="{x+(r+22)*math.cos(a)}" y2="{y+(r+22)*math.sin(a)}" stroke="{("#fff","#F2CF6B","#E5675C")[i%3]}" stroke-width="4" stroke-linecap="round" opacity=".45"/>' for a in [k*math.pi/5 for k in range(10)])
            elif i<24: s+=star(x,y,r*.5,'#fff',.25)
        elif name=='halloween': s+=leaf(x,y,r*.8,('#FFD08A','#6B2E12','#E8A04A')[i%3],rng.randrange(360),.4)
        else: s+=diamond(x,y,r*.6,'#fff',.16)
    orn=((760,30,32),(860,70,62),(975,170,46))
    if name=='fetes': s+=bauble(860,70,62,'#B8343B')+bauble(975,170,46,'#D9A93A')+bauble(760,30,32,'#E08AA8')
    elif name=='valentin': s+=''.join(cord(x,l+10)+heart(x,l+r+8,r*1.25,c)+heart(x-r*.4,l+r-6,r*.22,'#fff',.7) for (x,l,r),c in zip(orn,('#F4B8CB','#E5485F','#FFD1DE')))
    elif name=='paques':
        for (x,l,r),c in zip(orn,('#F6A9BE','#F6D98B','#B7DDB0')):
            cy=l+r+14
            s+=cord(x,cy-r*1.2)+f'<ellipse cx="{x}" cy="{cy}" rx="{r*.85}" ry="{r*1.2}" fill="{c}"/><path d="M{x-r*.8} {cy}l{r*.27} {-r*.22}l{r*.27} {r*.22}l{r*.26} {-r*.22}l{r*.27} {r*.22}l{r*.27} {-r*.22}l{r*.26} {r*.22}" fill="none" stroke="#fff" stroke-width="7"/><circle cx="{x}" cy="{cy-r*.6}" r="{r*.12}" fill="#fff"/><circle cx="{x}" cy="{cy+r*.55}" r="{r*.12}" fill="#fff"/>'
    elif name=='musique': s+=''.join(cord(x+3*r/22,l+r*.2)+note(x,l+r+10,r*1.2,c) for (x,l,r),c in zip(orn,('#F4B8CB','#F2CF6B','#9FD3E8')))
    elif name=='nationale':
        for i,x in enumerate(range(0,1080,60)):
            s+=f'<path d="M{x} 4H{x+54}L{x+27} 58Z" fill="{("#3F6FC4","#FFFFFF","#C0392B")[i%3]}"/>'
        s+='<path d="M0 4H1080" stroke="#E8CE8A" stroke-width="5"/>'+cord(975,190)+'<circle cx="975" cy="236" r="46" fill="#C0392B"/><circle cx="975" cy="236" r="32" fill="#fff"/><circle cx="975" cy="236" r="17" fill="#3F6FC4"/>'
    elif name=='halloween':
        for x,l,r in orn:
            cy=l+r+10
            s+=cord(x,cy-r)+''.join(f'<ellipse cx="{x+dx*r}" cy="{cy}" rx="{r*.55}" ry="{r*.85}" fill="{c}" stroke="#8A3D0E" stroke-width="3"/>' for dx,c in ((-.5,'#E8791F'),(.5,'#E8791F'),(0,'#F4902F')))+f'<rect x="{x-6}" y="{cy-r*1.08}" width="12" height="{r*.3}" rx="3" fill="#3F5C2E"/><path d="M{x-r*.45} {cy-r*.15}l{r*.2} {-r*.28}l{r*.2} {r*.28}ZM{x+r*.05} {cy-r*.15}l{r*.2} {-r*.28}l{r*.2} {r*.28}ZM{x-r*.5} {cy+r*.2}q{r*.5} {r*.55} {r} 0q{-r*.5} {r*.2} {-r} 0Z" fill="#3A2140"/>'
    else:
        pts=[(720,60),(830,190),(950,110),(1030,260),(900,330)]
        s+='<polyline points="'+' '.join(f'{x},{y}' for x,y in pts)+'" fill="none" stroke="#E8CE8A" stroke-width="3" opacity=".8"/>'+''.join(star(x,y,18,'#F2CF6B',1,4) for x,y in pts)
        s+='<polygon points="'+' '.join(f'{960+70*math.cos(math.radians(a))},{440+70*math.sin(math.radians(a))}' for a in range(30,390,60))+'" fill="none" stroke="#E08AA8" stroke-width="4" opacity=".7"/>'
    s+=''.join(f'<circle cx="{x}" cy="{y}" r="4" fill="{dot}" opacity=".5"/>' for x in range(30,1080,54) for y in range(1150,1350,54))
    return svg(s)

CSS = """
@page{size:1080px 1350px;margin:0}
*{box-sizing:border-box;margin:0;padding:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{width:1080px;font-family:Txt;color:#14201A;background:#F3F0E4}
section{width:1080px;height:1350px;overflow:hidden;position:relative;display:flex;flex-direction:column;background:#F3F0E4;break-after:page}
.bg{position:absolute;inset:0;width:100%;height:100%}
h1{font-family:Corm;font-size:92px;line-height:1.02;font-weight:700;font-feature-settings:'lnum';color:#FBF6EA;max-width:640px;text-wrap:balance}
em{font-style:normal}.k{font-size:25px;font-weight:700;letter-spacing:.22em;margin-bottom:26px}
.head{position:relative;flex:none;min-height:520px;display:flex;flex-direction:column;justify-content:center;padding:90px 80px 70px}
.body{position:relative;flex:none;margin:80px 80px 0}ul{list-style:none;counter-reset:n}
li{counter-increment:n;position:relative;font-size:40px;line-height:1.3;padding:26px 0;border-bottom:3px dashed #C9B98A}
.list li{padding-left:130px}.list li:before{content:counter(n);position:absolute;left:0;top:6px;font-family:Corm;font-weight:700;font-size:100px;line-height:1.1;font-feature-settings:'lnum'}
.dense li{font-size:36px;padding-block:18px}
.opts{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:18px}.opts div{font-size:38px;text-align:center;padding:14px;font-weight:600;border:5px solid;border-radius:60px;background:#fff}
.quiz .body{margin-top:118px}.quiz li{padding:0 0 14px}
.zone{position:relative;flex:1;min-height:0;margin:20px 60px 130px;display:flex;justify-content:flex-end;align-items:flex-end}
.quiz .zone{margin-top:0;margin-bottom:105px}.cover .zone,.cta .zone{justify-content:center}
.zone img{height:100%;max-height:420px;object-fit:contain}.cover .zone img,.cta .zone img{max-height:540px}
.brand{position:absolute;left:70px;bottom:40px;font-family:Corm;font-weight:700;font-size:52px}.brand b{color:#8C6A10}
.next{position:absolute;right:70px;bottom:52px;font-size:30px;font-weight:600;color:#55604F}
"""


def _uri(path: Path, mime: str) -> str:
    if not path.exists():
        raise PublishError(f"{path.name} absent → python cli.py fetch-assets")
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def _mascot(mood: str) -> str:
    poses = sorted(config.MASCOT_DIR.glob(f"{mood}_*_transparent.webp"))
    if not poses:
        raise PublishError("mascotte absente → python cli.py fetch-assets")
    return _uri(poses[0], "image/webp")


def _rich(text: str) -> str:
    """*mot* → mot mis en valeur ; espace insécable avant « ? ! : » ; mots composés non coupés."""
    out = re.sub(r" ([?!:])", "\u00a0\\1", html.escape(text, quote=False))
    out = re.sub(r"(\w+-\w+)", r'<span style="white-space:nowrap">\1</span>', out)
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", out)


def _fonts() -> str:
    return "".join(f"@font-face{{font-family:{alias};src:url({_uri(config.FONTS_DIR / config.FONT_FILES[key], 'font/ttf')});"
                   "font-weight:100 900}" for alias, key in (("Corm", "cormorant"), ("Txt", "inter")))


def build_html(slides: list, season: str) -> str:
    name = season if season in T else "standard"
    head, line, hi, num, dot = T[name]
    fonts = _fonts()
    theme = f".k,em{{color:{hi}}}.list li:before{{color:{num}}}.opts div{{border-color:{head}}}"
    pages, last = [], len(slides) - 1
    for n, slide in enumerate(slides):
        kind = ("cover" if n == 0 else "cta" if n == last else "quiz" if slide.choices
                else "list" if len(slide.points) > 1 else "one")
        mood = ("neutre" if kind == "cover" else "victorieux" if kind == "cta" or (n and slides[n - 1].choices)
                else "perplexe" if kind == "quiz" else ("reflechit", "perplexe")[(n + 1) % 2])
        kicker = f'<div class="k">{_rich(slide.kicker.upper())}</div>' if slide.kicker else ""
        body = "<ul>" + "".join(f"<li>{_rich(p)}</li>" for p in slide.points) + "</ul>"
        if slide.choices:
            body += '<div class="opts">' + "".join(f"<div>{letter} · {_rich(c)}</div>"
                                                   for letter, c in zip("ABCD", slide.choices)) + "</div>"
        dense = " dense" if len(slide.points) > 3 or sum(map(len, slide.points)) > 150 else ""
        pages.append(f'<section class="{kind}{dense}">{theme_decor(name, n)}<div class="head">{kicker}<h1>{_rich(slide.title)}</h1></div>'
                     f'<div class="body">{body}</div><div class="zone"><img src="{_mascot(mood)}"></div>'
                     f'<div class="brand">Llama<b>Kusi</b></div><div class="next">{"llamakusi.com" if n == last else "Glissez →"}</div></section>')
    return f'<!doctype html><meta charset="utf-8"><style>{fonts}{CSS}{theme}</style><body>{"".join(pages)}</body>'


def _browser() -> str:
    for candidate in (config.env("CHROME_PATH"), os.environ.get("RETRO_BROWSER"), *BROWSERS):
        if candidate and (found := shutil.which(candidate) or (candidate if Path(candidate).is_file() else None)):
            return found
    raise PublishError("Chrome ou Edge introuvable → renseigner CHROME_PATH dans .env")


COVER_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1920px;height:1080px;overflow:hidden;position:relative;font-family:Txt;color:#14201A;
 background:radial-gradient(circle at 200px 170px,#E4D2A8 0,#F3F0E4 620px)}
.scene{position:absolute;left:0;top:0;width:1920px;height:1080px;
 clip-path:inset(0 0 234px 1170px);-webkit-mask-image:linear-gradient(90deg,transparent 1170px,#000 1400px)}
.text{position:absolute;left:110px;top:0;height:846px;width:1090px;display:flex;flex-direction:column;justify-content:center}
.k{font-size:28px;font-weight:700;letter-spacing:.3em;color:#7A5C0E;margin-bottom:56px}
h1{font-family:Corm;font-weight:700;font-size:136px;line-height:.98;font-feature-settings:'lnum';text-wrap:balance}
h1.long{font-size:112px}
em{font-style:normal;background:linear-gradient(90deg,#8C6A10,#A63D63);-webkit-background-clip:text;background-clip:text;color:transparent}
.rule{width:340px;height:5px;margin:52px 0 36px;background:linear-gradient(90deg,#8C6A10,#A63D63)}
.sub{font-size:36px;color:#55604F}
.ticker{position:absolute;left:0;top:846px;width:1920px;height:66px;display:flex;align-items:center;justify-content:center;gap:40px;
 white-space:nowrap;background:#FBF9F2;border-block:2px solid #8C6A10;font-size:25px;font-weight:700;letter-spacing:.24em;color:#7A5C0E;
 -webkit-mask-image:linear-gradient(90deg,transparent,#000 8%,#000 92%,transparent)}
.ticker i{font-style:normal;color:#A63D63;font-size:20px}
.brand{position:absolute;left:110px;top:948px;display:flex;align-items:center;gap:34px;font-family:Corm;font-weight:700;font-size:56px}
.brand b{color:#8C6A10}.brand i{width:38px;height:38px;background:#A63D63;transform:rotate(45deg)}
.brand span{font-family:Txt;font-size:33px;font-weight:600;color:#55604F}
"""


def cover_html(cover, scene: Path) -> str:
    """Couverture paysage 1920×1080 de l'article : texte à gauche, décor pixel art à droite, bandeau de mots-clés."""
    tags = (getattr(cover, "tags", None) or ["TEF IRN", "Examen civique"]) * 6
    ticker = "<i>◆</i>".join(f"<span>{_rich(t.upper())}</span>" for t in tags)
    size = ' class="long"' if len(cover.title) > 46 else ""
    kicker = f'<div class="k">{_rich(cover.kicker.upper())}</div>' if cover.kicker else ""
    sub = f'<div class="sub">{_rich(cover.points[0])}</div>' if cover.points else ""
    return (f'<!doctype html><meta charset="utf-8"><style>{_fonts()}{COVER_CSS}</style><body><img class="scene" src="{_uri(scene, "image/png")}">'
            f'<div class="text">{kicker}<h1{size}>{_rich(cover.title)}</h1><div class="rule"></div>{sub}</div>'
            f'<div class="ticker">{ticker}</div><div class="brand"><div>Llama<b>Kusi</b></div><i></i><span>llamakusi.com</span></div></body>')


def render(slides: list, season: str, out: Path) -> Path:
    """PDF (une page par slide) ; si `out` est un .png : couverture 1920×1080 faite à partir de la première slide."""
    out.parent.mkdir(parents=True, exist_ok=True)
    png = out.suffix == ".png"
    out.unlink(missing_ok=True)
    page = out.with_suffix(".html")
    if png:
        scene = out.with_name(out.stem + "-decor.png")
        try:
            retro.cover_scene(season).save(scene)
        except RuntimeError as exc:
            raise PublishError(str(exc)) from exc
        page.write_text(cover_html(slides[0], scene), encoding="utf-8")
    else:
        page.write_text(build_html(slides, season), encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:     # profil jetable : marche même si Edge est ouvert
        cmd = [_browser(), "--headless", "--disable-gpu", f"--user-data-dir={profile}", "--no-pdf-header-footer",
               *(["--no-sandbox"] if os.name != "nt" else []),
               # capture plus haute que l'image puis recadrée : le nouveau mode headless rogne la hauteur de la fenêtre
               *(["--window-size=1920,1300", "--hide-scrollbars", "--force-device-scale-factor=1", f"--screenshot={out.resolve()}"]
                 if png else [f"--print-to-pdf={out.resolve()}"]), page.resolve().as_uri()]
        proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=120)
    if not out.exists():
        raise PublishError(f"{out.name} non produit : {proc.stderr[-300:]}")
    if png:
        with Image.open(out) as shot:
            cover = shot.crop((0, 0, 1920, 1080))
        cover.save(out)
    return out
