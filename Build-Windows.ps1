# Build the Windows engine, importer and double-click launcher.
[CmdletBinding()]
param([switch]$Test, [switch]$TestLegacyOne, [switch]$TestLegacyTwo, [switch]$TestLegacyThree)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
foreach ($dir in '.cache\temp','.cache\cargo','.cache\target','logs','bin','input','userdata') {
    New-Item -ItemType Directory -Path (Join-Path $root $dir) -Force | Out-Null
}
$vswhere = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
if (!(Test-Path -LiteralPath $vswhere)) { throw 'Install Visual Studio Build Tools with Desktop development with C++ and a Windows SDK.' }
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Visual Studio x64 C++ build tools are required.' }
$msvc = Get-ChildItem -Directory -LiteralPath "$vs\VC\Tools\MSVC" |
    Where-Object { Test-Path -LiteralPath "$($_.FullName)\bin\Hostx64\x64\link.exe" } |
    Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1 -ExpandProperty FullName
$kits = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Windows Kits\10'
$sdk = Get-ChildItem -Directory -LiteralPath "$kits\Lib" |
    Where-Object { Test-Path -LiteralPath "$($_.FullName)\um\x64\kernel32.lib" } |
    Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1 -ExpandProperty Name
if (!$msvc -or !$sdk) { throw 'Windows SDK or x64 linker missing.' }
$envs = @{
    TEMP="$root\.cache\temp"
    TMP="$root\.cache\temp"
    CARGO_HOME="$root\.cache\cargo"
    CARGO_TARGET_DIR="$root\.cache\target"
    CARGO_BUILD_JOBS=[string][Math]::Min(10, [Environment]::ProcessorCount)
    CARGO_TERM_COLOR='never'
    PATH="$root\.tools\rust\bin;$msvc\bin\Hostx64\x64;$kits\bin\$sdk\x64;$env:Path"
    INCLUDE="$msvc\include;$kits\Include\$sdk\ucrt;$kits\Include\$sdk\shared;$kits\Include\$sdk\um;$kits\Include\$sdk\winrt"
    LIB="$msvc\lib\x64;$kits\Lib\$sdk\ucrt\x64;$kits\Lib\$sdk\um\x64"
}
$previous = @{}
Push-Location -LiteralPath "$root\engine"
try {
    foreach ($key in $envs.Keys) {
        $previous[$key] = [Environment]::GetEnvironmentVariable($key)
        [Environment]::SetEnvironmentVariable($key, $envs[$key])
    }
    foreach ($tool in 'cargo.exe','rustc.exe') {
        if (!(Get-Command $tool -CommandType Application -ErrorAction SilentlyContinue)) {
            throw 'Install stable Rust for x86_64-pc-windows-msvc, or place it under .tools\rust\bin.'
        }
    }
    & cargo.exe build --locked --release --package wf-native --bin buus-fury --package wf-cli --bin wf-extract --bin wf-legacy
    if ($LASTEXITCODE -ne 0) { throw 'Engine compilation failed.' }
    & rustc.exe --edition=2021 -O --crate-name play "$root\tools\play.rs" -o "$root\.cache\target\release\play.exe"
    if ($LASTEXITCODE -ne 0) { throw 'Launcher compilation failed.' }
    & rustc.exe --edition=2021 -O --cfg trilogy_lab --crate-name play_lab "$root\tools\play.rs" -o "$root\.cache\target\release\play_lab.exe"
    if ($LASTEXITCODE -ne 0) { throw 'Lab launcher compilation failed.' }
    & rustc.exe --edition=2021 -O --cfg legacy_trials --crate-name play_trials "$root\tools\play.rs" -o "$root\.cache\target\release\play_trials.exe"
    if ($LASTEXITCODE -ne 0) { throw 'Legacy launcher compilation failed.' }
    & rustc.exe --edition=2021 -O --cfg era_test --crate-name play_eras "$root\tools\play.rs" -o "$root\.cache\target\release\play_eras.exe"
    if ($LASTEXITCODE -ne 0) { throw 'Era Test launcher compilation failed.' }
    & rustc.exe --edition=2021 -O --cfg legacy_one --crate-name play_one "$root\tools\play.rs" -o "$root\.cache\target\release\play_one.exe"
    if ($LASTEXITCODE -ne 0) { throw 'Legacy I launcher compilation failed.' }
    & rustc.exe --edition=2021 -O --cfg trilogy --crate-name play_trilogy "$root\tools\play.rs" -o "$root\.cache\target\release\play_trilogy.exe"
    if ($LASTEXITCODE -ne 0) { throw 'Trilogy launcher compilation failed.' }
    if ($Test) {
        & cargo.exe test --locked --release -p wf-rom -p wf-app -p wf-core -p wf-render -p wf-replay --lib
        if ($LASTEXITCODE -ne 0) { throw 'Library tests failed.' }
        & cargo.exe test --locked --release -p wf-cli --bin wf-legacy
        if ($LASTEXITCODE -ne 0) { throw 'Legacy converter tests failed.' }
        & cargo.exe test --locked --release -p wf-native --bin buus-fury
        if ($LASTEXITCODE -ne 0) { throw 'Native storage tests failed.' }
    }
    if ($TestLegacyOne) {
        & cargo.exe test --locked --release -p wf-native --bin buus-fury -- play_legacy_one --ignored --nocapture
        if ($LASTEXITCODE -ne 0) { throw 'Legacy I playthrough failed.' }
    }
    if ($TestLegacyTwo) {
        & cargo.exe test --locked --release -p wf-native --bin buus-fury -- play_legacy_two --ignored --nocapture
        if ($LASTEXITCODE -ne 0) { throw 'Legacy II playthrough failed.' }
    }
    if ($TestLegacyThree) {
        & cargo.exe test --locked --release -p wf-native --bin buus-fury -- play_third --ignored --nocapture
        if ($LASTEXITCODE -ne 0) { throw 'Trilogy event and ending tests failed.' }
    }
    $trilogy = "$root\Play Trilogy.exe"
    $launcher = "$root\Play Buu's Fury.exe"
    $labLauncher = "$root\Play Trilogy Lab.exe"
    $trials = "$root\Play Legacy Trials.exe"
    $one = "$root\Play Legacy I.exe"
    $eras = "$root\Play Era Test.exe"
    $game = "$root\bin\buus-fury.exe"
    $installed = @($game,$launcher,$labLauncher,$trials,$eras,$one,$trilogy,"$root\bin\wf-extract.exe","$root\bin\wf-legacy.exe")
    $processNames = $installed | ForEach-Object { [IO.Path]::GetFileNameWithoutExtension($_) }
    if (Get-Process -Name $processNames -ErrorAction SilentlyContinue | Where-Object { $_.Path -in $installed }) {
        throw 'Close the game and let content imports finish before replacing the binaries.'
    }
    Copy-Item -LiteralPath "$root\.cache\target\release\buus-fury.exe" -Destination $game -Force
    Copy-Item -LiteralPath "$root\.cache\target\release\wf-extract.exe" -Destination "$root\bin\wf-extract.exe" -Force
    Copy-Item -LiteralPath "$root\.cache\target\release\wf-legacy.exe" -Destination "$root\bin\wf-legacy.exe" -Force
    Copy-Item -LiteralPath "$root\.cache\target\release\play.exe" -Destination $launcher -Force
    Copy-Item -LiteralPath "$root\.cache\target\release\play_lab.exe" -Destination $labLauncher -Force
    Copy-Item -LiteralPath "$root\.cache\target\release\play_trials.exe" -Destination $trials -Force
    Copy-Item -LiteralPath "$root\.cache\target\release\play_eras.exe" -Destination $eras -Force
    Copy-Item -LiteralPath "$root\.cache\target\release\play_one.exe" -Destination $one -Force
    Copy-Item -LiteralPath "$root\.cache\target\release\play_trilogy.exe" -Destination $trilogy -Force
    Write-Output "Built $launcher, $labLauncher, $trials, $eras, $one and $trilogy"
} finally {
    Pop-Location
    foreach ($key in $previous.Keys) { [Environment]::SetEnvironmentVariable($key, $previous[$key]) }
}
