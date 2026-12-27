param([string]$RunName = 'window')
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
    $info=[Diagnostics.ProcessStartInfo]::new($engine)
    $info.WorkingDirectory=$root
    $info.UseShellExecute=$false
    $info.CreateNoWindow=$true
    $info.RedirectStandardError=$true
    $info.Environment['WF_WINDOW']='1'
    [void]$info.Environment.Remove('WF_ROM')
    foreach ($s in (@('--window','--mute','--no-mods','--data',$profileDir,'--content',"$root\userdata\content")+$ModeArgs)) { $info.ArgumentList.Add($s) }
    $script:proc=[Diagnostics.Process]::Start($info)
    $script:stderr=$proc.StandardError.ReadToEndAsync()
    $script:sessionLabel=$Label
    $end=[DateTime]::UtcNow.AddSeconds(35)
    do {
        Start-Sleep -Milliseconds 150
        $proc.Refresh()
        if ($proc.HasExited) { throw $stderr.Result }
        $script:hwnd=$proc.MainWindowHandle
    } until ($hwnd -ne 0 -or [DateTime]::UtcNow -gt $end)
    if (!$hwnd -or $proc.MainWindowTitle -ne "Buu's Fury" -or $proc.Path -ne $engine) {throw 'Missing expected game window.'}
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
    $keys=@{Down=@(40,0x150);Up=@(38,0x148);Right=@(39,0x14D);Left=@(37,0x14B);X=@(88,0x2D);Z=@(90,0x2C);Enter=@(13,0x1C);Esc=@(27,0x01)}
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
        if (!$proc.CloseMainWindow() -or !$proc.WaitForExit(10000)) {throw 'Game failed to close normally'}
    }
    $stderr.Result | Set-Content -LiteralPath "$outdir\$sessionLabel.log"
    "Closed $sessionLabel, PID $($proc.Id), exit $($proc.ExitCode)"
    if ($proc.ExitCode -ne 0) { throw $stderr.Result }
}
$oldDpi=[GameTest]::SetThreadDpiAwarenessContext([IntPtr](-4))
try {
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
