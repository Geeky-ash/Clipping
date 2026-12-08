param(
    [int]$ApiPort = 8000,
    [int]$WebPort = 5175
)

Write-Host "Starting OpenShorts Backend (:$ApiPort) and Frontend (:$WebPort)..." -ForegroundColor Green
$env:PYTHONPATH = "e:\Clipping\openshorts\win_shims;e:\Clipping\openshorts"
$backendJob = Start-Process -FilePath "e:\Clipping\openshorts\.venv\Scripts\uvicorn.exe" `
    -ArgumentList "app:app --host 127.0.0.1 --port $ApiPort" `
    -WorkingDirectory "e:\Clipping\openshorts" `
    -PassThru

$env:VITE_PROXY_TARGET = "http://127.0.0.1:$ApiPort"
Set-Location "e:\Clipping\openshorts\dashboard"
try {
    & npm run dev -- --port $WebPort
} finally {
    if ($backendJob -and -not $backendJob.HasExited) {
        Stop-Process -Id $backendJob.Id -Force -ErrorAction SilentlyContinue
    }
}
