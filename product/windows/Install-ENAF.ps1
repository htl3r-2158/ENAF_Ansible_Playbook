#Requires -RunAsAdministrator
<#
.SYNOPSIS
  ENAF-Server unter Windows installieren (Docker Desktop mit Linux-Containern erforderlich).

.DESCRIPTION
  Kopiert den ENAF-Stack nach C:\ProgramData\ENAF, erzeugt eine Konfiguration mit Zufalls-Geheimnissen
  (nur fuer Administratoren lesbar), startet Semaphore (unveraendertes Upstream-Image, Version gepinnt) und
  richtet das Projekt "ENAF" automatisch aus dem Git-Repository ein. Identischer Ablauf wie das Linux-Paket.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\Install-ENAF.ps1
  powershell -ExecutionPolicy Bypass -File .\Install-ENAF.ps1 -RepoUser enaf-bot     # privates Repo, fragt nach Token
#>
param(
    [string]$InstallDir = (Join-Path $env:ProgramData 'ENAF'),
    [int]$Port = 3000,
    [string]$RepoUrl = 'https://github.com/htl3r-2158/ENAF_Ansible_Playbook',
    [string]$RepoBranch = 'main',
    [string]$RepoUser = '',
    [switch]$NoSetup,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$stack = Join-Path $here 'stack'
$envFile = Join-Path $InstallDir 'enaf.env'

function Write-Step([string]$Text) { Write-Host "==> $Text" -ForegroundColor Cyan }
function New-Secret([int]$Length) {
    $chars = [char[]]'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
    $bytes = New-Object byte[] $Length
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    -join ($bytes | ForEach-Object { $chars[$_ % $chars.Length] })
}
function Invoke-Compose([string[]]$Arguments) {
    & docker compose --env-file $envFile -f (Join-Path $InstallDir 'docker-compose.yml') @Arguments
    if ($LASTEXITCODE -ne 0) { throw "docker compose $($Arguments -join ' ') fehlgeschlagen" }
}

# ------------------------------------------------------------------ 1. Voraussetzungen
Write-Step 'Voraussetzungen pruefen'
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Docker ist nicht installiert. Bitte Docker Desktop installieren (https://docs.docker.com/desktop/) und starten.'
}
$osType = (& docker info --format '{{.OSType}}' 2>$null)
if ($LASTEXITCODE -ne 0) { throw 'Docker laeuft nicht. Bitte Docker Desktop starten und warten, bis "Engine running" angezeigt wird.' }
if ($osType -ne 'linux') { throw "Docker laeuft im Modus '$osType'. Bitte in Docker Desktop auf Linux-Container umschalten." }
& docker compose version *> $null
if ($LASTEXITCODE -ne 0) { throw 'docker compose (v2) fehlt - bitte Docker Desktop aktualisieren.' }
if (-not (Test-Path (Join-Path $stack 'docker-compose.yml'))) { throw "Installationsdateien fehlen: $stack" }
Write-Host '    Docker Desktop mit Linux-Containern: OK'
if ($CheckOnly) { Write-Host 'Nur Pruefung (-CheckOnly) - nichts installiert.'; return }

# ------------------------------------------------------------------ 2. Dateien und Konfiguration
Write-Step "Dateien nach $InstallDir kopieren"
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
Copy-Item (Join-Path $stack 'docker-compose.yml'), (Join-Path $stack 'bootstrap.yml') -Destination $InstallDir -Force

if (-not (Test-Path $envFile)) {
    Write-Step 'Konfiguration mit Zufalls-Geheimnissen erzeugen'
    $keyBytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($keyBytes)
    @(
        '# ENAF-Server - Konfiguration (nur fuer Administratoren lesbar)'
        'ENAF_SEMAPHORE_VERSION="v2.19.17"'
        "ENAF_PORT=`"$Port`""
        'TZ="Europe/Vienna"'
        'SEMAPHORE_ADMIN="admin"'
        'SEMAPHORE_ADMIN_NAME="ENAF Admin"'
        'SEMAPHORE_ADMIN_EMAIL="admin@enaf.local"'
        "SEMAPHORE_ADMIN_PASSWORD=`"$(New-Secret 20)`""
        "SEMAPHORE_ACCESS_KEY_ENCRYPTION=`"$([Convert]::ToBase64String($keyBytes))`""
    ) | Set-Content -Path $envFile -Encoding ascii
    # Nur Administratoren und SYSTEM duerfen die Datei lesen
    & icacls $envFile /inheritance:r /grant:r '*S-1-5-32-544:F' '*S-1-5-18:F' | Out-Null
}

# ------------------------------------------------------------------ 3. Starten
Write-Step 'Semaphore starten (erster Start laedt das Image, ca. 200 MB)'
Invoke-Compose @('up', '-d')
$ok = $false
for ($i = 0; $i -lt 90; $i++) {
    try { if ((Invoke-WebRequest "http://127.0.0.1:$Port/api/ping" -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200) { $ok = $true; break } } catch { }
    Start-Sleep -Seconds 2
}
if (-not $ok) { throw "Semaphore antwortet nicht auf Port $Port (docker compose logs pruefen)." }

# ------------------------------------------------------------------ 4. Projekt einrichten (gleiches Bootstrap wie Linux)
if (-not $NoSetup) {
    Write-Step 'Projekt "ENAF" einrichten'
    $env:ENAF_REPO_URL = $RepoUrl
    $env:ENAF_REPO_BRANCH = $RepoBranch
    $env:ENAF_REPO_USER = $RepoUser
    $env:ENAF_REPO_TOKEN = ''
    if ($RepoUser) {
        $sec = Read-Host -AsSecureString "Token (nur Leserechte) fuer $RepoUser"
        $env:ENAF_REPO_TOKEN = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    }
    try {
        Invoke-Compose @('exec', '-T', '-e', 'ENAF_REPO_URL', '-e', 'ENAF_REPO_BRANCH', '-e', 'ENAF_REPO_USER', '-e', 'ENAF_REPO_TOKEN',
                         '-e', 'ANSIBLE_CALLBACK_RESULT_FORMAT=yaml', 'semaphore',
                         'ansible-playbook', '-i', 'localhost,', '-c', 'local', '/enaf/bootstrap.yml')
    } finally {
        Remove-Item Env:ENAF_REPO_TOKEN -ErrorAction SilentlyContinue
    }
}

$pw = (Get-Content $envFile | Where-Object { $_ -like 'SEMAPHORE_ADMIN_PASSWORD=*' }) -replace '^SEMAPHORE_ADMIN_PASSWORD="?(.*?)"?$', '$1'
Write-Host ''
Write-Host "ENAF-Server laeuft: http://localhost:$Port" -ForegroundColor Green
Write-Host "  Benutzer: admin   Passwort: $pw   (bitte nach der ersten Anmeldung aendern)"
Write-Host "  Konfiguration: $envFile    Deinstallation: .\Uninstall-ENAF.ps1"
