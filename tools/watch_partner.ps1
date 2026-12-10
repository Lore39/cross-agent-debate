<#
Test aid, not part of the plugin: watch the debate server and its partner CLI live.
Shows which apps are open, every process of a running debate (RAM, CPU, disk) and flags a partner
left running after its server is gone. Each start and stop also goes to watch_partner.log next to this file. macOS, Linux: use watch_partner.py.

Run:   powershell -ExecutionPolicy Bypass -File .\tools\watch_partner.ps1
Stop:  Ctrl+C
#>
param([int]$Seconds = 0)  # 0 = until Ctrl+C

$log = Join-Path $PSScriptRoot 'watch_partner.log'
$tracked = @{}  # "pid@creation" -> info; kept after the server dies, so an orphaned partner stays visible
$events = @()
$t0 = Get-Date

function Add-Event([string]$text) {
    $line = '{0:HH:mm:ss}  {1}' -f (Get-Date), $text
    Add-Content -Path $log -Value $line -Encoding UTF8
    $script:events = @(@($line) + $script:events | Select-Object -First 12)
}

Add-Event '--- monitor avviato ---'
while ($Seconds -eq 0 -or ((Get-Date) - $t0).TotalSeconds -lt $Seconds) {
    $all = @(Get-CimInstance Win32_Process)
    $byPid = @{}
    $kids = @{}
    foreach ($p in $all) {
        $byPid[[int]$p.ProcessId] = $p
        $parent = [int]$p.ParentProcessId
        if (-not $kids.ContainsKey($parent)) { $kids[$parent] = New-Object System.Collections.ArrayList }
        [void]$kids[$parent].Add($p)
    }

    # Server: uv / cross-debate.exe / python running it. Everything started below it belongs to the debate.
    $queue = New-Object System.Collections.Queue
    foreach ($p in $all) {
        if ($p.CommandLine -match 'cross-debate(\.exe)?("|\s|$)' -and $p.Name -match '^(uv|uvx|cross-debate|python|pythonw)\.exe$') {
            $queue.Enqueue(@($p, 'server'))
        }
    }
    while ($queue.Count) {
        $p, $role = $queue.Dequeue()
        $key = "$($p.ProcessId)@$($p.CreationDate)"
        if (-not $tracked.ContainsKey($key)) {
            $tracked[$key] = @{ Pid = [int]$p.ProcessId; Name = $p.Name; Role = $role; Since = Get-Date }
            Add-Event ('AVVIO  {0,-7} {1} (PID {2})' -f $role, $p.Name, $p.ProcessId)
        }
        if ($kids.ContainsKey([int]$p.ProcessId)) {
            foreach ($c in $kids[[int]$p.ProcessId]) {
                $childRole = 'figlio'  # whatever the partner starts: node, its tools, MCP servers...
                if ($role -eq 'server') {
                    if ($c.CommandLine -match 'cross-debate' -and $c.Name -match '^(uv|uvx|cross-debate|python|pythonw)\.exe$') { $childRole = 'server' }
                    elseif ($c.Name -notmatch '^(conhost|git)\.exe$') { $childRole = 'partner' }
                }
                $queue.Enqueue(@($c, $childRole))
            }
        }
    }

    $now = Get-Date
    $rows = @()
    foreach ($key in @($tracked.Keys)) {
        $t = $tracked[$key]
        $p = $byPid[$t.Pid]
        if (-not $p -or "$($p.ProcessId)@$($p.CreationDate)" -ne $key) {
            Add-Event ('FINE   {0,-7} {1} (PID {2}) dopo {3:N0} s' -f $t.Role, $t.Name, $t.Pid, ($now - $t.Since).TotalSeconds)
            $tracked.Remove($key)
            continue
        }
        $rows += [pscustomobject]@{
            Ruolo        = $t.Role
            Nome         = $p.Name
            PID          = $p.ProcessId
            'Vivo (s)'   = [int]($now - $t.Since).TotalSeconds
            'RAM MB'     = [math]::Round($p.WorkingSetSize / 1MB)
            'CPU s'      = [math]::Round(($p.UserModeTime + $p.KernelModeTime) / 1e7, 1)
            'Letti MB'   = [math]::Round($p.ReadTransferCount / 1MB, 1)
            'Scritti MB' = [math]::Round($p.WriteTransferCount / 1MB, 1)
            Stato        = $(if ($byPid.ContainsKey([int]$p.ParentProcessId)) { 'ok' } else { 'ORFANO' })
        }
    }

    $claudeApp = @($all | Where-Object { $_.Name -eq 'claude.exe' -and $_.ExecutablePath -match 'WindowsApps' }).Count
    $agyApp = @($all | Where-Object { $_.Name -match 'antigravity' }).Count
    $state = { param($n) if ($n) { "APERTA ($n processi)" } else { 'chiusa' } }

    Clear-Host
    Write-Host ('Monitor dibattito  {0:HH:mm:ss}   (Ctrl+C per uscire, log: watch_partner.log)' -f $now)
    Write-Host ('Claude Desktop: {0}    Antigravity: {1}' -f (& $state $claudeApp), (& $state $agyApp))
    Write-Host ''
    if ($rows.Count) {
        $rows | Sort-Object Ruolo, PID | Format-Table -AutoSize | Out-String -Width 160 | Write-Host
        $orphans = @($rows | Where-Object { $_.Stato -eq 'ORFANO' }).Count
        if ($orphans) { Write-Host "ATTENZIONE: $orphans processi del dibattito sono ancora vivi senza il loro padre." -ForegroundColor Red }
    } else {
        Write-Host 'Nessun dibattito in corso.' -ForegroundColor Green
    }
    Write-Host ''
    Write-Host 'Ultimi eventi:'
    $events | ForEach-Object { Write-Host "  $_" }
    Start-Sleep -Seconds 1
}
