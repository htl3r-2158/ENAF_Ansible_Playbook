# ENAF Ende-zu-Ende-Test: VPCS-Endgeraete ueber die Konsole konfigurieren (NUR fuer Tests - veraendert Geraete!)
# Wird von tests/e2e/e2e_vpcs.yml ueber win_powershell aufgerufen (im Speicher, nichts bleibt am PC).
param(
    [string]$ProjectName,
    [string]$CommandsJson,                 # {"PC-Empfang": ["ip 10.11.5.1/26 10.11.5.62", "save"]}
    [string]$IniGlob = 'C:\Users\*\AppData\Roaming\GNS3\2.2\gns3_server.ini',
    [string]$ControllerUrl = ''
)
$ErrorActionPreference = 'Stop'
if ($Ansible) { $Ansible.Changed = $true }
$result = @{ ok = $false; geraete = @{}; error = '' }
try {
    $api = @{ host = '127.0.0.1'; port = 3080; auth = $false; user = ''; password = '' }
    if ($ControllerUrl) { $base = $ControllerUrl.TrimEnd('/') } else {
        $ini = Get-ChildItem -Path $IniGlob -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if (-not $ini) { throw "Keine gns3_server.ini gefunden" }
        $section = ''
        foreach ($line in Get-Content -LiteralPath $ini.FullName) {
            if ($line -match '^\s*\[(.+)\]\s*$') { $section = $Matches[1]; continue }
            if ($section -ne 'Server') { continue }
            if ($line -match '^\s*([^=#;]+?)\s*=\s*(.*?)\s*$') {
                switch ($Matches[1]) { 'host' { $api.host = $Matches[2] } 'port' { $api.port = [int]$Matches[2] }
                                       'auth' { $api.auth = ($Matches[2] -eq 'True') } 'user' { $api.user = $Matches[2] }
                                       'password' { $api.password = $Matches[2] } }
            }
        }
        if ($api.host -in @('0.0.0.0', '::', 'localhost', '')) { $api.host = '127.0.0.1' }
        $base = "http://$($api.host):$($api.port)"
    }
    $headers = @{}
    if ($api.auth) { $headers.Authorization = 'Basic ' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("$($api.user):$($api.password)")) }
    $projects = foreach ($p in (Invoke-RestMethod "$base/v2/projects" -Headers $headers -UseBasicParsing)) { $p }
    $proj = $projects | Where-Object { $_.name -eq $ProjectName -and $_.status -eq 'opened' } | Select-Object -First 1
    if (-not $proj) { throw "Projekt '$ProjectName' ist nicht geoeffnet" }
    $nodes = foreach ($n in (Invoke-RestMethod "$base/v2/projects/$($proj.project_id)/nodes" -Headers $headers -UseBasicParsing)) { $n }
    $cmds = $CommandsJson | ConvertFrom-Json
    $enc = [Text.Encoding]::ASCII
    foreach ($prop in $cmds.PSObject.Properties) {
        $n = $nodes | Where-Object { $_.name -eq $prop.Name -and $_.node_type -eq 'vpcs' } | Select-Object -First 1
        if (-not $n) { $result.geraete[$prop.Name] = 'nicht gefunden'; continue }
        if ($n.status -ne 'started') { $result.geraete[$prop.Name] = "nicht gestartet ($($n.status))"; continue }
        $chost = [string]$n.console_host; if ($chost -in @('0.0.0.0', '::', '')) { $chost = $api.host }
        $client = New-Object Net.Sockets.TcpClient
        $client.Connect($chost, [int]$n.console)
        $s = $client.GetStream()
        $log = New-Object Text.StringBuilder
        $buf = New-Object byte[] 4096
        function Wait-Prompt([int]$Sec) {
            $deadline = [DateTime]::UtcNow.AddSeconds($Sec); $text = ''
            while ([DateTime]::UtcNow -lt $deadline) {
                if ($s.DataAvailable) {
                    $k = $s.Read($buf, 0, $buf.Length)
                    $text += -join ($buf[0..($k - 1)] | Where-Object { $_ -lt 128 -and $_ -ne 0 } | ForEach-Object { [char]$_ })
                    if ($text -match '>\s*$') { break }
                } else { Start-Sleep -Milliseconds 80 }
            }
            [void]$log.Append($text)
        }
        $b = $enc.GetBytes("`r"); $s.Write($b, 0, $b.Length); Wait-Prompt 10
        foreach ($c in $prop.Value) {
            $b = $enc.GetBytes("$c`r"); $s.Write($b, 0, $b.Length); Wait-Prompt 15
        }
        $client.Close()
        $result.geraete[$prop.Name] = 'ok: ' + (($prop.Value) -join ' | ')
    }
    $result.ok = $true
} catch { $result.error = $_.Exception.Message }
if ($Ansible) { $Ansible.Result = $result } else { $result }
