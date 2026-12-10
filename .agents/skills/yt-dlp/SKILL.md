---
name: yt-dlp
description: >-
  Download video, audio, playlists, live stream VOD sections, subtitles, and metadata from YouTube, Kick, Twitch, Instagram, TikTok, and 1,000+ sites using yt-dlp.
  Use when fetching raw clipping footage, inspecting stream formats, extracting transcripts, or slicing specific VOD timestamp ranges without downloading full multi-hour files.
---

# yt-dlp Skill

Reference: https://github.com/yt-dlp/yt-dlp

## Essential Workflows for Video Clipping

### 1. Inspect Metadata & Available Formats (No Download)
```powershell
# List recent videos from a channel or playlist
yt-dlp --flat-playlist --playlist-end 15 --print "%(id)s | %(duration)ss | %(view_count)s | %(title)s" "https://www.youtube.com/@Channel/videos"

# Inspect available video/audio streams before downloading
yt-dlp -F "<url>"
```

### 2. Download Best 1080p MP4 (H.264/AAC Compatible)
```powershell
yt-dlp -f "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/bv*[height<=1080]+ba/b" --merge-output-format mp4 -o "%(title).120B [%(id)s].%(ext)s" "<url>"
```

### 3. Slice Only a Specific Time Range (Save Bandwidth on Long VODs)
```powershell
# Download only 00:40:00 to 00:45:00 from a 4-hour Kick/Twitch/YouTube VOD
yt-dlp -f "1080p60/best" --download-sections "*00:40:00-00:45:00" --merge-output-format mp4 -o "slice.mp4" "<url>"
```

### 4. Audio-Only & Subtitles / Transcripts
```powershell
# Best audio (for music/podcast campaigns)
yt-dlp -f "bestaudio[ext=m4a]/bestaudio" -o "track.%(ext)s" "<url>"

# Fetch English auto-captions / subtitles without downloading video
yt-dlp --skip-download --write-sub --write-auto-sub --sub-lang en --sub-format vtt -o "subs" "<url>"
```

### 5. Cookies & Auth Bypass (Age-Gated / Instagram / Bot Checks)
```powershell
# Use logged-in Chrome or Edge session cookies
yt-dlp --cookies-from-browser chrome "<url>"
```

## Best Practices
- Always pass `--merge-output-format mp4` when combining separate `bv*` + `ba` streams so FFmpeg produces standard MP4 files.
- Prefer `--download-sections "*HH:MM:SS-HH:MM:SS"` when pulling moments from long Kick/Twitch/YouTube VODs.
- Keep filenames bounded (`%(title).120B`) on Windows to avoid hitting the 260-character path limit.
