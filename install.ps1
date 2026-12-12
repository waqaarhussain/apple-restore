#Requires -Version 5.1
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
if ($env:OS -ne 'Windows_NT') { throw 'Run this installer in Windows PowerShell.' }
$setupRoot = Join-Path $env:LOCALAPPDATA 'AppleTVRestore'
$runDirectory = Join-Path $setupRoot ('toolkit-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $runDirectory -Force | Out-Null
$archivePath = Join-Path $runDirectory 'toolkit.zip'
Write-Host 'Downloading the complete Apple TV HD restore toolkit...' -ForegroundColor Cyan
Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/waqaarhussain/apple-restore/archive/refs/heads/main.zip' -OutFile $archivePath
Expand-Archive -LiteralPath $archivePath -DestinationPath $runDirectory -Force
$launcher = Join-Path $runDirectory 'apple-restore-main\Start-Apple-Restore.ps1'
if (!(Test-Path -LiteralPath $launcher)) { throw 'The downloaded toolkit did not contain the launcher.' }
# Windows PowerShell normally runs STA, so keep the guided flow in this window.
if ([Threading.Thread]::CurrentThread.GetApartmentState() -eq 'STA') {
    & ([scriptblock]::Create([IO.File]::ReadAllText($launcher))) -RepositoryRoot (Split-Path -Parent $launcher)
} else {
    $quotedLauncher = $launcher.Replace("'", "''")
    $quotedRoot = (Split-Path -Parent $launcher).Replace("'", "''")
    $launchCommand = "& ([scriptblock]::Create([IO.File]::ReadAllText('$quotedLauncher'))) -RepositoryRoot '$quotedRoot'"
    $encodedCommand = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($launchCommand))
    $process = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-STA','-EncodedCommand',$encodedCommand) -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "The restore launcher exited with code $($process.ExitCode)." }
}
