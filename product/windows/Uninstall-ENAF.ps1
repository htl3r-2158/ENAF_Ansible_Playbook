#Requires -RunAsAdministrator
<#
.SYNOPSIS
  ENAF-Server unter Windows entfernen. Standard: Container stoppen und entfernen, Daten (Docker-Volumes)
  und Konfiguration bleiben erhalten. Mit -RemoveData wird ALLES geloescht (Datenbank, Konfiguration).
#>
param(
    [string]$InstallDir = (Join-Path $env:ProgramData 'ENAF'),
    [switch]$RemoveData
)
$ErrorActionPreference = 'Stop'
$envFile = Join-Path $InstallDir 'enaf.env'
$compose = Join-Path $InstallDir 'docker-compose.yml'
if (-not (Test-Path $compose)) { Write-Host "Nicht installiert ($InstallDir)."; return }

$down = @('compose', '--env-file', $envFile, '-f', $compose, 'down')
if ($RemoveData) {
    $answer = Read-Host 'Datenbank, Templates, Verlauf und Konfiguration endgueltig loeschen? (ja/nein)'
    if ($answer -ne 'ja') { Write-Host 'Abgebrochen.'; return }
    $down += '--volumes'
}
& docker @down
if ($RemoveData) { Remove-Item -Recurse -Force $InstallDir; Write-Host 'ENAF-Server samt Daten entfernt.' }
else { Write-Host "ENAF-Server gestoppt und entfernt. Daten und $envFile bleiben erhalten (erneut installieren: Install-ENAF.ps1)." }
