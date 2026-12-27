# Windows-friendly application file backup (does not delete prior backups)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$OutDir = if ($env:BACKUP_DIR) { $env:BACKUP_DIR } else { Join-Path $Root "backups\files" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$File = Join-Path $OutDir "recyclai-files-$Stamp.zip"
$Upload = Join-Path $Root "data\uploads"
$Vision = Join-Path $Root "data\vision"
Compress-Archive -Path @($Upload, $Vision) -DestinationPath $File -Force
$hash = (Get-FileHash -Algorithm SHA256 $File).Hash.ToLower()
Set-Content -Path "$File.sha256" -Value "$hash  $(Split-Path -Leaf $File)"
Write-Host "OK $File"
