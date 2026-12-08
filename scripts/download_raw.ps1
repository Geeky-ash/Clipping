param(
    [Parameter(Mandatory=$true)][string]$Url,
    [ValidateSet("gta6", "podcasts")][string]$Category = "gta6",
    [string]$Section = "",
    [string]$CookiesFromBrowser = ""
)

$outDir = "e:\Clipping\raw\$Category"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$argsList = @(
    "-f", "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b",
    "--merge-output-format", "mp4",
    "-o", "$outDir\%(title).120B [%(id)s].%(ext)s"
)

if ($Section -ne "") {
    # Example: "*00:15:00-00:35:00"
    $argsList += @("--download-sections", $Section)
}

if ($CookiesFromBrowser -ne "") {
    $argsList += @("--cookies-from-browser", $CookiesFromBrowser)
}

$argsList += $Url
Write-Host "Downloading to $outDir ..." -ForegroundColor Cyan
& yt-dlp @argsList
