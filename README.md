# Clipping

An end-to-end **Windows-native AI clipping & short-form production studio** built for **Whop Content Rewards** campaigns (**GTA 6 / Gaming** & **Podcast Clips**) targeting **YouTube Shorts** and **Instagram Reels** — running without Docker.

It brings together:
- **[PeakCut](https://github.com/haziqahmedqasmi/PeakCut)** — AI moment selection, **GTA VI Gaming Mode**, automatic straight-border webcam detection, **Content Rewards** campaign rules/logos, live stream rolling-buffer capture (YouTube / Twitch / Kick), local `sherpa-onnx` ASR, and direct YouTube / Instagram / TikTok OAuth posting.
- **[OpenShorts](https://github.com/mutonby/openshorts)** — FastAPI + React/Vite visual clip editor with CUDA **`faster-whisper`**, MediaPipe face tracking, **2-speaker podcast split-screen**, and silent-footage handling.
- **`whop_studio`** — GPU-accelerated (`h264_nvenc`) 9:16 FFmpeg + Pillow + word-pop ASS compositor tailored to high-retention Whop Content Rewards formats.
- **[`yt-dlp`](https://github.com/yt-dlp/yt-dlp)** & **[Postiz](https://github.com/gitroomhq/postiz-app) API** — Raw VOD/section downloading and optional social post scheduling.

---

## Features & Visual Presets (`whop_studio`)

All exports are rendered at **1080×1920** with hardware **NVENC** encoding (automatic fallback to `libx264`), Pillow-rendered hook cards / CTA bars, word-by-word highlighted ASS captions, and ready-to-paste `.caption.txt` + `.post.json` metadata.

| Preset | Best For | Layout |
|---|---|---|
| `split_kick` | Streamer GTA 6 reactions | Top webcam crop + white rounded hook card + black creator/platform CTA seam bar (`KICK.COM/...`) + bottom gameplay + word-pop captions |
| `blur_badge` | GTA 6 highlights & trailers | Blurred 9:16 gameplay background + sharp centered 16:9 gameplay + bold outlined top hook + optional corner campaign PNG logo & PiP reaction cam |
| `dual_cam_overlay` | Co-stream / 2-creator GTA 6 clips | Full-frame 9:16 gameplay + top-left & top-right streamer cams + middle hook + bold bottom callout |
| `podcast_split` | Two-speaker podcasts | 50/50 vertical speaker stack (top/bottom) with word-pop ASS captions centered on the middle seam |
| `fanvue_blackbars` | Fanvue AI Lucia campaign | Black 9:16 canvas + centered wide clip strip + clean white top hook & bottom line + Screen-blended `creatorinseconds.com` end card on the last 3s (`--end-zoom` optional) |
| `fanvue_vs` | GTA 6 Lucia vs AI Lucia | Split top/bottom comparison (`--input` vs `--pip-video`) + hook & bottom line + Screen-blended `creatorinseconds.com` end card on the last 3s |

---

## Repository Structure

```text
Clipping/
├── whop_studio/            # 9:16 Whop Content Rewards compositor, ASR bridge & Postiz publisher
│   ├── cli.py              # CLI entrypoint
│   ├── composer.py         # FFmpeg + NVENC filtergraph & layout presets
│   ├── cards.py            # Pillow rounded hook cards & CTA seam bars
│   ├── subtitles.py        # Word-by-word ASS subtitle generator
│   ├── transcribe_bridge.py# faster-whisper (CUDA) / PeakCut sherpa-onnx ASR
│   └── publish.py          # YouTube/IG metadata generator & Postiz API uploader
├── scripts/
│   ├── setup.ps1           # One-shot Windows bootstrapper (PeakCut, OpenShorts, venvs, models)
│   ├── install-skills.ps1  # Installs video/animation/3D agent skills into ~/.agents/skills
│   ├── download_raw.ps1    # yt-dlp raw video & stream VOD slice downloader
│   ├── clip-whop.ps1       # Wrapper for whop_studio.cli
│   ├── start-peakcut.ps1   # Launch PeakCut dashboard (http://127.0.0.1:8765)
│   ├── start-openshorts.ps1# Launch OpenShorts API (:8000) + Vite UI (:5175)
│   └── win_shims/          # Windows fcntl/resource compatibility shims for OpenShorts
├── assets/
│   ├── endcards/           # Official campaign end cards (creatorinseconds_endcard.mp4)
│   ├── fonts/              # Bundled display & caption fonts (Montserrat, Archivo Black, Anton, Noto Serif)
│   └── logos/              # Drop Whop campaign / channel PNG logos here
├── raw/
│   ├── gta6/               # Raw GTA 6 VODs & gameplay clips
│   └── podcasts/           # Raw podcast episodes
└── output/
    ├── gta6/               # Rendered GTA 6 Shorts/Reels + metadata
    └── podcasts/           # Rendered Podcast Shorts/Reels + metadata
```

---

## Prerequisites (Windows)

- **Python 3.12** (64-bit, accessible via `py -3.12`)
- **FFmpeg** (with `libass`, `libx264`, and optional `h264_nvenc` for NVIDIA GPUs)
- **Node.js** (18+ / 20+ for OpenShorts dashboard)
- **Git** & **`yt-dlp`** on `PATH`
- *(Optional)* NVIDIA GPU with CUDA drivers for `h264_nvenc` & CUDA `faster-whisper`

---

## Installation

Clone into a short path (e.g., `E:\Clipping` or `C:\Clipping` — Windows has a 260-char path limit that affects ONNX/ASR DLLs) and run the bootstrap script:

```powershell
git clone https://github.com/Geeky-ash/Clipping.git E:\Clipping
cd E:\Clipping
.\scripts\setup.ps1
```

> Pass `-CpuOnly` if you do not have an NVIDIA GPU, or `-SkipOpenShorts` to install only PeakCut + `whop_studio`.

---

## Usage

### 1. Download Raw Footage or a Stream VOD Slice
```powershell
# Full video into raw\gta6
.\scripts\download_raw.ps1 -Url "https://www.youtube.com/watch?v=..." -Category gta6

# Only a 20-minute slice of a multi-hour Kick/Twitch/YouTube stream
.\scripts\download_raw.ps1 -Url "https://kick.com/..." -Category gta6 -Section "*01:10:00-01:30:00"
```

### 2. Run Automated AI Clipping Dashboards
- **PeakCut** (AI moment detection + GTA VI mode + live recording + YouTube/IG OAuth):
  ```powershell
  .\scripts\start-peakcut.ps1
  ```
  Open `http://127.0.0.1:8765`, add your AI key in **Settings → AI** (Gemini, OpenAI, Groq, OpenRouter, Claude, or local Ollama), and connect YouTube/Instagram under **Settings → Connected apps**.

- **OpenShorts** (CUDA Whisper + 2-speaker podcast split-screen + visual transcript editor):
  Add your `GEMINI_API_KEY` (or `LLM_BASE_URL` / `LLM_MODEL`) to `openshorts\.env`, then run:
  ```powershell
  .\scripts\start-openshorts.ps1
  ```
  Open `http://localhost:5175`.

### 3. Render Styled Whop Clips Directly (`whop_studio`)

```powershell
# GTA 6 Split-Screen + Kick CTA seam bar (auto-transcribes & auto-detects webcam)
.\scripts\clip-whop.ps1 `
  --input ".\raw\gta6\vod.mp4" `
  --start 120 --end 165 `
  --preset split_kick `
  --hook "N3on Got EMOTIONAL Finishing GTA 6!" `
  --cta-badge "KICK" `
  --cta-handle "KICK.COM/N3ON" `
  --whop-campaign "GTA 6 Clipping"

# GTA 6 Blurred 9:16 + Corner Campaign Logo Badge
.\scripts\clip-whop.ps1 `
  --input ".\raw\gta6\gameplay.mp4" `
  --start 30 --end 75 `
  --preset blur_badge `
  --hook "GTA6." `
  --logo ".\assets\logos\campaign.png"

# Two-Speaker Podcast 50/50 Split with Seam Captions
.\scripts\clip-whop.ps1 `
  --input ".\raw\podcasts\episode1.mp4" `
  --topic podcast `
  --start 310 --end 365 `
  --preset podcast_split `
  --hook "HE ACTUALLY SAID THIS..."

# Fanvue AI Lucia Campaign (8-20s, Screen-blended 3s end card, checklist in .caption.txt)
.\scripts\clip-whop.ps1 `
  --input ".\raw\gta6\ai_lucia.mp4" `
  --start 0 --end 12 `
  --preset fanvue_blackbars `
  --hook "no way people are making their own AI lucia now" `
  --callout "people be making money off anything nowadays 😭" `
  --end-zoom
```

### 4. Schedule / Publish with Postiz (Optional)
Set `POSTIZ_API_KEY` (and `POSTIZ_URL` if self-hosted) and pass `--postiz-ids "yt_id,ig_id"` and `--schedule "2026-12-09T18:00:00Z"` to `clip-whop.ps1`. Every render also saves `.caption.txt` and `.post.json` next to the output MP4.

---

## Agent Skills (`install-skills.ps1`)

Install all video-production, motion-graphics, and 3D agent skills into `~/.agents/skills` in one command:

```powershell
.\scripts\install-skills.ps1
```

Includes upstream skill packs from [FrameJam](https://github.com/moritzkremb/framejam), [OpenMontage](https://github.com/OpenMontageInc/OpenMontage), [Hypit](https://github.com/hypit-ai/hypit), and [Hyperframes](https://github.com/heygen-com/hyperframes), plus workspace skills in `.agents/skills/` for [Motion Canvas](https://github.com/motion-canvas/motion-canvas), [Manim (3b1b)](https://github.com/3b1b/manim), and [MCP for Blender](https://github.com/ahujasid/mcp-for-blender).

---

## References & Upstream Projects

- [PeakCut](https://github.com/haziqahmedqasmi/PeakCut)
- [OpenShorts](https://github.com/mutonby/openshorts)
- [ClipsAI](https://github.com/ClipsAI/clipsai)
- [SupoClip](https://github.com/FujiwaraChoki/supoclip)
- [Postiz](https://github.com/gitroomhq/postiz-app)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
