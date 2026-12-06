# video-factory

Pipeline 100 % local et gratuit : sujet → script (Claude Code) → voix (Kokoro) → sous-titres
mot par mot (faster-whisper) → motion design (Remotion) → musique (ffmpeg) → YouTube Shorts
(+ dossier TikTok). Orchestré par n8n.

Toutes les commandes se lancent dans **PowerShell**, depuis le dossier du projet :

```powershell
cd $env:USERPROFILE\video-factory
```

## Arborescence

```
video-factory/
├─ sujets.csv              sujet,type,statut   (type = explication|histoire ; statut = à faire|en cours|fait|erreur)
├─ scripts/
│  ├─ common.py            chemins absolus, détection ffmpeg/espeak, helpers JSON
│  ├─ pick_topic.py        choix du sujet + mise à jour du CSV
│  ├─ generate_script.py   claude -p → script.json validé (étape 5)
│  ├─ gen_topics.py        nouveaux sujets via Claude quand la liste se vide
│  ├─ nightly.py           lot de nuit (N vidéos) pour GitHub Actions
│  ├─ tts.py               voix scène par scène : Kokoro → Piper → edge-tts (étape 3)
│  ├─ align.py             faster-whisper → words.json (étape 3)
│  ├─ mix.py               musique + ducking (étape 7)
│  └─ upload_youtube.py    YouTube Data API v3, OAuth (étape 6)
├─ remotion/               templates "Explication" et "Histoire" (étape 4)
├─ assets/music/           tes musiques (YouTube Audio Library), .mp3/.wav
├─ assets/fonts/
├─ secrets/                client_secret.json + token YouTube (ne jamais partager)
├─ n8n/workflow.json       workflow à importer (étape 7)
└─ output/
   ├─ runs/<run_id>/       fichiers de travail de chaque vidéo
   ├─ final/               MP4 finaux
   └─ a_poster_tiktok/     MP4 + .txt (description/hashtags) à poster à la main
```

Chaque script Python écrit ses logs sur stderr et **une ligne JSON** de résultat sur stdout
(`{"ok": true, ...}` ou `{"ok": false, "error": "..."}`, code de sortie ≠ 0 en cas d'erreur).

## Installation (déjà faite à l'étape 1)

```powershell
winget install --id Python.Python.3.11 -e --scope user
winget install --id Gyan.FFmpeg -e
winget install --id eSpeak-NG.eSpeak-NG -e
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
```

## Sujets

```powershell
.\.venv\Scripts\python.exe scripts\pick_topic.py list                       # voir les sujets
.\.venv\Scripts\python.exe scripts\pick_topic.py pick                       # prendre le prochain "à faire"
.\.venv\Scripts\python.exe scripts\pick_topic.py set --sujet "Pourquoi le ciel est bleu" --statut "à faire"
```

Ajouter un sujet :

```powershell
Add-Content -Encoding utf8 sujets.csv '"Mon nouveau sujet",explication,à faire'
```

Le CSV peut aussi être édité dans Excel (séparateur `;` et encodage Windows acceptés).
Une ligne bloquée en `en cours` après un plantage se remet en `à faire` avec la commande `set`.

## Voix + sous-titres (étape 3)

```powershell
# voix (Kokoro ff_siwis, secours Piper puis edge-tts) + words.json (faster-whisper GPU)
.\.venv\Scripts\python.exe scripts\tts.py --script samples\histoire.json --out output\runs\test-histoire
# forcer un moteur / changer le débit
.\.venv\Scripts\python.exe scripts\tts.py --script samples\histoire.json --out output\runs\test --engine piper --speed 1.0
# réaligner seulement (voice.wav + segments.json existants)
.\.venv\Scripts\python.exe scripts\align.py --dir output\runs\test-histoire
# écouter
Start-Process output\runs\test-histoire\voice.wav
```

Sorties : `voice.wav`, `segments.json` (début/fin/durée de chaque segment : hook puis scènes),
`words.json` (`[{word, start, end, seg}]`, orthographe du script, timings de Whisper).

Changer de voix : modifier `config.json` (`tts.order`, `tts.voices`, `tts.speed`), ou ponctuellement :

```powershell
.\.venv\Scripts\python.exe scripts\tts.py --script samples\histoire.json --out output\runs\test --engine edge --voice fr-FR-HenriNeural
```

## Rendu Remotion (étape 4)

Deux templates fixes : `Explication` (style tech bleu/jaune) et `Histoire` (style cinéma sépia).
Props = script.json + segments.json + words.json ; la durée vient du fichier audio (`calculateMetadata`).
Un emoji en tête de `visual_hint` (ex. `"🌈 prisme..."`) est affiché en grand dans la scène.

```powershell
# rendu complet (le dossier doit contenir script.json, voice.wav, segments.json, words.json)
.\.venv\Scripts\python.exe scripts\render.py --dir output\runs\test-histoire
# image fixe à 12 s avec les zones de l'interface TikTok en rouge (contrôle de placement)
.\.venv\Scripts\python.exe scripts\render.py --dir output\runs\test-histoire --still 12 --safe-zones
# prévisualisation interactive des templates dans le navigateur
cd remotion; npx remotion studio src/index.ts
```

## Génération du script (étape 5)

`claude -p` en mode headless, sortie structurée (`scripts/script_schema.json`), modèle `sonnet` par défaut
(`config.json` → `script.model`), sans outils, sans MCP ni réglages utilisateur (≈ 1 200 tokens par appel).
La consigne est dans `scripts/prompt_script.md` (modifiable). Le résultat est validé par `validate_script.py`
(nombre de mots ≈ 34-58 s, longueur des textes, emoji, hashtags…) ; s'il est invalide, Claude reçoit la liste
des erreurs et régénère (2 essais max).

```powershell
.\.venv\Scripts\python.exe scripts\generate_script.py --sujet "Comment fonctionne le GPS" --type explication --out output\runs\essai
# valider un JSON à la main
.\.venv\Scripts\python.exe scripts\validate_script.py --in output\runs\essai\script.json --type explication --out output\runs\essai\script.json
```

## Upload YouTube (étape 6)

```powershell
.\.venv\Scripts\python.exe scripts\upload_youtube.py --auth     # 1re fois : autorise la chaîne (navigateur)
.\.venv\Scripts\python.exe scripts\upload_youtube.py --check    # vérifie le jeton
.\.venv\Scripts\python.exe scripts\upload_youtube.py --video output\final\X.mp4 --script output\runs\X\script.json
```

Projet Google non audité ⇒ vidéos verrouillées en **privé**. Après un audit YouTube réussi :
`config.json` → `youtube.privacy` = `"public"`.

## Musique, TikTok (étape 7)

Mets des .mp3 dans `assets\music\` (ou `assets\music\explication\` et `assets\music\histoire\`).
Niveaux réglables dans `config.json` → `mix` (`music_lufs`, `duck_threshold`, `duck_ratio`).

```powershell
.\.venv\Scripts\python.exe scripts\mix.py --video output\runs\X\video.mp4 --voice output\runs\X\voice.wav --out output\final\X.mp4 --type histoire
```

Chaque vidéo est copiée dans `output\a_poster_tiktok\` avec un `.txt` (légende + hashtags à coller).

## Publication automatique la nuit (GitHub Actions, PC éteint)

`.github/workflows/nightly.yml` lance chaque nuit (01:17 UTC) `scripts/nightly.py` : 3 vidéos d'affilée,
sujets complétés automatiquement par Claude quand il en reste moins de 6, `sujets.csv` réenregistré dans le dépôt.
Les MP4 (pour TikTok) sont téléchargeables 3 jours dans l'onglet **Actions** → le lancement → **Artifacts**.

Secrets à créer (Settings → Secrets and variables → Actions) :
- `CLAUDE_CODE_OAUTH_TOKEN` : sortie de `claude setup-token` (utilise ton abonnement Claude) ;
- `YOUTUBE_TOKEN_JSON` : contenu de `secrets/youtube_token.json` créé par `upload_youtube.py --auth`.

Lancer à la main : Actions → « Shorts de nuit » → Run workflow. Nombre de vidéos : `VF_VIDEOS_PER_NIGHT`.
Sur GitHub : voix edge-tts (secours Piper), Whisper `small` sur CPU, sans Kokoro.

## Pipeline complet

```powershell
.\.venv\Scripts\python.exe scripts\pipeline.py all                  # prochain sujet "à faire", sans n8n
.\.venv\Scripts\python.exe scripts\pipeline.py render --run output\runs\X   # rejouer une seule étape
```

Journal détaillé de chaque vidéo : `output\runs\<run_id>\pipeline.log`.

## n8n (étape 7)

n8n 2.x désactive le nœud Execute Command : `n8n\start_n8n.ps1` le réactive
(`NODES_EXCLUDE=["n8n-nodes-base.localFileTrigger"]`) et n'écoute que sur 127.0.0.1.

```powershell
# 1re fois : importer le workflow puis démarrer
powershell -NoProfile -ExecutionPolicy Bypass -File n8n\start_n8n.ps1 -Import
# les fois suivantes
powershell -NoProfile -ExecutionPolicy Bypass -File n8n\start_n8n.ps1
# changer l'heure du déclenchement quotidien (ex. 18h) puis réimporter
.\.venv\Scripts\python.exe n8n\build_workflow.py --hour 18
```

Interface : http://localhost:5678 → workflow « Video Factory - Shorts quotidiens ».

Prérequis Windows : **Smart App Control doit être désactivé** (il bloque les DLL de
ctranslate2, torch, spaCy, Remotion…). Vérification (doit afficher 0) :

```powershell
(Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy').VerifiedAndReputablePolicyState
```
