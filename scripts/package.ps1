$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$release = Join-Path $root "release"
$stage = Join-Path $release "NexonPlug"
$zip = Join-Path $release "NexonPlug.zip"

if (-not (Test-Path (Join-Path $root "dist/index.js"))) {
    throw "dist/index.js not found. Run npm run build first."
}

Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $stage | Out-Null

Copy-Item (Join-Path $root "plugin.json") $stage
Copy-Item (Join-Path $root "main.py") $stage
Copy-Item (Join-Path $root "bridge_cli.py") $stage
Copy-Item (Join-Path $root "package.json") $stage
Copy-Item (Join-Path $root "LICENSE") $stage
Copy-Item (Join-Path $root "README.md") $stage
Copy-Item (Join-Path $root "SECURITY.md") $stage
Copy-Item -Recurse (Join-Path $root "nexonplug") (Join-Path $stage "nexonplug")
New-Item -ItemType Directory -Force -Path (Join-Path $stage "dist") | Out-Null
Copy-Item (Join-Path $root "dist/index.js") (Join-Path $stage "dist/index.js")

Get-ChildItem -Path (Join-Path $stage "nexonplug") -Recurse -Directory -Filter "__pycache__" |
    Remove-Item -Recurse -Force

Remove-Item -Force $zip -ErrorAction SilentlyContinue
Compress-Archive -Path $stage -DestinationPath $zip -CompressionLevel Optimal

Write-Host "Created $zip"
