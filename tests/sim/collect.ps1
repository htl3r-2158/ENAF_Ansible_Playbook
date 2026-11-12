# Testhilfe: Get-EnafDeviceState.ps1 gegen den Simulator laufen lassen und das Ergebnis als JSON speichern.
# Parameter kommen aus Umgebungsvariablen (vermeidet Probleme mit JSON-Quoting auf der Kommandozeile).
#   ENAF_SIM_URL, ENAF_OUT, ENAF_PASSWORDS, ENAF_PINGS, ENAF_COMMANDS, ENAF_CONFIG (true/false), ENAF_PROJECT,
#   ENAF_PROJECTFILE (true = .gns3-Datei mitliefern)
$script = Join-Path $PSScriptRoot '..\..\roles\enaf_eval\files\Get-EnafDeviceState.ps1'
$cfg = $true
if ($env:ENAF_CONFIG -eq 'false') { $cfg = $false }
$project = 'PLF_Vorbereitung_NovaTech'
if ($env:ENAF_PROJECT) { $project = $env:ENAF_PROJECT }
$r = & $script -ProjectName $project -ControllerUrl $env:ENAF_SIM_URL `
    -PasswordsJson ($env:ENAF_PASSWORDS | ForEach-Object { if ($_) { $_ } else { '[]' } }) `
    -PingsJson ($env:ENAF_PINGS | ForEach-Object { if ($_) { $_ } else { '{}' } }) `
    -CommandsJson ($env:ENAF_COMMANDS | ForEach-Object { if ($_) { $_ } else { '{}' } }) `
    -CollectConfig $cfg -TimeoutSec 20 -IncludeProjectFile ($env:ENAF_PROJECTFILE -eq 'true')
$r | ConvertTo-Json -Depth 10 | Out-File -Encoding utf8 $env:ENAF_OUT
