# Registers QuFin's three scheduled tasks for the signed-in user. Safe to run again.
#   refresh   at sign-in and every 15 minutes: starts the watcher if it is not running
#   backup    every day at 03:00 (or as soon as the computer is on)
#   check     every day at 09:00; it stops reading sources after 90 minutes (source_check.BUDGET)
$ErrorActionPreference = 'Stop'
$api = Split-Path $PSScriptRoot -Parent
$python = Join-Path $api '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "No Python environment at $python. Run 'uv sync' first." }

function Register-QuFinTask($Name, $Command, $Log, $Triggers, $Limit, $Description, [switch]$Windowless) {
    $run = "Set-Location '$api'; `$env:PYTHONPATH='.'; & '$python' -m app.cli $Command *>> '$api\$Log'; exit `$LASTEXITCODE"
    $shell = "-NoProfile -WindowStyle Hidden -Command `"$run`""
    # Where Windows Terminal is the default, a hidden start still opens a terminal window, and closing
    # it ends the program. `conhost --headless` opens none, but reports exit code 0 whatever happened:
    # only for the watcher, whose heartbeat tells QuFin when it stops.
    $action = if ($Windowless) { New-ScheduledTaskAction -Execute 'conhost.exe' -Argument "--headless powershell.exe $shell" }
    else { New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $shell }
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit $Limit
    Register-ScheduledTask -TaskName $Name -Action $action -Trigger $Triggers -Settings $settings `
        -Description $Description -Force | Out-Null
}

$logon = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
# No end date: the repetition goes on for good. A running watcher makes the extra starts no-ops.
$quarter = New-ScheduledTaskTrigger -Once -At (Get-Date).Date -RepetitionInterval (New-TimeSpan -Minutes 15)

Register-QuFinTask 'QuFin data refresh' 'refresh --watch' 'refresh-watch.log' @($logon, $quarter) `
    ([TimeSpan]::Zero) 'QuFin refresh watcher: started at sign-in and, if it has stopped, every 15 minutes.' -Windowless
Register-QuFinTask 'QuFin daily backup' 'backup' 'backup.log' (New-ScheduledTaskTrigger -Daily -At '03:00') `
    (New-TimeSpan -Minutes 30) 'QuFin database backup, checked and compressed.'
Register-QuFinTask 'QuFin daily check' 'daily-check --notify' 'daily-check.log' (New-ScheduledTaskTrigger -Daily -At '09:00') `
    (New-TimeSpan -Hours 2) 'QuFin doctor and source check, independent of the data refresh (rule 36)'
Get-ScheduledTask -TaskName 'QuFin*' | Get-ScheduledTaskInfo | Select-Object TaskName, LastRunTime, NextRunTime
