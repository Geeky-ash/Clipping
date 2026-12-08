param(
    [switch]$SkipOpenShorts,
    [switch]$CpuOnly
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "=== 1. Creating workspace folders ===" -ForegroundColor Cyan
foreach ($d in @("raw\gta6", "raw\podcasts", "output\gta6", "output\podcasts", "assets\logos", "assets\fonts", "assets\endcards")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $root $d) | Out-Null
}
if (-not (Test-Path "$root\assets\endcards\creatorinseconds_endcard.mp4")) {
    try {
        curl.exe -sL "https://drive.usercontent.google.com/download?id=1c9Epiu9PmPLygQAOAgPw3NCZuFVEDjGO&export=download&confirm=t" -o "$root\assets\endcards\creatorinseconds_endcard.mp4"
    } catch { Write-Warning "Could not fetch creatorinseconds_endcard.mp4 automatically." }
}

Write-Host "=== 2. Cloning & setting up PeakCut ===" -ForegroundColor Cyan
if (-not (Test-Path "$root\peakcut")) {
    git clone --depth 1 https://github.com/haziqahmedqasmi/PeakCut.git "$root\peakcut"
}
Set-Location "$root\peakcut"
if (-not (Test-Path ".venv")) { py -3.12 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
if (-not (Test-Path ".env")) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m studio.fetch_model

if (-not $SkipOpenShorts) {
    Write-Host "=== 3. Cloning & setting up OpenShorts ===" -ForegroundColor Cyan
    if (-not (Test-Path "$root\openshorts")) {
        git clone --depth 1 https://github.com/mutonby/openshorts.git "$root\openshorts"
    }
    Set-Location "$root\openshorts"
    if (-not (Test-Path ".venv")) { py -3.12 -m venv .venv }
    .\.venv\Scripts\python.exe -m pip install --upgrade pip

    $reqs = (Get-Content requirements.txt) | Where-Object { $_ -notmatch '^mediapipe' }
    $reqs | Set-Content requirements-win.txt
    if ($CpuOnly) {
        .\.venv\Scripts\pip.exe install -r requirements-win.txt
    } else {
        .\.venv\Scripts\pip.exe install -r requirements-win.txt --extra-index-url https://download.pytorch.org/whl/cu128
    }
    .\.venv\Scripts\pip.exe install "protobuf>=4.25.3,<5" sounddevice sentencepiece flatbuffers absl-py attrs
    .\.venv\Scripts\pip.exe install mediapipe==0.10.21 --no-deps

    if (-not (Test-Path ".env")) {
        Copy-Item .env.example .env
        $envText = Get-Content .env -Raw
        $envText = $envText -replace '# WHISPER_MODEL=small', 'WHISPER_MODEL=small'
        if (-not $CpuOnly) {
            $envText = $envText -replace '# WHISPER_DEVICE=cpu', 'WHISPER_DEVICE=cuda'
            $envText = $envText -replace '# WHISPER_COMPUTE=int8', 'WHISPER_COMPUTE=float16'
        }
        $envText = $envText -replace '# FFMPEG_ENCODER=x264', 'FFMPEG_ENCODER=auto'
        $envText | Set-Content .env -Encoding UTF8
    }

    New-Item -ItemType Directory -Force -Path "$root\openshorts\win_shims" | Out-Null
    Copy-Item "$root\scripts\win_shims\*.py" "$root\openshorts\win_shims\" -Force

    Set-Location "$root\openshorts\dashboard"
    npm install --no-audit --no-fund
}

Set-Location $root
Write-Host "Setup complete! See README.md for launch commands." -ForegroundColor Green
