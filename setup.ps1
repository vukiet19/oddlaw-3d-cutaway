# Install pinned runtimes on a Windows workstation. Use -Offline with populated uv/npm caches.
param([switch]$Offline)
$ErrorActionPreference = "Stop"
Push-Location -LiteralPath $PSScriptRoot
try {
    $offlineFlags = @()
    if ($Offline) { $offlineFlags = @("--offline") }
    if (!(Test-Path -LiteralPath ".venv/Scripts/python.exe")) {
        & uv venv @offlineFlags --python 3.12 ".venv"
        if ($LASTEXITCODE) { throw "uv venv failed" }
    }
    & uv pip sync @offlineFlags --python ".venv/Scripts/python.exe" "requirements.lock"
    if ($LASTEXITCODE) { throw "Python dependency setup failed" }
    & npm.cmd ci @offlineFlags --prefix "renderer" --no-audit --no-fund
    if ($LASTEXITCODE) { throw "Renderer dependency setup failed" }
    & ".venv/Scripts/python.exe" playbook.py doctor
    if ($LASTEXITCODE) { throw "Check the paths reported by doctor" }
}
finally {
    Pop-Location
}
