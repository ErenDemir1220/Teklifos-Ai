[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$BackendPort = 8000,

    [ValidateRange(1, 65535)]
    [int]$CvPort = 8090,

    [ValidateRange(1, 65535)]
    [int]$FrontendPort = 8081,

    [string]$BackendBindHost = "127.0.0.1",

    [string]$PublicApiHost = "127.0.0.1",

    [ValidateRange(5, 180)]
    [int]$HealthTimeoutSeconds = 60,

    [ValidateRange(0, 3600)]
    [int]$RunSeconds = 0,

    [switch]$SkipFrontend,

    [switch]$CheckOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$backendDirectory = Join-Path $repoRoot "ekip-calismalari\eren\backend"
$cvDirectory = Join-Path $repoRoot "ekip-calismalari\ethem\computer-vision"
$clientDirectory = Join-Path $repoRoot "ekip-calismalari\eren\app\client"
$backendPython = Join-Path $backendDirectory ".venv\Scripts\python.exe"
$dedicatedCvPython = Join-Path $cvDirectory ".venv\Scripts\python.exe"
$cvPython = if (Test-Path -LiteralPath $dedicatedCvPython -PathType Leaf) {
    $dedicatedCvPython
}
else {
    $backendPython
}
$logDirectory = Join-Path $env:TEMP "EsnafOS-AI-demo"

function Assert-FileExists {
    param(
        [Parameter(Mandatory)]
        [string]$Path,

        [Parameter(Mandatory)]
        [string]$Description
    )

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "$Description bulunamadi: $Path"
    }
}

function Assert-PortAvailable {
    param(
        [Parameter(Mandatory)]
        [int]$Port
    )

    $listener = [System.Net.Sockets.TcpListener]::new(
        [System.Net.IPAddress]::Loopback,
        $Port
    )
    try {
        $listener.Start()
    }
    catch {
        throw "127.0.0.1:$Port portu kullanimda. Acik demo servislerini kapatip yeniden deneyin."
    }
    finally {
        $listener.Stop()
    }
}

function Assert-UrlHost {
    param(
        [Parameter(Mandatory)]
        [string]$HostName,

        [Parameter(Mandatory)]
        [string]$Description
    )

    $kind = [Uri]::CheckHostName($HostName)
    if ($kind -notin @(
            [UriHostNameType]::Dns,
            [UriHostNameType]::IPv4
        )) {
        throw "$Description gecerli bir DNS adi veya IPv4 adresi olmalidir: $HostName"
    }
}

function Assert-PythonModule {
    param(
        [Parameter(Mandatory)]
        [string]$Python,

        [Parameter(Mandatory)]
        [ValidatePattern("^[A-Za-z_][A-Za-z0-9_.]*$")]
        [string]$Module
    )

    & $Python -c "import $Module" 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "$Module modulu bu Python ortaminda kurulu degil: $Python"
    }
}

function New-DemoToken {
    $bytes = New-Object byte[] 48
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $generator.GetBytes($bytes)
    }
    finally {
        $generator.Dispose()
    }
    return [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
}

function Normalize-ProcessPathVariable {
    $environment = [Environment]::GetEnvironmentVariables("Process")
    $pathKeys = @(
        $environment.Keys |
            Where-Object {
                [string]::Equals(
                    [string]$_,
                    "Path",
                    [StringComparison]::OrdinalIgnoreCase
                )
            }
    )
    if ($pathKeys.Count -le 1) {
        return
    }

    $pathValue = [Environment]::GetEnvironmentVariable("Path", "Process")
    foreach ($key in $pathKeys) {
        [Environment]::SetEnvironmentVariable(
            [string]$key,
            $null,
            "Process"
        )
    }
    [Environment]::SetEnvironmentVariable("Path", $pathValue, "Process")
}

function Start-DemoProcess {
    param(
        [Parameter(Mandatory)]
        [string]$Name,

        [Parameter(Mandatory)]
        [string]$Executable,

        [Parameter(Mandatory)]
        [string[]]$Arguments,

        [Parameter(Mandatory)]
        [string]$WorkingDirectory
    )

    Normalize-ProcessPathVariable
    $stdout = Join-Path $logDirectory "$Name.stdout.log"
    $stderr = Join-Path $logDirectory "$Name.stderr.log"
    foreach ($logFile in ($stdout, $stderr)) {
        if (Test-Path -LiteralPath $logFile) {
            Remove-Item -LiteralPath $logFile
        }
    }
    return Start-Process `
        -FilePath $Executable `
        -ArgumentList $Arguments `
        -WorkingDirectory $WorkingDirectory `
        -RedirectStandardOutput $stdout `
        -RedirectStandardError $stderr `
        -WindowStyle Hidden `
        -PassThru
}

function Wait-DemoHealth {
    param(
        [Parameter(Mandatory)]
        [string]$Name,

        [Parameter(Mandatory)]
        [string]$Url,

        [Parameter(Mandatory)]
        [System.Diagnostics.Process]$Process
    )

    $deadline = [DateTime]::UtcNow.AddSeconds($HealthTimeoutSeconds)
    while ([DateTime]::UtcNow -lt $deadline) {
        $Process.Refresh()
        if ($Process.HasExited) {
            throw "$Name baslatilamadi (cikis kodu $($Process.ExitCode)). Log: $logDirectory"
        }
        try {
            $response = Invoke-RestMethod -Uri $Url -TimeoutSec 2
            if ($response.status -eq "ok") {
                return
            }
        }
        catch {
            Start-Sleep -Milliseconds 250
        }
    }
    throw "$Name saglik kontrolu zaman asimina ugradi: $Url. Log: $logDirectory"
}

function Wait-DemoWeb {
    param(
        [Parameter(Mandatory)]
        [string]$Url,

        [Parameter(Mandatory)]
        [System.Diagnostics.Process]$Process
    )

    $deadline = [DateTime]::UtcNow.AddSeconds($HealthTimeoutSeconds)
    while ([DateTime]::UtcNow -lt $deadline) {
        $Process.Refresh()
        if ($Process.HasExited) {
            throw "Frontend baslatilamadi (cikis kodu $($Process.ExitCode)). Log: $logDirectory"
        }
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) {
                return
            }
        }
        catch {
            Start-Sleep -Milliseconds 250
        }
    }
    throw "Frontend saglik kontrolu zaman asimina ugradi: $Url. Log: $logDirectory"
}

Assert-UrlHost -HostName $BackendBindHost -Description "Backend bind host"
Assert-UrlHost -HostName $PublicApiHost -Description "Public API host"
Assert-FileExists -Path $backendPython -Description "Backend Python ortami"
Assert-FileExists -Path $cvPython -Description "CV Python ortami"
Assert-PythonModule -Python $backendPython -Module "esnafos_backend"
Assert-PythonModule -Python $cvPython -Module "esnafos_cv"
$nodeExecutable = $null
$expoCli = $null
if (-not $SkipFrontend) {
    $nodeExecutable = (Get-Command "node.exe" -ErrorAction Stop).Source
    $expoCli = Join-Path $clientDirectory "node_modules\expo\bin\cli"
    Assert-FileExists -Path $expoCli -Description "Expo CLI"
}

$ports = @($BackendPort, $CvPort)
if (-not $SkipFrontend) {
    $ports += $FrontendPort
}
if (($ports | Select-Object -Unique).Count -ne $ports.Count) {
    throw "Backend, CV ve frontend portlari birbirinden farkli olmalidir."
}
foreach ($port in $ports) {
    Assert-PortAvailable -Port $port
}

if ($CheckOnly) {
    Write-Host "Demo onkosullari hazir."
    Write-Host "Backend Python: $backendPython"
    Write-Host "CV Python:      $cvPython"
    if (-not $SkipFrontend) {
        Write-Host "Node.js:        $nodeExecutable"
        Write-Host "Expo CLI:       $expoCli"
    }
    exit 0
}

New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$publicApiUrl = "http://${PublicApiHost}:$BackendPort"
$publicWebUrl = "http://${PublicApiHost}:$FrontendPort"
$backendHealthUrl = "http://127.0.0.1:$BackendPort/health"
$cvHealthUrl = "http://127.0.0.1:$CvPort/health"
$frontendUrl = "http://127.0.0.1:$FrontendPort"
$demoToken = New-DemoToken
$allowedImageHosts = @("127.0.0.1", "localhost", $PublicApiHost) |
    Where-Object { $_ } |
    Select-Object -Unique
$allowedWebOrigins = @(
    "http://localhost:$FrontendPort",
    "http://127.0.0.1:$FrontendPort",
    $publicWebUrl
) | Select-Object -Unique

$cvEnvironment = @{
    "ESNAFOS_CV_BEARER_TOKEN" = $demoToken
    "ESNAFOS_CV_ALLOWED_IMAGE_HOSTS" = ($allowedImageHosts -join ",")
    "ESNAFOS_CV_ALLOWED_IMAGE_ORIGINS" = $publicApiUrl
    "ESNAFOS_CV_ALLOWED_IMAGE_PATH_PREFIXES" = "/api/v1/provider-images/"
    "ESNAFOS_CV_MAX_IMAGE_PIXELS" = "20000000"
}
$backendEnvironment = @{
    "ESNAFOS_ANALYSIS_MODE" = "cv_only"
    "ESNAFOS_CV_SERVICE_URL" = "http://127.0.0.1:$CvPort/analyze"
    "ESNAFOS_CV_SERVICE_TOKEN" = $demoToken
    "ESNAFOS_MAX_IMAGE_PIXELS" = "20000000"
    "ESNAFOS_PUBLIC_API_URL" = $publicApiUrl
    "ESNAFOS_PUBLIC_WEB_URL" = $publicWebUrl
    "ESNAFOS_CORS_ALLOWED_ORIGINS" = ($allowedWebOrigins -join ",")
}
$frontendEnvironment = @{
    "EXPO_PUBLIC_API_URL" = $publicApiUrl
    "EXPO_PUBLIC_ENABLE_DEMO_ANALYSIS" = "false"
}
$managedEnvironmentKeys = @(
    $cvEnvironment.Keys
    $backendEnvironment.Keys
    $frontendEnvironment.Keys
) | Select-Object -Unique
$originalEnvironment = @{}
foreach ($key in $managedEnvironmentKeys) {
    $originalEnvironment[$key] = [Environment]::GetEnvironmentVariable(
        $key,
        "Process"
    )
}

function Set-DemoChildEnvironment {
    param(
        [Parameter(Mandatory)]
        [hashtable]$Values
    )

    foreach ($key in $managedEnvironmentKeys) {
        [Environment]::SetEnvironmentVariable($key, $null, "Process")
    }
    foreach ($entry in $Values.GetEnumerator()) {
        [Environment]::SetEnvironmentVariable(
            $entry.Key,
            $entry.Value,
            "Process"
        )
    }
}

function Restore-DemoEnvironment {
    foreach ($entry in $originalEnvironment.GetEnumerator()) {
        [Environment]::SetEnvironmentVariable(
            $entry.Key,
            $entry.Value,
            "Process"
        )
    }
}

$processes = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
try {
    Set-DemoChildEnvironment -Values $cvEnvironment
    $cvProcess = Start-DemoProcess `
        -Name "cv" `
        -Executable $cvPython `
        -Arguments @(
            "-m", "uvicorn", "esnafos_cv.api:app",
            "--host", "127.0.0.1",
            "--port", "$CvPort"
        ) `
        -WorkingDirectory $cvDirectory
    [void]$processes.Add($cvProcess)
    Wait-DemoHealth -Name "CV servisi" -Url $cvHealthUrl -Process $cvProcess

    Set-DemoChildEnvironment -Values $backendEnvironment
    $backendProcess = Start-DemoProcess `
        -Name "backend" `
        -Executable $backendPython `
        -Arguments @(
            "-m", "uvicorn", "esnafos_backend.main:app",
            "--host", $BackendBindHost,
            "--port", "$BackendPort"
        ) `
        -WorkingDirectory $backendDirectory
    [void]$processes.Add($backendProcess)
    Wait-DemoHealth `
        -Name "Backend" `
        -Url $backendHealthUrl `
        -Process $backendProcess

    if (-not $SkipFrontend) {
        Set-DemoChildEnvironment -Values $frontendEnvironment
        $frontendProcess = Start-DemoProcess `
            -Name "frontend" `
            -Executable $nodeExecutable `
            -Arguments @($expoCli, "start", "--web", "--port", "$FrontendPort") `
            -WorkingDirectory $clientDirectory
        [void]$processes.Add($frontendProcess)
        Wait-DemoWeb -Url $frontendUrl -Process $frontendProcess
    }
    Restore-DemoEnvironment

    Write-Host ""
    Write-Host "EsnafOS AI CV-only demo hazir."
    Write-Host "Backend: $backendHealthUrl"
    Write-Host "CV:      $cvHealthUrl"
    if (-not $SkipFrontend) {
        Write-Host "Web (bu bilgisayar): $frontendUrl"
        Write-Host "Web (telefon/LAN):   $publicWebUrl"
    }
    Write-Host "Public API:          $publicApiUrl"
    Write-Host "Loglar:  $logDirectory"
    Write-Host "Servisleri durdurmak icin Ctrl+C kullanin."

    $stopAt = if ($RunSeconds -gt 0) {
        [DateTime]::UtcNow.AddSeconds($RunSeconds)
    }
    else {
        [DateTime]::MaxValue
    }
    while ([DateTime]::UtcNow -lt $stopAt) {
        foreach ($process in $processes) {
            $process.Refresh()
            if ($process.HasExited) {
                throw "Demo servislerinden biri beklenmeden kapandi. Log: $logDirectory"
            }
        }
        Start-Sleep -Seconds 1
    }
}
finally {
    for ($index = $processes.Count - 1; $index -ge 0; $index--) {
        $process = $processes[$index]
        $process.Refresh()
        if (-not $process.HasExited) {
            Stop-Process -Id $process.Id -Force
            [void]$process.WaitForExit(5000)
        }
        $process.Dispose()
    }
    Restore-DemoEnvironment
}
