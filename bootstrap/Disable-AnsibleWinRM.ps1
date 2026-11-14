<#
ENAF H1 - Gegenstueck zu Enable-AnsibleWinRM.ps1: macht die Vorbereitung eines PCs rueckgaengig.
Lokal am PC in einer PowerShell "Als Administrator" ausfuehren (NICHT ueber Ansible/WinRM - das wuerde
die eigene Verbindung kappen):

    powershell -ExecutionPolicy Bypass -File .\Disable-AnsibleWinRM.ps1              # nur ENAF-Teile entfernen
    powershell -ExecutionPolicy Bypass -File .\Disable-AnsibleWinRM.ps1 -FullReset   # zusaetzlich WinRM ganz aus
    powershell -ExecutionPolicy Bypass -File .\Disable-AnsibleWinRM.ps1 -WhatIf      # nur anzeigen, nichts aendern

Standard (sicher, beruehrt nichts, was evtl. schon vorher da war):
  1. HTTPS-Listener auf 5986 entfernen
  2. Zertifikat 'ENAF WinRM HTTPS' loeschen
  3. Firewall-Regel 'ENAF-WinRM-HTTPS' loeschen
  4. Registry-Wert LocalAccountTokenFilterPolicy entfernen (Windows-Standard: nicht vorhanden)
  5. User 'ansible' samt Benutzerprofil (C:\Users\ansible) loeschen
Mit -FullReset zusaetzlich (Windows-Client-Standard wiederherstellen):
  6. Disable-PSRemoting, HTTP-Listener 5985 entfernen, WinRM-Firewallregeln aus, WinRM-Dienst stoppen + "Manuell"
     -> nur verwenden, wenn WinRM am PC sonst fuer nichts gebraucht wird (z. B. Schulverwaltung fragen)!
Nicht geloescht: C:\ENAF (enthaelt evtl. Backups) - nur der Eintrag im bootstrap.log wird ergaenzt.
Protokoll: C:\ENAF\bootstrap.log
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$UserName = 'ansible',
    [switch]$FullReset
)

$ErrorActionPreference = 'Stop'
$LogFile = 'C:\ENAF\bootstrap.log'
New-Item -ItemType Directory -Path (Split-Path -Parent $LogFile) -Force -WhatIf:$false | Out-Null
function Write-Log([string]$Text) {
    $line = '{0}  {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Text
    Write-Host $line
    Add-Content -LiteralPath $LogFile -Value $line -WhatIf:$false
}

# --- 0. Als Administrator gestartet? -------------------------------------------
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host 'FEHLER: PowerShell mit Rechtsklick > "Als Administrator ausfuehren" starten.'
    exit 20
}
Write-Log "RUECKBAU Start auf $env:COMPUTERNAME (FullReset: $FullReset)"
$fehler = 0

# --- 1. HTTPS-Listener 5986 ------------------------------------------------------
try {
    $thumbs = @()
    $listeners = @(Get-ChildItem WSMan:\localhost\Listener -ErrorAction SilentlyContinue |
                   Where-Object { $_.Keys -contains 'Transport=HTTPS' })
    foreach ($l in $listeners) {
        $thumbs += (Get-ChildItem "WSMan:\localhost\Listener\$($l.Name)" | Where-Object { $_.Name -eq 'CertificateThumbprint' }).Value
        if ($PSCmdlet.ShouldProcess($l.Name, 'HTTPS-Listener entfernen')) {
            Remove-Item -Path "WSMan:\localhost\Listener\$($l.Name)" -Recurse -Force
            Write-Log "HTTPS-Listener entfernt ($($l.Name))"
        }
    }
    if (-not $listeners) { Write-Log 'kein HTTPS-Listener vorhanden' }
} catch { Write-Log "FEHLER beim Listener: $($_.Exception.Message)"; $fehler++ }

# --- 2. Zertifikat ----------------------------------------------------------------
try {
    $certs = @(Get-ChildItem Cert:\LocalMachine\My | Where-Object { $_.FriendlyName -eq 'ENAF WinRM HTTPS' })
    foreach ($c in $certs) {
        if ($PSCmdlet.ShouldProcess($c.Thumbprint, 'Zertifikat loeschen')) {
            Remove-Item -Path "Cert:\LocalMachine\My\$($c.Thumbprint)" -Force
            Write-Log "Zertifikat entfernt ($($c.Thumbprint))"
        }
    }
    if (-not $certs) { Write-Log "kein Zertifikat 'ENAF WinRM HTTPS' vorhanden" }
} catch { Write-Log "FEHLER beim Zertifikat: $($_.Exception.Message)"; $fehler++ }

# --- 3. Firewall-Regel ------------------------------------------------------------
try {
    if (Get-NetFirewallRule -Name 'ENAF-WinRM-HTTPS' -ErrorAction SilentlyContinue) {
        if ($PSCmdlet.ShouldProcess('ENAF-WinRM-HTTPS', 'Firewall-Regel loeschen')) {
            Remove-NetFirewallRule -Name 'ENAF-WinRM-HTTPS'
            Write-Log 'Firewall-Regel ENAF-WinRM-HTTPS entfernt'
        }
    } else { Write-Log 'Firewall-Regel ENAF-WinRM-HTTPS nicht vorhanden' }
} catch { Write-Log "FEHLER bei der Firewall: $($_.Exception.Message)"; $fehler++ }

# --- 4. LocalAccountTokenFilterPolicy ----------------------------------------------
try {
    $key = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System'
    if ($null -ne (Get-ItemProperty -Path $key -Name LocalAccountTokenFilterPolicy -ErrorAction SilentlyContinue)) {
        if ($PSCmdlet.ShouldProcess('LocalAccountTokenFilterPolicy', 'Registry-Wert entfernen')) {
            Remove-ItemProperty -Path $key -Name LocalAccountTokenFilterPolicy
            Write-Log 'LocalAccountTokenFilterPolicy entfernt (Windows-Standard)'
        }
    } else { Write-Log 'LocalAccountTokenFilterPolicy nicht gesetzt' }
} catch { Write-Log "FEHLER bei der Registry: $($_.Exception.Message)"; $fehler++ }

# --- 6. (optional) WinRM ganz zuruecksetzen - vor dem User, damit keine Sitzung das Profil sperrt
if ($FullReset) {
    try {
        if ($PSCmdlet.ShouldProcess('WinRM', 'Remoting deaktivieren, HTTP-Listener entfernen, Dienst stoppen')) {
            Disable-PSRemoting -Force -WarningAction SilentlyContinue
            Get-ChildItem WSMan:\localhost\Listener -ErrorAction SilentlyContinue |
                Where-Object { $_.Keys -contains 'Transport=HTTP' } |
                ForEach-Object { Remove-Item -Path "WSMan:\localhost\Listener\$($_.Name)" -Recurse -Force }
            # Regelnamen sind sprachunabhaengig (Anzeigename waere "Windows-Remoteverwaltung")
            Get-NetFirewallRule -Name 'WINRM-HTTP-In-TCP*' -ErrorAction SilentlyContinue | Disable-NetFirewallRule
            Stop-Service -Name WinRM -Force
            Set-Service -Name WinRM -StartupType Manual
            Write-Log 'WinRM: Remoting aus, HTTP-Listener entfernt, Firewallregeln aus, Dienst gestoppt (Manuell)'
        }
    } catch { Write-Log "FEHLER beim WinRM-Reset: $($_.Exception.Message)"; $fehler++ }
}

# --- 5. User 'ansible' und sein Profil ------------------------------------------------
try {
    $user = Get-LocalUser -Name $UserName -ErrorAction SilentlyContinue
    if ($user) {
        $sid = $user.SID.Value
        if ($PSCmdlet.ShouldProcess($UserName, 'User und Profil loeschen')) {
            Remove-LocalUser -Name $UserName
            Write-Log "User '$UserName' geloescht"
            $prof = Get-CimInstance Win32_UserProfile | Where-Object { $_.SID -eq $sid }
            if ($prof) {
                try { $prof | Remove-CimInstance; Write-Log "Profil $($prof.LocalPath) geloescht" }
                catch { Write-Log "WARNUNG: Profil $($prof.LocalPath) konnte nicht geloescht werden (noch angemeldet? nach Neustart erneut ausfuehren)"; $fehler++ }
            }
        }
    } else { Write-Log "User '$UserName' nicht vorhanden" }
} catch { Write-Log "FEHLER beim User: $($_.Exception.Message)"; $fehler++ }

# --- Ergebnis -----------------------------------------------------------------------
Write-Host ''
if ($fehler -eq 0) {
    Write-Log 'RUECKBAU fertig - ohne Fehler'
    exit 0
} else {
    Write-Log "RUECKBAU fertig - $fehler Fehler/Warnungen (siehe oben)"
    exit 1
}
