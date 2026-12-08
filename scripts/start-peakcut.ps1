param(
    [int]$Port = 8765
)

Set-Location "e:\Clipping\peakcut"
$env:PEAKCUT_PORT = "$Port"
$env:PEAKCUT_DATA = "e:\Clipping\peakcut\data"
Write-Host "Starting PeakCut at http://127.0.0.1:$Port ..." -ForegroundColor Green
& "e:\Clipping\peakcut\.venv\Scripts\python.exe" -m studio.server
