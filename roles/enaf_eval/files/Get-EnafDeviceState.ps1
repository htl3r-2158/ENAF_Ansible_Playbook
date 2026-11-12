# ENAF Ziel-H6 - Ist-Stand einer GNS3-Topologie am Schueler-PC auslesen (laeuft ueber win_powershell im Speicher)
#
#  1. Zugang zum lokalen GNS3-Server aus gns3_server.ini (wie H2/H3) - Passwort verlaesst den PC nicht
#  2. Projekt (nach Name, sonst das einzige geoeffnete), Nodes und Links ueber die GNS3-API
#  3. pro Geraet PARALLEL ueber die Telnet-Konsole:
#       IOS/IOSv/IOSvL2: show running-config, show ip interface brief, zusaetzliche show-Befehle, Pings
#       VPCS:            show ip, Pings
#     Es werden nur lesende Befehle gesendet (terminal length, show, ping). Die Konsole wird im
#     vorgefundenen Zustand zurueckgelassen (disable / exit, falls wir enable bzw. login gemacht haben).
#  4. Ergebnis als Objekt an Ansible ($Ansible.Result) - auf dem PC wird nichts gespeichert.
param(
    [string]$ProjectName = '',
    [string]$DevicesJson = '[]',          # Geraetenamen; leer = alle Cisco-/VPCS-Geraete
    [string]$CommandsJson = '{}',         # {"SW0": ["show vlan brief"]}, "*" = fuer alle IOS-Geraete
    [string]$PingsJson = '{}',            # {"PC-Empfang": ["10.12.5.129"]}
    [string]$PasswordsJson = '[]',        # Kandidaten fuer Konsolen-/enable-Passwort
    [bool]$CollectConfig = $true,
    [int]$TimeoutSec = 90,
    [int]$Parallel = 6,
    [string]$IniGlob = 'C:\Users\*\AppData\Roaming\GNS3\2.2\gns3_server.ini',
    [string]$ControllerUrl = '',          # nur fuer Tests / zentralen GNS3-Server, sonst aus der ini
    [bool]$IncludeProjectFile = $false    # .gns3-Projektdatei mitliefern (Aufgabe aus Musterloesung erfassen)
)
$ErrorActionPreference = 'Stop'
if ($Ansible) { $Ansible.Changed = $false }
$result = @{ ok = $false; project = ''; project_id = ''; nodes = @(); links = @(); devices = @{}; warnings = @();
             error = ''; time = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss') }

function ConvertFrom-JsonSafe([string]$Text, $Default) {
    if ([string]::IsNullOrWhiteSpace($Text)) { return $Default }
    return ($Text | ConvertFrom-Json)
}

try {
    # ---------------------------------------------------------------- 1. GNS3-Zugang
    $api = @{ host = '127.0.0.1'; port = 3080; auth = $false; user = ''; password = '' }
    if ($ControllerUrl) {
        $base = $ControllerUrl.TrimEnd('/')
    } else {
        $ini = Get-ChildItem -Path $IniGlob -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if (-not $ini) { throw "Keine gns3_server.ini gefunden ($IniGlob) - ist GNS3 auf diesem PC eingerichtet?" }
        $section = ''
        foreach ($line in Get-Content -LiteralPath $ini.FullName) {
            if ($line -match '^\s*\[(.+)\]\s*$') { $section = $Matches[1]; continue }
            if ($section -ne 'Server') { continue }
            if ($line -match '^\s*([^=#;]+?)\s*=\s*(.*?)\s*$') {
                switch ($Matches[1]) {
                    'host'     { $api.host = $Matches[2] }
                    'port'     { $api.port = [int]$Matches[2] }
                    'auth'     { $api.auth = ($Matches[2] -eq 'True') }
                    'user'     { $api.user = $Matches[2] }
                    'password' { $api.password = $Matches[2] }
                }
            }
        }
        if ($api.host -in @('0.0.0.0', '::', 'localhost', '')) { $api.host = '127.0.0.1' }
        $base = "http://$($api.host):$($api.port)"
    }
    $headers = @{}
    if ($api.auth) {
        $pair = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("$($api.user):$($api.password)"))
        $headers.Authorization = "Basic $pair"
    }
    function Get-Gns3([string]$Path) {
        # PowerShell 5.1 gibt ein JSON-Array als EIN Objekt in die Pipeline -> Elemente einzeln ausgeben
        $resp = Invoke-RestMethod -Uri "$base/v2$Path" -Headers $headers -TimeoutSec 20 -UseBasicParsing
        foreach ($item in $resp) { $item }
    }

    # ---------------------------------------------------------------- 2. Projekt, Nodes, Links
    try { $projects = @(Get-Gns3 '/projects') } catch { throw "GNS3-Server $base nicht erreichbar - ist GNS3 geoeffnet? ($($_.Exception.Message))" }
    $opened = @($projects | Where-Object { $_.status -eq 'opened' })
    $proj = $null
    if ($ProjectName) {
        $proj = $opened | Where-Object { $_.name -eq $ProjectName } | Select-Object -First 1
        if (-not $proj) {
            $exists = $projects | Where-Object { $_.name -eq $ProjectName } | Select-Object -First 1
            if ($exists) { throw "Projekt '$ProjectName' existiert, ist aber nicht geoeffnet. Geoeffnet: $(($opened | ForEach-Object name) -join ', ')" }
            throw "Projekt '$ProjectName' nicht gefunden. Geoeffnet: $(($opened | ForEach-Object name) -join ', ')"
        }
    } elseif ($opened.Count -eq 1) {
        $proj = $opened[0]
    } else {
        throw "Kein eindeutiges Projekt: geoeffnet sind $($opened.Count) ($(($opened | ForEach-Object name) -join ', '))"
    }
    $result.project = $proj.name
    $result.project_id = $proj.project_id

    $nodes = @(Get-Gns3 "/projects/$($proj.project_id)/nodes")
    $links = @(Get-Gns3 "/projects/$($proj.project_id)/links")
    if ($IncludeProjectFile) {
        # Projektdatei ueber die Controller-API (funktioniert auch mit entfernter GNS3-VM), roh als UTF-8
        $resp = Invoke-WebRequest -Uri "$base/v2/projects/$($proj.project_id)/files/$([uri]::EscapeDataString($proj.filename))" `
                    -Headers $headers -TimeoutSec 20 -UseBasicParsing
        $result.project_file = [Text.Encoding]::UTF8.GetString($resp.RawContentStream.ToArray())
    }
    foreach ($n in $nodes) {
        $ports = @()
        foreach ($p in @($n.ports)) {
            if ($null -ne $p) { $ports += @{ name = [string]$p.name; short_name = [string]$p.short_name;
                                             adapter_number = [int]$p.adapter_number; port_number = [int]$p.port_number } }
        }
        $result.nodes += @{ name = [string]$n.name; node_id = [string]$n.node_id; node_type = [string]$n.node_type;
                            status = [string]$n.status; ports = $ports }
    }
    foreach ($l in $links) {
        $ends = @()
        foreach ($e in @($l.nodes)) { $ends += @{ node_id = [string]$e.node_id; adapter_number = [int]$e.adapter_number; port_number = [int]$e.port_number } }
        $result.links += @{ nodes = $ends }
    }

    # ---------------------------------------------------------------- 3. Geraete auswaehlen
    $wanted = @(ConvertFrom-JsonSafe $DevicesJson @())
    $commands = ConvertFrom-JsonSafe $CommandsJson (New-Object psobject)
    $pings = ConvertFrom-JsonSafe $PingsJson (New-Object psobject)
    $passwords = @(ConvertFrom-JsonSafe $PasswordsJson @() | Where-Object { $_ })
    $jobs = @()
    foreach ($n in $nodes) {
        if ($wanted.Count -gt 0 -and $wanted -notcontains $n.name) { continue }
        $kind = $null
        if ($n.node_type -in @('qemu', 'dynamips', 'iou')) { $kind = 'ios' }
        elseif ($n.node_type -eq 'vpcs') { $kind = 'vpcs' }
        if (-not $kind) { continue }
        if ($n.status -ne 'started') {
            $result.devices[$n.name] = @{ kind = $kind; ok = $false; error = "nicht gestartet (Status: $($n.status))" }
            continue
        }
        if ($n.console_type -ne 'telnet' -or -not $n.console) {
            $result.devices[$n.name] = @{ kind = $kind; ok = $false; error = "keine Telnet-Konsole ($($n.console_type))" }
            continue
        }
        $chost = [string]$n.console_host
        if ($chost -in @('0.0.0.0', '::', '', 'None')) { $chost = $api.host }
        $cmdList = @(); if ($commands.PSObject.Properties[$n.name]) { $cmdList = @($commands.($n.name)) }
        if ($kind -eq 'ios' -and $commands.PSObject.Properties['*']) { $cmdList = @($cmdList) + @($commands.'*' | Where-Object { $cmdList -notcontains $_ }) }
        $pingList = @(); if ($pings.PSObject.Properties[$n.name]) { $pingList = @($pings.($n.name)) }
        if (-not $CollectConfig -and $pingList.Count -eq 0 -and $cmdList.Count -eq 0) { continue }
        $jobs += @{ name = [string]$n.name; kind = $kind; host = $chost; port = [int]$n.console; commands = $cmdList;
                    pings = $pingList; passwords = $passwords; timeout = $TimeoutSec; config = $CollectConfig }
    }
    foreach ($w in $wanted) {
        if (-not ($nodes | Where-Object { $_.name -eq $w })) {
            $result.devices[$w] = @{ ok = $false; error = 'im GNS3-Projekt nicht vorhanden' }
        }
    }

    # ---------------------------------------------------------------- 4. Konsolen parallel auslesen
    $deviceScript = {
        param($Job)
        $r = @{ kind = $Job.kind; ok = $false; error = ''; config = ''; ip_brief = ''; show_ip = ''; outputs = @{}; pings = @{}; transcript = '' }
        $enc = [System.Text.Encoding]::ASCII
        $script:stream = $null
        $script:log = New-Object System.Text.StringBuilder
        function Send-Line([string]$Text) {
            $b = $enc.GetBytes($Text + "`r"); $script:stream.Write($b, 0, $b.Length); $script:stream.Flush()
        }
        function Read-Until([string]$Pattern, [int]$Seconds) {
            $sb = New-Object System.Text.StringBuilder
            $buf = New-Object byte[] 8192
            $deadline = [DateTime]::UtcNow.AddSeconds($Seconds)
            while ([DateTime]::UtcNow -lt $deadline) {
                if ($script:stream.DataAvailable) {
                    $n = $script:stream.Read($buf, 0, $buf.Length); $i = 0
                    while ($i -lt $n) {
                        $b = $buf[$i]
                        if ($b -eq 255) {                          # Telnet IAC ... ueberspringen
                            if ($i + 1 -ge $n) { break }
                            $c = $buf[$i + 1]
                            if ($c -ge 251 -and $c -le 254) { $i += 3; continue }
                            if ($c -eq 250) { $j = $i + 2; while ($j -lt ($n - 1) -and -not ($buf[$j] -eq 255 -and $buf[$j + 1] -eq 240)) { $j++ }; $i = $j + 2; continue }
                            $i += 2; continue
                        }
                        if ($b -ne 0) { [void]$sb.Append([char]$b) }
                        $i++
                    }
                    $t = $sb.ToString()
                    if ($t -match ' --More-- ?$') { Send-Line ' ' }
                    if ($t -match $Pattern) { break }
                } else { Start-Sleep -Milliseconds 80 }
            }
            $text = $sb.ToString(); [void]$script:log.Append($text)
            return ($text -replace "`r", '')
        }
        function Get-Tail { $a = $script:log.ToString(); return $a.Substring([Math]::Max(0, $a.Length - 300)) }

        $client = $null
        try {
            $client = New-Object System.Net.Sockets.TcpClient
            $ar = $client.BeginConnect($Job.host, $Job.port, $null, $null)
            if (-not $ar.AsyncWaitHandle.WaitOne(5000)) { throw "Konsole $($Job.host):$($Job.port) nicht erreichbar (Timeout)" }
            $client.EndConnect($ar)
            $script:stream = $client.GetStream()

            if ($Job.kind -eq 'vpcs') {
                Send-Line ''
                $t = Read-Until '>\s*$' 15
                if ($t -notmatch '>\s*$') { throw 'Kein VPCS-Prompt' }
                if ($Job.config) {
                    Send-Line 'show ip'
                    $r.show_ip = Read-Until '(?s)MAC.*\n[^\n]*>\s*$' 10
                }
                foreach ($target in $Job.pings) {
                    Send-Line "ping $target -c 3"
                    $out = Read-Until '\n[^\n]*>\s*$' 20
                    $r.pings[[string]$target] = @{ ok = ($out -match 'bytes from'); output = ($out.Trim() -split "`n" | Select-Object -Last 4) -join "`n" }
                }
                $r.ok = $true
            } else {
                # In den privilegierten Modus - Zustand merken, um ihn danach wiederherzustellen
                $deadline = [DateTime]::UtcNow.AddSeconds($Job.timeout)
                $priv = $false; $didEnable = $false; $didLogin = $false; $awaitEnable = $false; $pwIndex = 0; $pwTries = 0
                Send-Line ''
                while (-not $priv -and [DateTime]::UtcNow -lt $deadline) {
                    [void](Read-Until '(\[yes/no\]:|\[yes\]:|Password:|Username:|[>#]|RETURN to get started!?)\s*$' 10)
                    $tail = Get-Tail
                    if     ($tail -match '\[yes/no\]:\s*$')             { Send-Line 'no' }
                    elseif ($tail -match '\[yes\]:\s*$')                { Send-Line '' }
                    elseif ($tail -match 'RETURN to get started!?\s*$') { Send-Line '' }
                    elseif ($tail -match 'Username:\s*$')               { throw 'Konsole verlangt Benutzername (login local) - nicht unterstuetzt' }
                    elseif ($tail -match 'Password:\s*$') {
                        if ($Job.passwords.Count -eq 0) { throw 'Geraet verlangt ein Passwort - keine Passwoerter hinterlegt (Schema "zugang" oder Survey)' }
                        if ($pwTries -ge ($Job.passwords.Count * 2 + 1)) { throw 'Passwort unbekannt - keines der hinterlegten Passwoerter passt' }
                        if (-not $awaitEnable) { $didLogin = $true }
                        Send-Line ([string]$Job.passwords[$pwIndex % $Job.passwords.Count])
                        $pwIndex++; $pwTries++
                    }
                    elseif ($tail -match '\(config[^)]*\)#\s*$')        { Send-Line 'end' }
                    elseif ($tail -match '#\s*$')                        { $priv = $true }
                    elseif ($tail -match '>\s*$')                        { Send-Line 'enable'; $didEnable = $true; $awaitEnable = $true; $pwIndex = 0 }
                    else                                                 { Send-Line '' }
                }
                if (-not $priv) { throw "Kein Prompt innerhalb von $($Job.timeout) s - Geraet bootet noch oder haengt" }
                $prompt = ([regex]::Match((Get-Tail), '([^\r\n]+)#\s*$')).Groups[1].Value
                $pr = '\n' + [regex]::Escape($prompt) + '#\s*$'

                Send-Line 'terminal length 0'; [void](Read-Until $pr 15)
                if ($Job.config) {
                    Send-Line 'show running-config'
                    $raw = Read-Until ('\nend\s*\n+' + [regex]::Escape($prompt) + '#\s*$') 60
                    $m = [regex]::Match($raw, '(?s)((?:Building configuration|Current configuration).*?\nend)(?=\n|$)')
                    if (-not $m.Success) { throw 'show running-config unvollstaendig (Timeout oder unerwartete Ausgabe)' }
                    $r.config = $m.Groups[1].Value
                    Send-Line 'show ip interface brief'; $r.ip_brief = Read-Until $pr 20
                }
                foreach ($cmd in $Job.commands) {
                    if ($cmd -notmatch '^show [A-Za-z0-9 ./:_|-]+$') { $r.outputs[[string]$cmd] = '(abgelehnt: nur show-Befehle)'; continue }
                    Send-Line $cmd; $r.outputs[[string]$cmd] = Read-Until $pr 30
                }
                foreach ($target in $Job.pings) {
                    Send-Line "ping $target repeat 3 timeout 1"
                    $out = Read-Until ('(?s)Success rate is.*\n' + [regex]::Escape($prompt) + '#\s*$') 25
                    $rate = [regex]::Match($out, 'Success rate is (\d+) percent')
                    $r.pings[[string]$target] = @{ ok = ($rate.Success -and [int]$rate.Groups[1].Value -gt 0); output = $rate.Value }
                }
                Send-Line 'terminal no length'; [void](Read-Until $pr 5)
                if ($didEnable) { Send-Line 'disable'; [void](Read-Until '>\s*$' 5) }
                if ($didLogin) { Send-Line 'exit' }
                $r.ok = $true
            }
        } catch {
            $r.error = $_.Exception.Message
        } finally {
            if ($client) { $client.Close() }
            $a = $script:log.ToString()
            $tr = $a.Substring([Math]::Max(0, $a.Length - 600))
            # Passwoerter nie im Transcript zurueckgeben
            foreach ($p in $Job.passwords) { if ($p) { $tr = $tr.Replace([string]$p, '<maskiert>') } }
            $r.transcript = $tr
        }
        return $r
    }

    if ($jobs.Count -gt 0) {
        $pool = [RunspaceFactory]::CreateRunspacePool(1, [Math]::Max(1, [Math]::Min($Parallel, $jobs.Count)))
        $pool.Open()
        $running = @()
        foreach ($job in $jobs) {
            $ps = [PowerShell]::Create(); $ps.RunspacePool = $pool
            [void]$ps.AddScript($deviceScript).AddArgument($job)
            $running += @{ name = $job.name; ps = $ps; handle = $ps.BeginInvoke() }
        }
        foreach ($rj in $running) {
            try {
                $out = $rj.ps.EndInvoke($rj.handle)
                $result.devices[$rj.name] = $out[$out.Count - 1]
            } catch {
                $result.devices[$rj.name] = @{ ok = $false; error = $_.Exception.Message }
            } finally { $rj.ps.Dispose() }
        }
        $pool.Close(); $pool.Dispose()
    }
    $result.ok = $true
} catch {
    $result.error = $_.Exception.Message
}
if ($Ansible) { $Ansible.Result = $result } else { $result }
