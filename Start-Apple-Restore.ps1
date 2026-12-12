#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('Auto','Quick','Restore','Manual','Menu','Setup','USB','Drivers','Diagnostics')]
    [string]$Action = 'Auto',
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
$workflowPath = Join-Path $repositoryRoot 'scripts\device_workflow.py'
$logDirectory = Join-Path $restoreRoot 'logs'
$stateDirectory = Join-Path $restoreRoot 'state'
$env:PATH = "$pythonDirectory;$env:PATH"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
New-Item -ItemType Directory -Path $restoreRoot,$logDirectory,$stateDirectory -Force | Out-Null

function Show-AppleDevices {
    Get-CimInstance Win32_PnPEntity |
        Where-Object { $_.Status -eq 'OK' -and $_.PNPDeviceID -like 'USB\VID_05AC*' } |
        Select-Object Name,Status,Service,PNPDeviceID | Format-List | Out-Host
}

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
Select the connected Apple Recovery / DFU device. If it has a Composite Parent,
select that parent. Match the LIVE USB ID printed above (05AC:12xx).
Choose WinUSB on the RIGHT. If the LEFT is usbccgp, click Replace Driver.
If the LEFT is already WinUSB, close Zadig and use the USB test.
Leave Interface 0 / Interface 1, webcams, keyboards, Bluetooth and hubs alone.
The name may become Apple Mobile Device (Recovery Mode) after replacement.
Windows can select usbccgp again after the Apple TV changes boot stages.
Check the current driver before replacing it again. See docs/DRIVERS.md.
'@ -ForegroundColor Cyan
    Start-Process -FilePath $zadigPath -Verb RunAs
}

function Ensure-AppleSupport {
    $service = Get-Service -Name 'Apple Mobile Device Service' -ErrorAction SilentlyContinue
    if (!$service) {
        Write-Host 'Apple Windows USB support is needed for detection and later restore communications.' -ForegroundColor Yellow
        Write-Host 'Install Apple Devices from the Microsoft Store page opening now, then open it once.'
        Start-Process 'https://apps.microsoft.com/detail/9np83lwlpz9k'
        Read-Host 'Press Enter after installation and first launch' | Out-Null
        $service = Get-Service -Name 'Apple Mobile Device Service' -ErrorAction SilentlyContinue
    }
    if (!$service -or $service.Status -ne 'Running') {
        throw 'Start Apple Mobile Device Service using Apple Devices/iTunes or Services, then run this command again.'
    }
    if (Get-Process -Name 'AppleDevices','iTunes' -ErrorAction SilentlyContinue) {
        Read-Host 'Close the Apple Devices/iTunes window, then press Enter' | Out-Null
    }
}

function Invoke-DeviceStep {
    param([string]$Command, [string]$StatePath)
    while ($true) {
        & $pythonPath $workflowPath $Command --state $StatePath | Out-Host
        $result = $LASTEXITCODE
        if ($result -eq 0) { return $true }
        if ($result -eq 20) {
            Open-Zadig
            if ((Read-Host 'After the recovery driver change, press Enter to retry or Q to cancel') -eq 'Q') { return $false }
        } elseif ($result -in @(21,24)) {
            Write-Host 'Unlock and tap Trust if possible. A locked/unresponsive device may need recovery buttons.' -ForegroundColor Yellow
            Write-Host "Recovery instructions: $(Join-Path $repositoryRoot 'docs\RECOVERY.md')"
            if ((Read-Host 'Press Enter after checking the connection / recovery screen, or Q to cancel') -eq 'Q') { return $false }
        } else { throw "Device step failed with exit code $result. No automatic retry was started." }
    }
}

function Select-Firmware {
    param([string]$Product)
    Add-Type -AssemblyName System.Windows.Forms
    $picker = New-Object System.Windows.Forms.OpenFileDialog
    $picker.Filter = 'Apple firmware (*.ipsw)|*.ipsw'
    $picker.Title = "Select an IPSW for $Product"
    try {
        if ($picker.ShowDialog() -ne 'OK') { return $null }
        $selected = $picker.FileName
    } finally { $picker.Dispose() }
    $details = & $pythonPath $runnerPath inspect $selected --product $Product
    if ($LASTEXITCODE -ne 0) { throw 'The selected IPSW does not match this device.' }
    Write-Host $details
    return $selected
}

function Start-GuidedRestore {
    param([switch]$Manual)
    Write-Host "`n[1/5] Preparing restore tools..." -ForegroundColor Cyan
    Install-RestoreRuntime
    Ensure-AppleSupport
    $statePath = Join-Path $stateDirectory (([Guid]::NewGuid().ToString('N')) + '.json')
    Write-Host '[2/5] Detecting one connected Apple USB device. Unlock it if possible.' -ForegroundColor Cyan
    if (!(Invoke-DeviceStep 'detect' $statePath)) { return }
    $device = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
    if ($Ecid -and [Convert]::ToUInt64($Ecid.Substring(2),16) -ne [Convert]::ToUInt64($device.ecid.Substring(2),16)) {
        throw 'The detected device does not match the requested ECID.'
    }
    if ($Manual) {
        $firmware = Select-Firmware $device.product
        if (!$firmware) { return }
        $device | Add-Member -NotePropertyName firmware -NotePropertyValue $firmware -Force
        $device | ConvertTo-Json | Set-Content -LiteralPath $statePath -Encoding UTF8
    } else {
        Write-Host '[3/5] Finding and downloading the newest signed IPSW to Downloads...' -ForegroundColor Cyan
        $shell = New-Object -ComObject Shell.Application
        $downloads = $shell.NameSpace('shell:Downloads').Self.Path
        if (!$downloads) { throw 'Windows Downloads folder could not be located.' }
        Invoke-Checked $pythonPath @($workflowPath,'download','--state',$statePath,'--downloads',$downloads)
        $device = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
        Write-Host "Selected $($device.product) firmware $($device.version) ($($device.build))."
    }
    Write-Host "This factory restore ERASES ALL DATA on $($device.product), ECID $($device.ecid)." -ForegroundColor Yellow
    Write-Host 'Keep a backup if needed. Apple Account / Activation Lock requirements remain in force.'
    if ((Read-Host 'Type RESTORE to enter recovery and erase this device') -cne 'RESTORE') { return }
    if (!$Manual) { Invoke-Checked $pythonPath @($workflowPath,'signed','--state',$statePath) }
    Write-Host '[4/5] Requesting recovery mode for the same device...' -ForegroundColor Cyan
    & $pythonPath $workflowPath enter --state $statePath
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Use the device recovery buttons shown in $(Join-Path $repositoryRoot 'docs\RECOVERY.md')." -ForegroundColor Yellow
        Read-Host 'Press Enter when the device is in recovery mode' | Out-Null
    }
    Start-Sleep -Seconds 3
    if (!(Invoke-DeviceStep 'check' $statePath)) { return }
    Write-Host '[5/5] Restoring. Follow early USB reconnect prompts only before filesystem transfer.' -ForegroundColor Cyan
    Invoke-Checked $pythonPath @($runnerPath,'restore',$device.firmware,'--product',$device.product,'--ecid',$device.ecid,'--logs',$logDirectory)
}

$runLock = $null
try {
    if ($Ecid) {
        if ($Ecid -notmatch '^(0x)?[0-9a-fA-F]+$') { throw 'ECID must be hexadecimal.' }
        if ($Ecid -notmatch '^0x') { $Ecid = '0x' + $Ecid }
        [Convert]::ToUInt64($Ecid.Substring(2),16) | Out-Null
    }
    if ($Action -notin @('Drivers','Diagnostics')) {
        try { $runLock = [IO.File]::Open((Join-Path $restoreRoot 'launcher.lock'), 'OpenOrCreate', 'ReadWrite', 'None') }
        catch { throw 'Another toolkit run is already using this environment. Finish that run first.' }
    }
    switch ($Action) {
        { $_ -in @('Auto','Quick','Restore') } { Start-GuidedRestore }
        'Manual' { Start-GuidedRestore -Manual }
        'Setup' { Install-RestoreRuntime }
        'Drivers' { Open-Zadig }
        'Diagnostics' { Show-AppleDevices }
        'USB' { Install-RestoreRuntime; Invoke-Checked $pythonPath @($runnerPath,'usb-check') }
        'Menu' {
            :menu while ($true) {
                Write-Host "`nAPPLE USB RESTORE"
                Write-Host '1 Automatic restore with newest signed firmware'
                Write-Host '2 Manual IPSW file picker'
                Write-Host '3 Open Zadig and live USB driver information'
                Write-Host '4 Show Apple USB devices'
                Write-Host '5 Install / repair Python runtime'
                Write-Host '6 Open recovery button instructions'
                Write-Host '0 Exit'
                try {
                    switch (Read-Host 'Choose') {
                        '1' { Start-GuidedRestore }
                        '2' { Start-GuidedRestore -Manual }
                        '3' { Open-Zadig }
                        '4' { Show-AppleDevices }
                        '5' { Install-RestoreRuntime }
                        '6' { Start-Process (Join-Path $repositoryRoot 'docs\RECOVERY.md') }
                        '0' { break menu }
                    }
                } catch { Write-Host $_.Exception.Message -ForegroundColor Red }
            }
        }
    }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    throw
} finally {
    if ($runLock) { $runLock.Dispose() }
}
