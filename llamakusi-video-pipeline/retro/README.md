# retro — fond ville pixel art + mascotte animée, calés sur la musique

Utilisé par `python cli.py build <id> --retro` (ou `RETRO=1` dans `.env` pour toutes les vidéos, Shorts et Longs). Un seul rendu Remotion
produit le **fond** et la **mascotte** ; le pipeline dessine ensuite cartes, sous-titres, badge et CTA par-dessus.

## Installation (une fois)

```
cd retro
npm install                       # Remotion (Node.js 18+ requis ; Chrome headless téléchargé au 1er rendu)
pip install -r requirements.txt   # librosa : analyse de la musique
```

Sur une machine sans accès à Chrome téléchargé : `RETRO_BROWSER=C:\chemin\chrome.exe` dans `.env`.

## Ce que ça fait

- **Fond** : ville de nuit tramée (dither 4×4), ciel, étoiles, lune, brume, faisceaux, reflets sur sol mouillé.
  Les fenêtres des immeubles de premier plan font office d'égaliseur ; les faisceaux explosent au 1er temps de chaque mesure ;
  les ondes du sol suivent chaque temps ; les étoiles filantes passent aux mesures 3 et 7. Aucun flash plein écran.
- **Îlot andin flottant** sous la mascotte : roche en strates, terrasses de pierre, herbe, escalier, arbre, lucioles ; l'arête et les fleurs scintillent sur les temps, des herbes au premier plan posent la mascotte (même en buste).
- **Mascotte** : sprites pixel art (poses de `assets/mascot/` → `public/sprites/h<hauteur>/`, générés tout seuls),
  animation par paliers (pas d'interpolation), calée sur le tempo : danse « heureux », saut « victorieux », respiration à
  chaque temps, petites animations d'état (notes, cœur, « ? », étincelles). Un état par bloc du script.
- **Décor par état** : heureux = fenêtres chaudes · perplexe = pluie · réfléchit = brume dense · victorieux = feux d'artifice.
- La hauteur, la position et la zone des sous-titres viennent du profil actif (`short` ou `long`) de `pipeline/config.py` (`mascot_h`, `mascot_bottom`, `subs_cy`).

## Limites

- Short (9:16, scène 270×480 ×4) et Long (16:9, scène 480×270 ×4 : mascotte et îlot à droite, `mascot_cx` du profil, îlot remonté de `LONG_RAISE` px pour rester au-dessus du CTA). Long : rendu h264 direct (un ProRes de plusieurs minutes pèserait des dizaines de Go) ; compter ≈ 7 s de rendu par seconde de vidéo (un long de 5 min ≈ 35 min). Le grain/bloom final est désactivé en mode retro (il rendrait le pixel flou).
- Le rendu prend ~2 min pour 25 s de vidéo (résultat mis en cache dans `build/<id>/retro_bg.mp4`).

## Thème jour / nuit, calme, miniatures

- **Nuit** (quiz) ou **jour** (piliers `config.RETRO_DAY_PILLARS`, par défaut B et C : ciel crème et rosé, soleil, nuages, immeubles mauves, marque en encre foncée).
- Le fond réagit à la musique à `config.RETRO_REACT` (0,6) : plus calme pour ne pas gêner la lecture des cartes et sous-titres.
- **Miniatures** : avec `--retro` (ou `RETRO=1`), la miniature et la couverture TikTok prennent la même ville et le même thème que la vidéo : nuit (texte crème et or) ou jour pour les piliers B et C (texte encre, accent framboise, halo crème) ;
  `python cli.py thumbnail <id> --retro` pour les régénérer sans rendu vidéo. Le fond de chaque miniature est un 1er temps de mesure choisi d'après l'id du script (≈ 8 variantes, mises en cache).
