<#
ENAF H1 - Windows-Client fuer Ansible / Semaphore vorbereiten.
Einmal pro PC ausfuehren, in einer PowerShell "Als Administrator":
    powershell -ExecutionPolicy Bypass -File .\Enable-AnsibleWinRM.ps1

Was das Skript macht (mehrfach ausfuehrbar, aendert nur was fehlt):
  1. lokaler User 'ansible', Mitglied der Administratoren, Passwort laeuft nicht ab
     (Passwort = vault_ansible_password in Semaphore)
  2. Remote-Zugriff fuer lokale Admin-Konten erlauben (LocalAccountTokenFilterPolicy = 1)
  3. WinRM-Dienst automatisch starten, HTTPS-Listener auf Port 5986 mit selbstsigniertem Zertifikat
  4. Firewall-Regel fuer TCP 5986 (alle Netzwerkprofile)
  5. Selbsttest und Ausgabe von Rechnername und IP-Adresse (fuer das Inventory)
Protokoll: C:\ENAF\bootstrap.log
Exit-Codes: 0 OK | 20 nicht als Administrator | 21 Passwort leer/ungleich | 22 User | 23 WinRM/Firewall | 24 Selbsttest
#>
[CmdletBinding()]
param(
    [string]$UserName = 'ansible',
    [string[]]$AllowFrom = @('Any'),   # z.B. -AllowFrom 10.40.1.250 = nur der Semaphore-Server darf auf 5986
    [int]$CertYears = 5
)

$ErrorActionPreference = 'Stop'
$LogFile = 'C:\ENAF\bootstrap.log'
New-Item -ItemType Directory -Path (Split-Path -Parent $LogFile) -Force | Out-Null
function Write-Log([string]$Text) {
    $line = '{0}  {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Text
    Write-Host $line
    Add-Content -LiteralPath $LogFile -Value $line
}

# --- 0. Als Administrator gestartet? -------------------------------------------
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Log 'FEHLER: PowerShell mit Rechtsklick > "Als Administrator ausfuehren" starten.'
    exit 20
}
Write-Log "Start auf $env:COMPUTERNAME"

# --- 1. User 'ansible' ------------------------------------------------------------
$pw1 = Read-Host -AsSecureString "Passwort fuer '$UserName' (genau wie vault_ansible_password in Semaphore)"
$pw2 = Read-Host -AsSecureString 'Passwort wiederholen'
function ConvertTo-Plain([Security.SecureString]$s) {
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
}
$p1 = ConvertTo-Plain $pw1; $p2 = ConvertTo-Plain $pw2
$same = ($p1.Length -gt 0) -and ($p1 -ceq $p2)
$p1 = $null; $p2 = $null
if (-not $same) { Write-Log 'FEHLER: Passwort leer oder die beiden Eingaben sind verschieden.'; exit 21 }

try {
    $user = Get-LocalUser -Name $UserName -ErrorAction SilentlyContinue
    if ($user) {
        Set-LocalUser -Name $UserName -Password $pw1 -PasswordNeverExpires $true
        if (-not $user.Enabled) { Enable-LocalUser -Name $UserName }
        Write-Log "User '$UserName' vorhanden - Passwort gesetzt, aktiviert"
    } else {
        New-LocalUser -Name $UserName -Password $pw1 -PasswordNeverExpires -AccountNeverExpires `
                      -Description 'ENAF: Ansible/Semaphore ueber WinRM' | Out-Null
        Write-Log "User '$UserName' angelegt"
    }
    # Administratoren-Gruppe ueber die SID (Name ist sprachabhaengig: Administrators / Administratoren)
    try {
        Add-LocalGroupMember -SID 'S-1-5-32-544' -Member $UserName -ErrorAction Stop
        Write-Log "User '$UserName' zur Gruppe Administratoren hinzugefuegt"
    } catch [Microsoft.PowerShell.Commands.MemberExistsException] {
        Write-Log "User '$UserName' ist bereits Administrator"
    }
} catch {
    Write-Log "FEHLER beim User: $($_.Exception.Message)  (Kennwortrichtlinie? Laenge/Komplexitaet pruefen)"
    exit 22
}

# --- 2.-4. WinRM -----------------------------------------------------------------
try {
    # lokale Admin-Konten bekommen ueber das Netz volle Rechte (sonst "Access denied" trotz Admin)
    New-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' `
                     -Name LocalAccountTokenFilterPolicy -Value 1 -PropertyType DWord -Force | Out-Null
    Write-Log 'LocalAccountTokenFilterPolicy = 1'

    Set-Service -Name WinRM -StartupType Automatic
    Enable-PSRemoting -Force -SkipNetworkProfileCheck | Out-Null
    Set-Item -Path WSMan:\localhost\Service\Auth\Negotiate -Value $true -Force   # NTLM (Ansible: ansible_winrm_transport ntlm)
    Write-Log 'WinRM-Dienst laeuft, Remoting aktiv'

    # HTTPS-Listener: vorhandenen behalten, wenn sein Zertifikat noch existiert und gueltig ist
    $thumb = $null
    $listener = Get-ChildItem WSMan:\localhost\Listener | Where-Object { $_.Keys -contains 'Transport=HTTPS' } | Select-Object -First 1
    if ($listener) {
        $old = (Get-ChildItem "WSMan:\localhost\Listener\$($listener.Name)" | Where-Object { $_.Name -eq 'CertificateThumbprint' }).Value
        $cert = Get-ChildItem Cert:\LocalMachine\My | Where-Object { $_.Thumbprint -eq $old -and $_.NotAfter -gt (Get-Date).AddDays(30) }
        if ($cert) { $thumb = $old; Write-Log "HTTPS-Listener vorhanden (Zertifikat gueltig bis $($cert.NotAfter.ToString('dd.MM.yyyy')))" }
        else { Remove-Item -Path "WSMan:\localhost\Listener\$($listener.Name)" -Recurse -Force; Write-Log 'alter HTTPS-Listener entfernt (Zertifikat fehlt/laeuft ab)' }
    }
    if (-not $thumb) {
        $cert = New-SelfSignedCertificate -DnsName $env:COMPUTERNAME -CertStoreLocation Cert:\LocalMachine\My `
                                          -NotAfter (Get-Date).AddYears($CertYears) -FriendlyName 'ENAF WinRM HTTPS'
        New-Item -Path WSMan:\localhost\Listener -Transport HTTPS -Address * -CertificateThumbPrint $cert.Thumbprint -Force | Out-Null
        Write-Log "HTTPS-Listener auf 5986 angelegt (Zertifikat $($cert.Thumbprint), gueltig $CertYears Jahre)"
    }

    $rule = Get-NetFirewallRule -Name 'ENAF-WinRM-HTTPS' -ErrorAction SilentlyContinue
    if ($rule) {
        Set-NetFirewallRule -Name 'ENAF-WinRM-HTTPS' -Enabled True -Action Allow -Profile Any -RemoteAddress $AllowFrom
    } else {
        New-NetFirewallRule -Name 'ENAF-WinRM-HTTPS' -DisplayName 'ENAF WinRM HTTPS (Ansible, 5986)' -Direction Inbound `
                            -Protocol TCP -LocalPort 5986 -Action Allow -Profile Any -RemoteAddress $AllowFrom | Out-Null
    }
    Write-Log "Firewall: TCP 5986 eingehend erlaubt von $($AllowFrom -join ', ')"
} catch {
    Write-Log "FEHLER bei WinRM/Firewall: $($_.Exception.Message)"
    exit 23
}

# --- 5. Selbsttest + Ausgabe ---------------------------------------------------------
$ok = $false
$c = New-Object System.Net.Sockets.TcpClient
try { $iar = $c.BeginConnect('127.0.0.1', 5986, $null, $null); if ($iar.AsyncWaitHandle.WaitOne(3000)) { $c.EndConnect($iar); $ok = $c.Connected } } catch { } finally { $c.Close() }
if (-not $ok) { Write-Log 'FEHLER: Port 5986 antwortet lokal nicht.'; exit 24 }
Write-Log 'Selbsttest: Port 5986 antwortet'

# IP-Adressen ohne VMware-Workstation-Adapter (VMnet1/VMnet8), Loopback und 169.254.x.x
$ips = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object {
           $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' -and
           (Get-NetAdapter -InterfaceIndex $_.InterfaceIndex -ErrorAction SilentlyContinue).InterfaceDescription -notlike 'VMware Virtual Ethernet Adapter*' })
Write-Host ''
Write-Host '================ FERTIG ================'
Write-Host "Rechnername : $env:COMPUTERNAME"
foreach ($i in $ips) { Write-Host ("IP-Adresse  : {0}/{1}  ({2})" -f $i.IPAddress, $i.PrefixLength, $i.InterfaceAlias) }
Write-Host 'Diese IP als ansible_host ins Inventory eintragen.'
Write-Host '========================================'
Write-Log ("fertig - IP: " + (($ips | ForEach-Object { $_.IPAddress }) -join ', '))
exit 0
