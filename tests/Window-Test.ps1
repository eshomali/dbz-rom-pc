param([string]$RunName = 'window', [switch]$TrilogyLab, [switch]$LegacyTrials, [string]$EraTest, [switch]$LegacyOne, [string]$LegacyTwo)
if (([int]$TrilogyLab.IsPresent + [int]$LegacyTrials.IsPresent + [int]([bool]$EraTest) + [int]$LegacyOne.IsPresent + [int]([bool]$LegacyTwo)) -gt 1) { throw 'Choose one launcher.' }
$wrapped = $TrilogyLab -or $LegacyTrials -or [bool]$EraTest -or $LegacyOne -or [bool]$LegacyTwo
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$here=Join-Path $root "checks\interactive"
$engine=Join-Path $root 'bin\buus-fury.exe'
$profileDir=Join-Path $here "profiles\$RunName"
$outdir=Join-Path $here $RunName
if ($RunName -notmatch '^[a-z]+[a-z0-9-]*$' -or (Test-Path -LiteralPath $profileDir) -or (Test-Path -LiteralPath $outdir)) {throw 'Choose a fresh profile.'}
New-Item -ItemType Directory -Path $profileDir,$outdir | Out-Null
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class GameTest {
  [StructLayout(LayoutKind.Sequential)] public struct Rect { public int left,top,right,bottom; }
  [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hwnd, out Rect rect);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hwnd, IntPtr dc, uint flags);
  [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
  [DllImport("user32.dll")] public static extern bool PostMessageW(IntPtr hwnd, uint msg, IntPtr key, IntPtr state);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
}
"@
function Start-PlaytestGame([string]$Label, [string[]]$ModeArgs) {
    $targetExe=if ($LegacyTwo) { Join-Path $root 'Play Trilogy.exe' } elseif ($LegacyOne) { Join-Path $root 'Play Legacy I.exe' } elseif ($EraTest) { Join-Path $root 'Play Era Test.exe' } elseif ($LegacyTrials) { Join-Path $root 'Play Legacy Trials.exe' } elseif ($TrilogyLab) { Join-Path $root 'Play Trilogy Lab.exe' } else { $engine }
    $info=[Diagnostics.ProcessStartInfo]::new($targetExe)
    $info.WorkingDirectory=$root
    $info.UseShellExecute=$false
    $info.CreateNoWindow=$true
    $info.RedirectStandardError=$true
    $info.Environment['WF_WINDOW']='1'
    [void]$info.Environment.Remove('WF_ROM')
    $arguments = if ($wrapped) {
        @('--mute','--data',$profileDir)
    } else {
        @('--window','--mute','--no-mods','--data',$profileDir,'--content',"$root\userdata\content")+$ModeArgs
    }
    foreach ($s in $arguments) { $info.ArgumentList.Add($s) }
    $script:driver=[Diagnostics.Process]::Start($info)
    $script:stderr=$driver.StandardError.ReadToEndAsync()
    $script:proc=$driver
    if ($wrapped) {
        $deadline = [DateTime]::UtcNow.AddSeconds(20)
        do {
            if ($driver.HasExited) { throw 'Launcher exited before opening the game' }
            $child = Get-CimInstance -ClassName Win32_Process -Filter "ParentProcessId=$($driver.Id) AND Name='buus-fury.exe'"
            if ($child) { break }
            Start-Sleep -Milliseconds 150
        } while ([DateTime]::UtcNow -lt $deadline)
        if (!$child -or $child.ExecutablePath -ne $engine) { throw 'Missing expected game process' }
        $script:proc=Get-Process -Id $child.ProcessId
        # Keep the native handle until WaitForExit has collected the child.
        [void]$proc.Handle
    }
    $script:sessionLabel=$Label
    $expected = if ($LegacyTwo) { 'Legacy I + II*' } elseif ($LegacyOne) { 'Legacy I*' } elseif ($EraTest) { 'Era Test*' } elseif ($LegacyTrials) { 'Legacy Trials*' } elseif ($TrilogyLab) { 'Trilogy Lab*' } else { "Buu's Fury" }
    $end=[DateTime]::UtcNow.AddSeconds(120)
    $script:hwnd=0
    do {
        Start-Sleep -Milliseconds 150
        $proc.Refresh()
        if ($proc.HasExited) { throw $stderr.Result }
        $script:hwnd=$proc.MainWindowHandle
    } until (($hwnd -ne 0 -and $proc.MainWindowTitle -like $expected) -or [DateTime]::UtcNow -gt $end)
    if (!$hwnd -or $proc.MainWindowTitle -notlike $expected -or $proc.Path -ne $engine) {throw 'Missing expected game window.'}
    "Opened $Label, PID $($proc.Id)"
    Start-Sleep -Milliseconds 1700
}
function Test-GameWindow {
    [uint32]$target=0
    [void][GameTest]::GetWindowThreadProcessId($hwnd,[ref]$target)
    if ($target -ne $proc.Id -or $proc.HasExited -or $proc.Path -ne $engine) { throw 'Game exited or handle changed' }
}
function Send-GameKey([string]$Name,[int]$Duration=78,[int]$After=210) {
    Test-GameWindow
    $keys=@{Backspace=@(8,0x0E);Down=@(40,0x150);Up=@(38,0x148);Right=@(39,0x14D);Left=@(37,0x14B);X=@(88,0x2D);Z=@(90,0x2C);Enter=@(13,0x1C);Esc=@(27,0x01)}
    $v,$scan=$keys[$Name]
    $bits=[long](1 + ($scan -shl 16))
    if (![GameTest]::PostMessageW($hwnd,256,[IntPtr]$v,[IntPtr]$bits)) {throw "Key down failed for $Name"}
    Start-Sleep -Milliseconds $Duration
    Test-GameWindow
    if (![GameTest]::PostMessageW($hwnd,257,[IntPtr]$v,[IntPtr]($bits -bor 3221225472L))) {throw "Key up failed for $Name"}
    Start-Sleep -Milliseconds $After
}
function Save-GameCapture([string]$Name) {
    Test-GameWindow
    $r=New-Object GameTest+Rect
    if (![GameTest]::GetClientRect($hwnd,[ref]$r)) {throw 'No game client'}
    $bmp=[Drawing.Bitmap]::new($r.right,$r.bottom,[Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $g=[Drawing.Graphics]::FromImage($bmp)
    $hdc=$g.GetHdc()
    try { $ok=[GameTest]::PrintWindow($hwnd,$hdc,3) }
    finally { $g.ReleaseHdc($hdc);$g.Dispose() }
    try { if (!$ok) {throw 'Capture failed'}; $bmp.Save("$outdir\$Name.png",[Drawing.Imaging.ImageFormat]::Png) }
    finally { $bmp.Dispose() }
}
function Close-PlaytestGame {
    if (!$proc.HasExited) {
        Test-GameWindow
        if (![GameTest]::PostMessageW($hwnd,16,[IntPtr]::Zero,[IntPtr]::Zero) -or !$proc.WaitForExit(30000)) {throw "Game failed to close normally ($sessionLabel)"}
    }
    if (!$driver.WaitForExit(10000)) { throw 'Launcher failed to close normally' }
    if ($wrapped) {
        $file = if ($LegacyOne -or $LegacyTwo) { 'legacy-one.log' } elseif ($EraTest) { 'era-test.log' } elseif ($LegacyTrials) { 'legacy-trials.log' } else { 'trilogy-lab.log' }
        Copy-Item -LiteralPath "$profileDir\logs\$file" -Destination "$outdir\$sessionLabel.log"
    } else {
        $stderr.Result | Set-Content -LiteralPath "$outdir\$sessionLabel.log"
    }
    # The wrapper waits for the game and propagates engine failures.
    "Closed $sessionLabel, PID $($proc.Id), exit $($driver.ExitCode)"
    if ($driver.ExitCode -ne 0) { throw "Session failed, see $outdir\$sessionLabel.log" }
}
function Wait-TrilogySave([string]$Path, [string]$Room, [int]$Cash) {
    $deadline = [DateTime]::UtcNow.AddSeconds(12)
    do {
        Test-GameWindow
        if (Test-Path -LiteralPath $Path -PathType Leaf) {
            $record = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json
            if ($record.campaign -eq 'trilogy-lab' -and $record.room -eq $Room -and $record.story.zenie -eq $Cash) {
                $index = [int]($Room -eq 'lab.away')
                $fighter = $record.story.chars[$index]
                $expected = if ($index -eq 1) { 'shared.actor.gohan' } else { 'shared.actor.goku' }
                $level = if ($Cash -eq 0) { 1 } else { 3 }
                if ($record.schema -ne 3 -or $record.leader -ne $expected -or
                    $record.story.current -ne $index -or $fighter.rec.level -ne $level -or
                    $fighter.equip[0] -ne 1 -or $record.story.equipment.Count -ne 1) {
                    throw "Incorrect party, equipment or level at $Room"
                }
                return
            }
        }
        Start-Sleep -Milliseconds 180
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "Did not see $Room with $Cash in $Path"
}
function Test-TrilogyWindows {
    $manual = Join-Path $profileDir 'saves\trilogy\slot1.sav'
    $checkpoint = "$manual.checkpoint"
    Start-PlaytestGame 'lab-new' @()
    Save-GameCapture '01-launcher'
    Send-GameKey Enter
    foreach ($step in 1..4) { Send-GameKey Down }
    Save-GameCapture '02-quick-start'
    Send-GameKey Enter 85 5300
    Save-GameCapture '03-home'
    Send-GameKey X 80 2100
    Wait-TrilogySave $manual 'lab.home' 0
    Send-GameKey X 80 550
    Send-GameKey Right 710 1800
    Wait-TrilogySave $checkpoint 'lab.away' 10
    Save-GameCapture '04-away'
    Send-GameKey X 80 2100
    Wait-TrilogySave $manual 'lab.away' 10
    Save-GameCapture '05-saved'
    $before = (Get-FileHash -LiteralPath $manual).Hash
    Close-PlaytestGame

    Start-PlaytestGame 'lab-continue' @()
    Send-GameKey Enter
    Send-GameKey Down
    Save-GameCapture '06-slots'
    Send-GameKey Enter 85 5300
    Save-GameCapture '07-continue'
    Send-GameKey Left 710 1800
    Wait-TrilogySave $checkpoint 'lab.home' 30
    Save-GameCapture '08-return'
    Close-PlaytestGame
    $after = (Get-FileHash -LiteralPath $manual).Hash
    if ($before -ne $after) { throw 'Crossing changed the manual save' }
    if (Test-Path -Path "$profileDir\saves\slot*.sav") { throw 'Unexpected Classic save' }
    [pscustomobject]@{Slot1=$before; AfterContinue=$after; Unchanged=$true; Checkpoint='lab.home'; Money=30} |
        ConvertTo-Json | Tee-Object -FilePath "$outdir\slot.json"
}
function Test-TrialWindows {
    $manual = Join-Path $profileDir 'saves\legacy-trials\slot1.sav'
    Start-PlaytestGame 'trial-new' @()
    Send-GameKey Enter
    foreach ($step in 1..4) { Send-GameKey Down }
    Save-GameCapture '01-trials'
    Send-GameKey Enter 85 9500
    Save-GameCapture '02-island'
    Send-GameKey Left 960 240
    Send-GameKey Up 270 250
    Save-GameCapture '03-save-pad'
    Send-GameKey X 80 2200
    Save-GameCapture '04-saved'
    $record = Get-Content -LiteralPath $manual -Raw | ConvertFrom-Json
    if ($record.campaign -ne 'legacy-samples' -or $record.room -ne 'l1.earth.island' -or
        $record.leader -ne 'shared.actor.goku' -or $record.story.chars[0].rec.level -ne 1) {
        throw 'Unexpected Legacy Trials save.'
    }
    $before = (Get-FileHash -LiteralPath $manual).Hash
    Close-PlaytestGame

    Start-PlaytestGame 'trial-resume' @()
    Send-GameKey Enter
    Send-GameKey Down
    Save-GameCapture '05-continue'
    Send-GameKey Enter 85 9500
    Save-GameCapture '06-resume'
    Send-GameKey Down 280 200
    Save-GameCapture '07-walk'
    Close-PlaytestGame
    if ((Get-FileHash -LiteralPath $manual).Hash -ne $before -or
        (Test-Path -Path "$profileDir\saves\slot*.sav") -or
        (Test-Path -Path "$profileDir\saves\trilogy\slot*.sav")) {
        throw 'Unexpected change outside manual save.'
    }
    "Verified a fresh Legacy Trials slot and restart in $outdir"
}
function Test-EraWindows {
    # Exercise the wrapper against the two pre-crossing copies retained by
    # tests/eras.py. Use different slot numbers to verify the visible notice.
    if ($EraTest -notmatch '^eras-\d{8}-\d{6}-\d{6}$') { throw 'Pass the eras run folder name.' }
    $source = Join-Path $root "checks\$EraTest\profile\saves\era-test"
    $manual = Join-Path $profileDir 'saves\era-test'
    New-Item -ItemType Directory -Path $manual | Out-Null
    foreach ($copy in Get-ChildItem -LiteralPath $source -Filter 'slot1.sav.before-restore-*' -File) {
        $doc = Get-Content -LiteralPath $copy.FullName -Raw | ConvertFrom-Json
        $n = switch ($doc.chapter) { 'i.earth' {1} 'ii.earth' {2} default {throw 'Unexpected source'} }
        Copy-Item -LiteralPath $copy.FullName -Destination "$manual\slot$n.sav"
    }
    foreach ($n in 1,2) {
        $slot = "$manual\slot$n.sav"
        $before = (Get-FileHash -LiteralPath $slot).Hash
        $room = @('l2.future.training', 'iii.snake_way')[$n - 1]
        Start-PlaytestGame "era-$n" @()
        Save-GameCapture "$n-launcher"
        Send-GameKey Enter
        foreach ($step in 1..$n) { Send-GameKey Down }
        Save-GameCapture "$n-slots"
        Send-GameKey Enter 85 10500
        Save-GameCapture "$n-before"
        Send-GameKey Right 745 450
        Send-GameKey X 80 200
        $limit = [DateTime]::UtcNow.AddSeconds(12)
        while (!(Test-Path -LiteralPath "$slot.checkpoint")) {
            Test-GameWindow
            if ([DateTime]::UtcNow -gt $limit) {
                Save-GameCapture "$n-timeout"
                throw "Missing checkpoint in slot $n"
            }
            Start-Sleep -Milliseconds 100
        }
        Start-Sleep -Milliseconds 530
        Save-GameCapture "$n-arrival"
        $record = Get-Content -LiteralPath "$slot.checkpoint" -Raw | ConvertFrom-Json
        if ($record.room -ne $room -or $record.history.Count -ne $n -or
            $record.story.zenie -ne @(50,170)[$n - 1] -or $record.campaign -ne 'era-test') {
            throw "Incorrect checkpoint in slot $n"
        }
        Start-Sleep -Milliseconds 2850
        Save-GameCapture "$n-play"
        Close-PlaytestGame
        if ((Get-FileHash -LiteralPath $slot).Hash -ne $before) { throw "Changed manual slot $n" }
    }
    "Verified two Windows era transitions in $outdir"
}
function Test-LegacyOneWindows {
    $manual = Join-Path $profileDir 'saves\legacy-one\slot1.sav'
    Start-PlaytestGame 'one-start' @()
    Send-GameKey Enter
    foreach ($step in 1..4) { Send-GameKey Down }
    Save-GameCapture '01-legacy-one'
    Send-GameKey Enter 85 10500
    Save-GameCapture '02-island'
    Send-GameKey X 80 2600
    $record = Get-Content -LiteralPath $manual -Raw | ConvertFrom-Json
    if ($record.campaign -ne 'legacy-one' -or $record.room -ne 'i.area.00' -or
        $record.progress.quests.'i.island.roshi' -ne 'active') { throw 'Wrong opening save.' }
    $before = (Get-FileHash -LiteralPath $manual).Hash
    Close-PlaytestGame

    Start-PlaytestGame 'one-continue' @()
    Send-GameKey Enter
    Send-GameKey Down
    Send-GameKey Enter 85 10500
    Send-GameKey Backspace
    Save-GameCapture '03-flight'
    Send-GameKey X 80 2700
    Send-GameKey Right 340 240
    Save-GameCapture '04-roshi'
    Send-GameKey X
    Save-GameCapture '05-talk'
    Send-GameKey X 80 2700
    Save-GameCapture '06-search'
    Close-PlaytestGame
    if ((Get-FileHash -LiteralPath $manual).Hash -ne $before -or
        (Test-Path -Path "$profileDir\saves\slot*.sav")) { throw 'Unexpected manual save change.' }
    "Verified Legacy I window and opening slot in $outdir"
}
function Test-LegacyTwoWindows {
    # Only a completed Legacy I fixture under checks may seed this profile.
    $source = (Resolve-Path -LiteralPath $LegacyTwo).ProviderPath
    if (!$source.StartsWith("$root\checks\", [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Pass an isolated Phase 6 test save inside checks.'
    }
    $old = Get-Content -LiteralPath $source -Raw | ConvertFrom-Json
    if ($old.room -ne 'ii.future.training' -or $old.progress.quests.'ii.training' -ne 'complete' -or $old.expansion) {
        throw 'Expected a completed Legacy I test save.'
    }
    $manual = Join-Path $profileDir 'saves\legacy-one\slot1.sav'
    New-Item -ItemType Directory -Path (Split-Path -Parent $manual) -Force | Out-Null
    Copy-Item -LiteralPath $source -Destination $manual
    Start-PlaytestGame 'two-start' @()
    Send-GameKey Enter
    Send-GameKey Down
    Save-GameCapture '01-trilogy'
    Send-GameKey Enter 85 11500
    Send-GameKey Backspace
    Save-GameCapture '02-handoff'
    Send-GameKey X 80 2800
    Send-GameKey Backspace
    Save-GameCapture '03-flight'
    Send-GameKey Down
    Send-GameKey X 80 2800
    Send-GameKey X 80 3400
    Send-GameKey X 80 2000
    Save-GameCapture '04-saved'
    Close-PlaytestGame
    $new = Get-Content -LiteralPath $manual -Raw | ConvertFrom-Json
    if (!$new.expansion -or $new.progress.quests.'ii.spar' -ne 'active' -or $new.story.current -ne 9) {
        throw 'Legacy II manual save failed'
    }
    $before = (Get-FileHash -LiteralPath $manual).Hash
    Start-PlaytestGame 'two-reopen' @()
    Send-GameKey Enter
    Send-GameKey Down
    Send-GameKey Enter 85 11500
    Send-GameKey Backspace
    Send-GameKey X 80 2800
    Send-GameKey X
    Save-GameCapture '05-training'
    Close-PlaytestGame
    if ((Get-FileHash -LiteralPath $manual).Hash -ne $before -or
        (Test-Path -Path "$profileDir\saves\slot*.sav")) { throw 'Unexpected manual save change.' }
    "Verified Windows Legacy I to II, save and reload in $outdir"
}
$oldDpi=[GameTest]::SetThreadDpiAwarenessContext([IntPtr](-4))
try {
    if ($LegacyTwo) {
        Test-LegacyTwoWindows
        return
    }
    if ($LegacyOne) {
        Test-LegacyOneWindows
        return
    }
    if ($EraTest) {
        Test-EraWindows
        return
    }
    if ($LegacyTrials) {
        Test-TrialWindows
        return
    }
    if ($TrilogyLab) {
        Test-TrilogyWindows
        return
    }
    Start-PlaytestGame 'new' @('--story','1-10')
    Save-GameCapture '01-spawn'
    Send-GameKey Down 1530 350
    Save-GameCapture '02-pad'
    Send-GameKey X 70 2100
    Save-GameCapture '03-saved'
    $saveFile=Join-Path $profileDir 'saves\slot1.sav'
    if (!(Test-Path -LiteralPath $saveFile -PathType Leaf)) {throw 'No save detected on disk.'}
    $before=(Get-FileHash -LiteralPath $saveFile).Hash
    Send-GameKey X 85 500
    Send-GameKey Up 560 250
    Save-GameCapture '04-after-move'
    Close-PlaytestGame
    Start-PlaytestGame 'continue' @('--launcher')
    Send-GameKey Enter
    Send-GameKey Down
    Save-GameCapture '05-story-slots'
    Send-GameKey Enter 85 5000
    Save-GameCapture '06-continue'
    Send-GameKey Up 850 250
    Save-GameCapture '07-control'
    Close-PlaytestGame
    $after=(Get-FileHash -LiteralPath $saveFile).Hash
    [pscustomobject]@{Slot1=$before; AfterContinue=$after; Unchanged=($before -eq $after)} | ConvertTo-Json | Tee-Object -FilePath "$outdir\slot.json"
    if ($before -ne $after) {throw 'Continue changed slot data'}
} finally {
    if ($proc -and !$proc.HasExited) { Close-PlaytestGame }
    [void][GameTest]::SetThreadDpiAwarenessContext($oldDpi)
}
