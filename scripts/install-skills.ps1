param(
    [string]$TargetDir = (Join-Path $HOME ".agents\skills")
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null

# 1. Copy local custom skills (motion-canvas, manim, mcp-for-blender) from workspace
$localSkills = Join-Path $root ".agents\skills"
if (Test-Path $localSkills) {
    Get-ChildItem $localSkills -Directory | ForEach-Object {
        $dest = Join-Path $TargetDir $_.Name
        Copy-Item $_.FullName $dest -Recurse -Force
        Write-Host "[local] Installed $($_.Name)" -ForegroundColor Green
    }
}

# 2. Clone and install upstream skill packs
$tmp = Join-Path $env:TEMP ("clipping_skills_" + [guid]::NewGuid().ToString("N").Substring(0,8))
New-Item -ItemType Directory -Force -Path $tmp | Out-Null

$repos = @(
    @{ name="framejam";    url="https://github.com/moritzkremb/framejam.git";       roots=@("skills", "plugin\skills", "playbooks") },
    @{ name="OpenMontage"; url="https://github.com/OpenMontageInc/OpenMontage.git"; roots=@(".agents\skills", "skills") },
    @{ name="hypit";       url="https://github.com/hypit-ai/hypit.git";             roots=@("skills") },
    @{ name="hyperframes"; url="https://github.com/heygen-com/hyperframes.git";     roots=@("skills", ".agents\skills", "registry\blocks") }
)

try {
    foreach ($r in $repos) {
        $cloneDir = Join-Path $tmp $r.name
        Write-Host "Cloning $($r.name)..." -ForegroundColor Cyan
        git clone --depth 1 $r.url $cloneDir 2>&1 | Out-Null
        $count = 0
        foreach ($sub in $r.roots) {
            $srcRoot = Join-Path $cloneDir $sub
            if (-not (Test-Path $srcRoot)) { continue }
            Get-ChildItem $srcRoot -Filter "SKILL.md" -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
                $skillDir = $_.Directory
                if ($skillDir.FullName -match 'fixtures|node_modules') { return }
                $dest = Join-Path $TargetDir $skillDir.Name
                if (-not (Test-Path (Join-Path $dest "SKILL.md"))) {
                    Copy-Item $skillDir.FullName $dest -Recurse -Force
                    $count++
                }
            }
        }
        Write-Host "[$($r.name)] Installed $count new skills into $TargetDir" -ForegroundColor Green
    }
} finally {
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host "Done! Restart or reload your coding agent to discover new skills." -ForegroundColor Cyan
