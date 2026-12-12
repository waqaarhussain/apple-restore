#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('Quick','Menu','Setup','Restore','Signing','Recovery','USB','Drivers','Diagnostics')]
    [string]$Action = 'Quick',
    [string]$Ecid = '',
    [string]$RepositoryRoot = $PSScriptRoot
)
$ErrorActionPreference = 'Stop'
$repositoryRoot = $RepositoryRoot
$restoreRoot = Join-Path $env:LOCALAPPDATA 'AppleTVRestore'
$pythonDirectory = Join-Path $restoreRoot 'environment\Scripts'
$pythonPath = Join-Path $pythonDirectory 'python.exe'
$runtimeCheck = Join-Path $repositoryRoot 'scripts\runtime_check.py'
$runnerPath = Join-Path $repositoryRoot 'scripts\restore_runner.py'
$logDirectory = Join-Path $restoreRoot 'logs'
$env:PATH = "$pythonDirectory;$env:PATH"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
New-Item -ItemType Directory -Path $restoreRoot,$logDirectory -Force | Out-Null

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed with exit code $LASTEXITCODE." }
}

function Install-RestoreRuntime {
    if ([IntPtr]::Size -ne 8 -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
        throw 'Use 64-bit Windows PowerShell on an Intel/AMD Windows laptop.'
    }
    $uvDirectory = Join-Path $restoreRoot 'uv'
    $uvExecutable = Get-ChildItem -LiteralPath $uvDirectory -Filter uv.exe -Recurse -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty FullName
    if (!$uvExecutable) {
        $uvZip = Join-Path $restoreRoot 'uv.zip'
        Write-Host 'Downloading portable uv from the official Astral release...'
        Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' -OutFile $uvZip
        Expand-Archive -LiteralPath $uvZip -DestinationPath $uvDirectory -Force
        $uvExecutable = Get-ChildItem -LiteralPath $uvDirectory -Filter uv.exe -Recurse |
            Select-Object -First 1 -ExpandProperty FullName
    }
    if (!(Test-Path -LiteralPath $pythonPath)) {
        Invoke-Checked $uvExecutable @('venv','--python','3.12.16','--managed-python',(Join-Path $restoreRoot 'environment'))
    }
    Invoke-Checked $uvExecutable @('pip','install','--python',$pythonPath,'--require-hashes','-r',(Join-Path $repositoryRoot 'requirements.lock'))
    $usbLibrary = & $pythonPath $runtimeCheck library
    if ($LASTEXITCODE -ne 0 -or !$usbLibrary -or !(Test-Path -LiteralPath $usbLibrary)) {
        throw 'The libusb package did not supply a DLL.'
    }
    Copy-Item -LiteralPath $usbLibrary -Destination (Join-Path $pythonDirectory 'libusb-1.0.dll') -Force
    Invoke-Checked $pythonPath @($runtimeCheck,'load')
    Invoke-Checked $pythonPath @('-m','pymobiledevice3','version')
    & $uvExecutable pip freeze --python $pythonPath | Set-Content -LiteralPath (Join-Path $restoreRoot 'installed-packages.txt') -Encoding UTF8
    Write-Host "Runtime ready in $restoreRoot" -ForegroundColor Green
}

function Ensure-RestoreRuntime {
    Install-RestoreRuntime
}

function Select-Firmware {
    Add-Type -AssemblyName System.Windows.Forms
    $picker = New-Object System.Windows.Forms.OpenFileDialog
    $picker.Filter = 'Apple firmware (*.ipsw)|*.ipsw'
    $picker.Title = 'Select an Apple TV HD (AppleTV5,3) IPSW'
    $picker.InitialDirectory = Join-Path $env:USERPROFILE 'Downloads'
    try {
        if ($picker.ShowDialog() -ne 'OK') { return $null }
        $selectedPath = $picker.FileName
    } finally { $picker.Dispose() }
    $details = & $pythonPath $runnerPath inspect $selectedPath
    if ($LASTEXITCODE -ne 0) { throw 'IPSW validation failed. Select an AppleTV5,3 restore file.' }
    Write-Host $details
    return $selectedPath
}

function Show-AppleDevices {
    Get-CimInstance Win32_PnPEntity |
        Where-Object { $_.PNPDeviceID -like 'USB\VID_05AC*' } |
        Select-Object Name,Status,Service,PNPDeviceID | Format-List | Out-Host
}

function Open-Zadig {
    $toolsDirectory = Join-Path $restoreRoot 'tools'
    New-Item -ItemType Directory -Path $toolsDirectory -Force | Out-Null
    $zadigPath = Join-Path $toolsDirectory 'zadig-2.9.exe'
    if (!(Test-Path -LiteralPath $zadigPath)) {
        Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/pbatard/libwdi/releases/download/v1.5.1/zadig-2.9.exe' -OutFile $zadigPath
    }
    $signature = Get-AuthenticodeSignature -LiteralPath $zadigPath
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Akeo Consulting') {
        throw 'Zadig signature verification failed. Obtain the signed executable at https://zadig.akeo.ie/ .'
    }
    Show-AppleDevices
    Write-Host @'
ZADIG DRIVER STEPS
Options > List All Devices. Clear Ignore Hubs or Composite Parents if shown.
Select Apple Mobile Device (Recovery Mode) (Composite Parent), or the Apple
Recovery (iBoot) USB Composite Device. Verify USB ID 05AC:1281.
Choose WinUSB on the RIGHT. If the LEFT is usbccgp, click Replace Driver.
If the LEFT is already WinUSB, close Zadig and use the USB test.
Leave Interface 0 / Interface 1, webcams, keyboards, Bluetooth and hubs alone.
The name may become Apple Mobile Device (Recovery Mode) after replacement.
Windows can select usbccgp again after the Apple TV changes boot stages.
Check the current driver before replacing it again. See docs/DRIVERS.md.
'@ -ForegroundColor Cyan
    Start-Process -FilePath $zadigPath -Verb RunAs
}

function Find-RecoveryTarget {
    $devices = @(Get-CimInstance Win32_PnPEntity | Where-Object {
        $_.Status -eq 'OK' -and
        $_.PNPDeviceID -like 'USB\VID_05AC&PID_1281\*' -and
        $_.PNPDeviceID -match 'CPID:7000_' -and
        $_.PNPDeviceID -match 'BDID:34_'
    })
    if ($devices.Count -gt 1) { throw 'Connect only one Apple TV HD before continuing.' }
    if ($devices.Count -eq 0) { return $null }
    if ($devices[0].PNPDeviceID -notmatch 'ECID:([0-9a-fA-F]+)') {
        throw 'The recovery device did not report an ECID.'
    }
    $detected = '0x' + $Matches[1]
    if ($Ecid -and [Convert]::ToUInt64($Ecid.Substring(2),16) -ne [Convert]::ToUInt64($detected.Substring(2),16)) {
        throw 'The connected Apple TV does not match the requested ECID.'
    }
    return $detected
}

function Wait-RecoveryTarget {
    while ($true) {
        $target = Find-RecoveryTarget
        if ($target) { return $target }
        Write-Host 'Connect one Apple TV HD to mains power and USB. Close iTunes and Apple Devices.' -ForegroundColor Cyan
        Write-Host 'If it is booted into setup, R can request recovery over USB when the device permits it.'
        $answer = Read-Host 'Enter to check again, R to request recovery, or Q to cancel'
        if ($answer -eq 'Q') { return $null }
        if ($answer -eq 'R') {
            Write-Host 'Disconnect other Apple USB devices before continuing.'
            Read-Host 'Press Enter when only the Apple TV is connected' | Out-Null
            $recoveryArguments = @('-m','pymobiledevice3','-v','restore','enter')
            if ($Ecid) { $recoveryArguments += @('--ecid',$Ecid) }
            Invoke-Checked $pythonPath $recoveryArguments
            Start-Sleep -Seconds 3
        }
    }
}

function Start-GuidedRestore {
    param([switch]$SigningOnly)
    Write-Host "`n[1/4] Preparing Python and USB libraries..." -ForegroundColor Cyan
    Ensure-RestoreRuntime
    Write-Host '[2/4] Select your AppleTV5,3 IPSW in the file picker.' -ForegroundColor Cyan
    $firmware = Select-Firmware
    if (!$firmware) { return }
    Write-Host '[3/4] Checking Apple TV USB access...' -ForegroundColor Cyan
    $target = Wait-RecoveryTarget
    if (!$target) { return }
    while ($true) {
        & $pythonPath $runnerPath usb-check
        if ($LASTEXITCODE -eq 0) { break }
        Write-Host 'USB access needs attention. Opening Zadig with the exact driver steps.' -ForegroundColor Yellow
        Open-Zadig
        if ((Read-Host 'After changing the driver, press Enter to retry, or Q to cancel') -eq 'Q') { return }
        $target = Wait-RecoveryTarget
        if (!$target) { return }
    }
    if ($SigningOnly) {
        Invoke-Checked $pythonPath @('-m','pymobiledevice3','-v','restore','tss','--ecid',$target,'--behavior','Erase','--ipsw',$firmware)
        return
    }
    Write-Host "[4/4] Ready to erase and restore Apple TV HD. Target ECID $target" -ForegroundColor Cyan
    Write-Host 'At an EARLY reconnect stall, follow the USB-only reconnect reminder.'
    Write-Host 'After filesystem transfer starts, keep USB and mains power connected.'
    if ((Read-Host 'Type RESTORE to start') -cne 'RESTORE') { return }
    Invoke-Checked $pythonPath @($runnerPath,'restore',$firmware,'--ecid',$target,'--logs',$logDirectory)
}

try {
    if ($Ecid) {
        if ($Ecid -notmatch '^(0x)?[0-9a-fA-F]+$') { throw 'ECID must be hexadecimal.' }
        if ($Ecid -notmatch '^0x') { $Ecid = '0x' + $Ecid }
        [Convert]::ToUInt64($Ecid.Substring(2),16) | Out-Null
    }
    if ($Action -ne 'Menu') {
        switch ($Action) {
            'Quick' { Start-GuidedRestore }
            'Restore' { Start-GuidedRestore }
            'Signing' { Start-GuidedRestore -SigningOnly }
            'Setup' { Install-RestoreRuntime }
            'Drivers' { Open-Zadig }
            'USB' { Ensure-RestoreRuntime; Invoke-Checked $pythonPath @($runnerPath,'usb-check') }
            'Recovery' { Ensure-RestoreRuntime; Wait-RecoveryTarget | Out-Host }
            'Diagnostics' { Show-AppleDevices }
        }
    } else {
        :menu while ($true) {
            Write-Host "`nAPPLE TV HD RESTORE" -ForegroundColor Cyan
            Write-Host '1 Guided restore (automatic setup + IPSW picker)'
            Write-Host '2 Open Zadig and driver instructions'
            Write-Host '3 Test recovery USB access'
            Write-Host '4 Request / check recovery mode'
            Write-Host '5 Signing-only test'
            Write-Host '6 Install / repair runtime'
            Write-Host '7 Show Apple USB devices'
            Write-Host '8 Open troubleshooting guide'
            Write-Host '0 Exit'
            try {
                switch (Read-Host 'Choose') {
                    '1' { Start-GuidedRestore }
                    '2' { Open-Zadig }
                    '3' { Ensure-RestoreRuntime; Invoke-Checked $pythonPath @($runnerPath,'usb-check') }
                    '4' { Ensure-RestoreRuntime; Wait-RecoveryTarget | Out-Host }
                    '5' { Start-GuidedRestore -SigningOnly }
                    '6' { Install-RestoreRuntime }
                    '7' { Show-AppleDevices }
                    '8' { Start-Process (Join-Path $repositoryRoot 'docs\TROUBLESHOOTING.md') }
                    '0' { break menu }
                }
            } catch { Write-Host $_.Exception.Message -ForegroundColor Red }
        }
    }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
