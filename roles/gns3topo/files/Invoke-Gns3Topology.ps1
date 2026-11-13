# =============================================================================
# ENAF Ziel-H2 - Topologie ueber die GNS3-API aufbauen / pruefen / entfernen
# Laeuft am Windows-Client (ansible.windows.win_powershell), spricht den lokalen
# GNS3-Server des Desktop-Users an (wie GNS3-Desktop selbst). Die Zugangsdaten liest
# das Skript aus dessen gns3_server.ini - sie verlassen den Client nicht.
# Kompatibel mit Windows PowerShell 5.1 und PowerShell 7.
# =============================================================================
param(
    [Parameter(Mandatory = $true)][string]$PlanJson,
    [ValidateSet('build', 'check', 'remove')][string]$Action = 'build',
    [string]$DesktopUser = '',
    [string]$ConfDir = '',                 # leer = %APPDATA%\GNS3\<ConfVersion> des Desktop-Users
    [string]$ConfVersion = '2.2',
    [string]$ControllerUrl = '',           # leer = aus gns3_server.ini (Standard http://127.0.0.1:3080)
    [string]$ControllerUser = '',
    [string]$ControllerPassword = '',
    [ValidateSet('skip', 'replace', 'fail', 'version')][string]$IfExists = 'skip',
    [string]$ProjectsDir = '',             # leer = projects_path aus gns3_server.ini bzw. <Profil>\GNS3\projects
    [bool]$StartNodes = $false,
    [bool]$CleanupOnError = $true,
    [int]$TimeoutSec = 60
)
$ErrorActionPreference = 'Stop'
$Ansible.Changed = $false
$log = New-Object 'System.Collections.Generic.List[string]'
$warn = New-Object 'System.Collections.Generic.List[string]'
$errs = New-Object 'System.Collections.Generic.List[string]'
$res = [ordered]@{ action = $Action; controller = ''; version = ''; project = ''; project_id = '';
    existed = $false; nodes = 0; links = 0; drawings = 0; started = $false }
function Log([string]$m) { $log.Add($m) }

$plan = $PlanJson | ConvertFrom-Json
$res.project = $plan.project.name

# ---------------------------------------------------------------------------
# Zugang zum lokalen GNS3-Server
# ---------------------------------------------------------------------------
function Get-ServerIni([string]$Dir) {
    $r = @{ port = 3080; host = ''; auth = $false; user = ''; password = ''; projects_path = ''; found = $false }
    $ini = Join-Path $Dir 'gns3_server.ini'
    if (-not (Test-Path -LiteralPath $ini)) { $ini = Join-Path $Dir 'gns3_server.conf' }
    if (-not (Test-Path -LiteralPath $ini)) { return $r }
    $r.found = $true
    $sec = ''
    foreach ($l in [System.IO.File]::ReadAllLines($ini)) {
        if ($l -match '^\s*\[(.+)\]') { $sec = $Matches[1]; continue }
        if ($sec -ne 'Server') { continue }
        if ($l -match '^\s*port\s*=\s*(\d+)') { $r.port = [int]$Matches[1] }
        elseif ($l -match '^\s*host\s*=\s*(.*)$') { $r.host = $Matches[1].Trim() }
        elseif ($l -match '^\s*auth\s*=\s*(\S+)') { $r.auth = $Matches[1] -match '^(true|1|yes)$' }
        elseif ($l -match '^\s*user\s*=\s*(.*)$') { $r.user = $Matches[1].Trim() }
        elseif ($l -match '^\s*password\s*=\s*(.*)$') { $r.password = $Matches[1].Trim() }
        elseif ($l -match '^\s*projects_path\s*=\s*(.*)$') { $r.projects_path = $Matches[1].Trim() }
    }
    return $r
}

if (-not $ControllerUrl) {
    if (-not $ConfDir) {
        if (-not $DesktopUser) { throw 'gns3topo_desktop_user (bzw. gns3vm_desktop_user) ist leer - wessen GNS3 soll verwendet werden?' }
        $prof = @(Get-CimInstance Win32_UserProfile -ErrorAction SilentlyContinue |
                Where-Object { $_.LocalPath -and (Split-Path $_.LocalPath -Leaf) -ieq $DesktopUser }) | Select-Object -First 1
        $home_ = if ($prof) { $prof.LocalPath } else { Join-Path $env:SystemDrive ('Users\' + $DesktopUser) }
        $ConfDir = Join-Path $home_ ('AppData\Roaming\GNS3\' + $ConfVersion)
    }
    $ini = Get-ServerIni $ConfDir
    if (-not $ini.found) { $warn.Add("keine gns3_server.ini in $ConfDir - versuche http://127.0.0.1:3080 ohne Anmeldung") }
    $target = $ini.host
    if (-not $target -or $target -in @('localhost', '0.0.0.0', '::', 'None')) { $target = '127.0.0.1' }
    $ControllerUrl = 'http://{0}:{1}' -f $target, $ini.port
    if ($ini.auth -and -not $ControllerUser) { $ControllerUser = $ini.user; $ControllerPassword = $ini.password }
    # Projektordner = Name der Topologie (statt der Projekt-ID), wie beim Anlegen in GNS3-Desktop
    if (-not $ProjectsDir) {
        if ($ini.projects_path) { $ProjectsDir = $ini.projects_path }
        else { $ProjectsDir = Join-Path (Split-Path (Split-Path (Split-Path (Split-Path $ConfDir)))) 'GNS3\projects' }
    }
}
$script:Base = $ControllerUrl.TrimEnd('/')
$script:Headers = @{ Accept = 'application/json' }
if ($ControllerUser) {
    $tok = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($ControllerUser + ':' + $ControllerPassword))
    $script:Headers.Authorization = 'Basic ' + $tok
}
$res.controller = $script:Base

function Invoke-Gns3([string]$Method, [string]$Path, $Body = $null) {
    $p = @{ Uri = $script:Base + '/v2' + $Path; Method = $Method; Headers = $script:Headers; TimeoutSec = $TimeoutSec; UseBasicParsing = $true }
    if ($null -ne $Body) {
        $p.Body = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Depth 30 -Compress))
        $p.ContentType = 'application/json; charset=utf-8'
    }
    try {
        $r = Invoke-RestMethod @p
        # JSON-Listen einzeln ausgeben (Invoke-RestMethod liefert sie sonst als EIN Objekt)
        if ($r -is [System.Array]) { foreach ($i in $r) { $i }; return }
        return $r
    }
    catch {
        $detail = $null
        if ($_.ErrorDetails -and $_.ErrorDetails.Message) { $detail = $_.ErrorDetails.Message }
        elseif ($_.Exception.Response -and ($_.Exception.Response | Get-Member -Name GetResponseStream)) {
            try { $detail = (New-Object IO.StreamReader($_.Exception.Response.GetResponseStream())).ReadToEnd() } catch { }
        }
        if ($detail) { try { $j = $detail | ConvertFrom-Json; if ($j.message) { $detail = $j.message } } catch { } }
        $code = ''
        if ($_.Exception.Response) { try { $code = [int]$_.Exception.Response.StatusCode } catch { } }
        $hint = ''
        if ($code -eq 401) { $hint = ' (Anmeldung abgelehnt: Benutzer/Passwort des lokalen GNS3-Servers pruefen)' }
        throw ('{0} {1} -> {2} {3}{4}' -f $Method, $Path, $_.Exception.Message, $detail, $hint).Trim()
    }
}

function Normalize-Port([string]$n) {
    $n = $n.ToLower().Replace(' ', '')
    foreach ($pair in @(@('tengigabitethernet', 'te'), @('gigabitethernet', 'gi'), @('fastethernet', 'fa'), @('ethernet', 'e'), @('serial', 's'))) {
        if ($n.StartsWith($pair[0])) { return $pair[1] + $n.Substring($pair[0].Length) }
    }
    return $n
}

function Resolve-Port($node, [string]$port) {
    if ($port -match '^@(\d+)/(\d+)$') { return @{ adapter_number = [int]$Matches[1]; port_number = [int]$Matches[2] } }
    $want = Normalize-Port $port
    foreach ($p in @($node.ports)) {
        if ((Normalize-Port $p.name) -eq $want -or ($p.short_name -and (Normalize-Port $p.short_name) -eq $want)) {
            return @{ adapter_number = [int]$p.adapter_number; port_number = [int]$p.port_number }
        }
    }
    $have = (@($node.ports) | ForEach-Object { $_.name }) -join ', '
    throw "Port '$port' gibt es an '$($node.name)' nicht (vorhanden: $have). Passt das Template zum Typ?"
}

$projectId = $null
$createdHere = $false
try {
    # --- Verbindung --------------------------------------------------------------
    $ver = Invoke-Gns3 GET '/version'
    $res.version = [string]$ver.version
    Log ("GNS3-Server {0} erreichbar ({1})" -f $res.version, $script:Base)

    $projects = @(Invoke-Gns3 GET '/projects')
    $existing = @($projects | Where-Object { $_.name -eq $plan.project.name }) | Select-Object -First 1
    $res.existed = [bool]$existing

    if ($Action -eq 'remove') {
        if ($existing) {
            Invoke-Gns3 DELETE ('/projects/' + $existing.project_id) | Out-Null
            $Ansible.Changed = $true
            Log "Projekt '$($plan.project.name)' geloescht"
        } else { Log "Projekt '$($plan.project.name)' gibt es nicht - nichts zu tun" }
        return
    }

    # --- Server (local / GNS3 VM) verbunden? ---------------------------------------
    $computes = @(Invoke-Gns3 GET '/computes')
    foreach ($cid in @($plan.computes)) {
        $c = @($computes | Where-Object { $_.compute_id -eq $cid }) | Select-Object -First 1
        if (-not $c) { $errs.Add("Server '$cid' ist in GNS3 nicht eingetragen (fuer 'vm': zuerst H1 ausfuehren)") }
        elseif (-not $c.connected) { $errs.Add("Server '$cid' ist nicht verbunden (GNS3 offen? GNS3 VM gruen? -> H1)") }
        else { Log "Server '$cid' verbunden ($($c.host))" }
    }

    # --- Templates -------------------------------------------------------------------
    $templates = @(Invoke-Gns3 GET '/templates')
    $tid = @{}
    foreach ($tn in @($plan.templates)) {
        $t = @($templates | Where-Object { $_.name -ceq $tn }) | Select-Object -First 1
        if (-not $t) { $t = @($templates | Where-Object { $_.name -eq $tn }) | Select-Object -First 1 }
        if ($t) { $tid[$tn] = [string]$t.template_id; Log "Template '$tn' gefunden" }
        else {
            $avail = (@($templates | Sort-Object name | ForEach-Object { $_.name }) -join ' | ')
            $errs.Add("Template '$tn' fehlt in GNS3. Vorhanden: $avail")
        }
    }

    if ($existing) {
        $msg = "Projekt '$($plan.project.name)' gibt es schon"
        if ($Action -eq 'check') { $warn.Add("$msg - beim Aufbau gilt gns3topo_if_exists=$IfExists") }
        elseif ($IfExists -eq 'fail') { $errs.Add("$msg. Zuerst sichern (Backup) und mit H2_Delete_Topologie loeschen - oder beim Aufbau 'als neue Version (_2.0)' waehlen.") }
        elseif ($IfExists -eq 'skip' -and $errs.Count -eq 0) { Log "$msg - bleibt unveraendert (gns3topo_if_exists=skip)"; $res.project_id = [string]$existing.project_id; return }
    }
    if ($errs.Count -gt 0 -or $Action -eq 'check') {
        if ($Action -eq 'check') { Log ('Pruefung beendet: ' + $plan.summary) }
        return
    }

    if ($existing -and $IfExists -eq 'version') {
        # neue Version anlegen: <Name>_2.0, <Name>_3.0, ... (erster freier Name)
        # Achtung: nicht $base nennen - $script:Base ist die Server-URL (PowerShell unterscheidet keine Gross-/Kleinschreibung)
        $origName = [string]$plan.project.name
        $v = 2
        while (@($projects | Where-Object { $_.name -eq ('{0}_{1}.0' -f $origName, $v) }).Count -gt 0 -or
            ($ProjectsDir -and (Test-Path -LiteralPath (Join-Path $ProjectsDir ('{0}_{1}.0' -f $origName, $v))))) { $v++ }
        $plan.project.name = '{0}_{1}.0' -f $origName, $v
        $res.project = $plan.project.name
        Log "Projekt '$origName' gibt es schon - lege neue Version '$($plan.project.name)' an"
    }

    if ($existing -and $IfExists -eq 'replace') {
        Invoke-Gns3 DELETE ('/projects/' + $existing.project_id) | Out-Null
        $Ansible.Changed = $true
        Log "vorhandenes Projekt geloescht (gns3topo_if_exists=replace)"
    }

    # --- Projekt ---------------------------------------------------------------------
    $projBody = @{}
    foreach ($p in $plan.project.PSObject.Properties) { $projBody[$p.Name] = $p.Value }
    if ($ProjectsDir) {
        $projBody.path = Join-Path $ProjectsDir ([string]$plan.project.name)
        if (Test-Path -LiteralPath $projBody.path) {
            throw "Ordner '$($projBody.path)' gibt es schon (Projekt nicht in GNS3 geladen?). Zuerst sichern/loeschen oder als neue Version aufbauen."
        }
    }
    $proj = Invoke-Gns3 POST '/projects' $projBody
    $projectId = [string]$proj.project_id
    $createdHere = $true
    $Ansible.Changed = $true
    $res.project_id = $projectId
    Log "Projekt angelegt: $($proj.name) (Ordner: $($proj.path))"

    # --- Geraete -----------------------------------------------------------------------
    foreach ($n in @($plan.nodes)) {
        $node = Invoke-Gns3 POST ("/projects/$projectId/templates/" + $tid[$n.template]) @{ x = $n.x; y = $n.y; compute_id = $n.compute_id; name = $n.name }
        # GNS3 vergibt Namen nach dem Namensschema des Templates (z.B. PC1) -> hier gezielt setzen
        Invoke-Gns3 PUT "/projects/$projectId/nodes/$($node.node_id)" $n.update | Out-Null
        $res.nodes++
    }
    Log "$($res.nodes) Geraete angelegt"

    # --- Verbindungen --------------------------------------------------------------------
    $nodes = @{}
    foreach ($n in @(Invoke-Gns3 GET "/projects/$projectId/nodes")) { $nodes[[string]$n.name] = $n }
    foreach ($l in @($plan.links)) {
        $na = $nodes[[string]$l.a.node]; $nb = $nodes[[string]$l.b.node]
        try {
            $pa = Resolve-Port $na $l.a.port; $pb = Resolve-Port $nb $l.b.port
            $body = @{ nodes = @(
                    @{ node_id = $na.node_id; adapter_number = $pa.adapter_number; port_number = $pa.port_number },
                    @{ node_id = $nb.node_id; adapter_number = $pb.adapter_number; port_number = $pb.port_number }) }
            if ($l.link_style) { $body.link_style = $l.link_style }
            Invoke-Gns3 POST "/projects/$projectId/links" $body | Out-Null
        }
        catch { throw ("Verbindung {0} {1} <-> {2} {3}: {4}" -f $l.a.node, $l.a.port, $l.b.node, $l.b.port, $_.Exception.Message) }
        $res.links++
    }
    Log "$($res.links) Verbindungen angelegt"

    # --- Texte / Formen ------------------------------------------------------------------
    foreach ($d in @($plan.drawings)) {
        Invoke-Gns3 POST "/projects/$projectId/drawings" $d | Out-Null
        $res.drawings++
    }
    if ($res.drawings) { Log "$($res.drawings) Texte/Formen angelegt" }

    # --- Kontrolle: Ist-Stand in GNS3 == Bauplan? ------------------------------------------
    $isNodes = @(Invoke-Gns3 GET "/projects/$projectId/nodes")
    $isLinks = @(Invoke-Gns3 GET "/projects/$projectId/links")
    $isDraw = @(Invoke-Gns3 GET "/projects/$projectId/drawings")
    foreach ($n in @($plan.nodes)) {
        $i = @($isNodes | Where-Object { $_.name -ceq $n.name }) | Select-Object -First 1
        if (-not $i) { $errs.Add("Kontrolle: Geraet $($n.name) fehlt") }
        elseif ([int]$i.x -ne [int]$n.x -or [int]$i.y -ne [int]$n.y) { $errs.Add("Kontrolle: $($n.name) steht auf $($i.x)/$($i.y) statt $($n.x)/$($n.y)") }
    }
    if ($isNodes.Count -ne @($plan.nodes).Count) { $errs.Add("Kontrolle: $($isNodes.Count) Geraete im Projekt, Soll $(@($plan.nodes).Count)") }
    if ($isLinks.Count -ne @($plan.links).Count) { $errs.Add("Kontrolle: $($isLinks.Count) Verbindungen im Projekt, Soll $(@($plan.links).Count)") }
    if ($isDraw.Count -ne @($plan.drawings).Count) { $errs.Add("Kontrolle: $($isDraw.Count) Zeichnungen im Projekt, Soll $(@($plan.drawings).Count)") }
    if ($errs.Count -gt 0) { throw 'Kontrolle nach dem Aufbau fehlgeschlagen' }
    Log 'Kontrolle OK: Geraete, Positionen, Verbindungen und Zeichnungen wie im Bauplan'

    if ($StartNodes) {
        Invoke-Gns3 POST "/projects/$projectId/nodes/start" @{} | Out-Null
        $res.started = $true
        Log 'alle Geraete gestartet (IOSv braucht ca. 2 Minuten zum Booten)'
    }
}
catch {
    $errs.Add($_.Exception.Message)
    if ($createdHere -and $projectId -and $CleanupOnError) {
        try { Invoke-Gns3 DELETE "/projects/$projectId" | Out-Null; Log 'halb aufgebautes Projekt wieder geloescht (gns3topo_cleanup_on_error)' }
        catch { $warn.Add("Aufraeumen fehlgeschlagen: $($_.Exception.Message)") }
    }
}
finally {
    $res.log = @($log)
    $res.warnings = @($warn)
    $res.errors = @($errs)
    $Ansible.Result = $res
    if ($errs.Count -gt 0) { $Ansible.Failed = $true }
}
