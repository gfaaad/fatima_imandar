<#
.SYNOPSIS
  Start the ARGUS backend (FastAPI, port 8001) and frontend (Vite, port 5173)
  for local development on Windows.

.DESCRIPTION
  - Uses backend\venv (never the global Python).
  - If a port is already held by an ARGUS server from this repo, that server
    is reused instead of starting a duplicate.
  - If a port is held by anything else, the script stops with an error and
    names the process. It never kills processes.
  - Each server runs in its own PowerShell window so its log stays visible.
  - Waits for the servers and reports liveness, database readiness and the
    frontend URL.

.EXAMPLE
  .\scripts\dev.ps1            # start both
  .\scripts\dev.ps1 -Backend   # backend only
  .\scripts\dev.ps1 -Frontend  # frontend only
  .\scripts\dev.ps1 -Check     # only report what is running / healthy
#>
param(
    [switch]$Backend,
    [switch]$Frontend,
    [switch]$Check,
    [int]$BackendPort = 8001,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root 'backend'
$FrontendDir = Join-Path $Root 'front_end'
$VenvPython = Join-Path $BackendDir 'venv\Scripts\python.exe'
if (-not $Backend -and -not $Frontend) { $Backend = $true; $Frontend = $true }

function Write-Ok($msg)   { Write-Host "  [ok]   $msg" -ForegroundColor Green }
function Write-Info($msg) { Write-Host "  [..]   $msg" -ForegroundColor Cyan }
function Write-Warn2($msg){ Write-Host "  [warn] $msg" -ForegroundColor Yellow }
function Write-Fail($msg) { Write-Host "  [fail] $msg" -ForegroundColor Red }

# Returns $null if the port is free, otherwise an object describing the owner.
function Get-PortOwner([int]$Port) {
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $conn) { return $null }
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $($conn.OwningProcess)" -ErrorAction SilentlyContinue
    [pscustomobject]@{
        Pid         = $conn.OwningProcess
        Name        = if ($proc) { $proc.Name } else { '?' }
        CommandLine = if ($proc) { [string]$proc.CommandLine } else { '' }
    }
}

function Test-Url([string]$Url) {
    try {
        $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
        return @{ Ok = $true; Status = [int]$r.StatusCode; Body = $r.Content }
    } catch {
        $status = 0
        $body = ''
        if ($_.Exception.Response) {
            $status = [int]$_.Exception.Response.StatusCode
            try {
                $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
                $body = $reader.ReadToEnd()
            } catch {}
        }
        return @{ Ok = $false; Status = $status; Body = $body }
    }
}

function Wait-Url([string]$Url, [int]$Seconds) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        $r = Test-Url $Url
        if ($r.Ok -or $r.Status -gt 0) { return $r }
        Start-Sleep -Milliseconds 700
    }
    return @{ Ok = $false; Status = 0; Body = '' }
}

Write-Host ''
Write-Host 'ARGUS dev startup' -ForegroundColor White
Write-Host "  repo: $Root"

$startBackend = $false
$startFrontend = $false
$problems = 0

# ---------------------------------------------------------------- backend --
if ($Backend) {
    Write-Host ''
    Write-Host "Backend (port $BackendPort)" -ForegroundColor White
    $owner = Get-PortOwner $BackendPort
    if ($owner) {
        if ($owner.CommandLine -match 'uvicorn' -and $owner.CommandLine -match 'app\.main:app') {
            Write-Ok "already running (PID $($owner.Pid)) - reusing it, not starting a duplicate"
        } else {
            Write-Fail "port $BackendPort is used by another program: $($owner.Name) (PID $($owner.Pid))"
            Write-Host  "         $($owner.CommandLine)"
            Write-Host  "         Close that program, or free the port, then run this script again."
            $problems++
        }
    } elseif ($Check) {
        Write-Warn2 'not running'
    } else {
        if (-not (Test-Path $VenvPython)) {
            Write-Fail "virtual environment missing: $VenvPython"
            Write-Host  '         cd backend; python -m venv venv; .\venv\Scripts\pip install -r requirements.txt'
            $problems++
        } elseif (-not (Test-Path (Join-Path $BackendDir '.env'))) {
            Write-Fail 'backend\.env is missing (copy backend\.env.example and fill in DATABASE_URL / SUPABASE_URL)'
            $problems++
        } else {
            $startBackend = $true
        }
    }
}

# --------------------------------------------------------------- frontend --
if ($Frontend) {
    Write-Host ''
    Write-Host "Frontend (port $FrontendPort)" -ForegroundColor White
    $owner = Get-PortOwner $FrontendPort
    if ($owner) {
        if ($owner.CommandLine -match 'vite') {
            Write-Ok "already running (PID $($owner.Pid)) - reusing it, not starting a duplicate"
        } else {
            Write-Fail "port $FrontendPort is used by another program: $($owner.Name) (PID $($owner.Pid))"
            Write-Host  "         $($owner.CommandLine)"
            $problems++
        }
    } elseif ($Check) {
        Write-Warn2 'not running'
    } else {
        if (-not (Test-Path (Join-Path $FrontendDir 'node_modules'))) {
            Write-Fail 'front_end\node_modules missing - run: cd front_end; npm install'
            $problems++
        } elseif (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
            Write-Fail 'npm not found on PATH - install Node.js 20+'
            $problems++
        } else {
            $startFrontend = $true
        }
    }
}

if ($problems -gt 0) {
    Write-Host ''
    Write-Fail "$problems problem(s) - nothing was started."
    exit 1
}

# ------------------------------------------------------------------ start --
if ($startBackend) {
    $cmd = "Set-Location '$BackendDir'; `$host.UI.RawUI.WindowTitle = 'ARGUS backend :$BackendPort'; " +
           "& '$VenvPython' -m uvicorn app.main:app --host 127.0.0.1 --port $BackendPort --reload"
    Start-Process powershell -ArgumentList '-NoExit', '-NoProfile', '-Command', $cmd | Out-Null
    Write-Info 'backend starting in a new window...'
}
if ($startFrontend) {
    # npm.cmd, not npm: Windows PowerShell's npm.ps1 shim drops the `--`
    # separator, so the port flags would never reach Vite.
    $cmd = "Set-Location '$FrontendDir'; `$host.UI.RawUI.WindowTitle = 'ARGUS frontend :$FrontendPort'; " +
           "npm.cmd run dev -- --host 127.0.0.1 --port $FrontendPort --strictPort"
    Start-Process powershell -ArgumentList '-NoExit', '-NoProfile', '-Command', $cmd | Out-Null
    Write-Info 'frontend starting in a new window...'
}

# ----------------------------------------------------------------- report --
Write-Host ''
Write-Host 'Status' -ForegroundColor White
$exit = 0
if ($Backend) {
    $live = Wait-Url "http://127.0.0.1:$BackendPort/api/v1/health" 90
    if ($live.Ok) {
        Write-Ok "backend live      http://127.0.0.1:$BackendPort/api/v1/health"
        $db = Test-Url "http://127.0.0.1:$BackendPort/api/v1/health/database"
        if ($db.Ok) {
            Write-Ok 'database ready    (connected, schema current)'
        } else {
            $detail = $db.Body
            try { $detail = ($db.Body | ConvertFrom-Json).detail } catch {}
            Write-Warn2 "database NOT ready (HTTP $($db.Status)): $detail"
            $exit = 2
        }
    } else {
        Write-Fail 'backend did not answer within 90 s - read the "ARGUS backend" window for the error'
        $exit = 1
    }
}
if ($Frontend) {
    $fe = Wait-Url "http://127.0.0.1:$FrontendPort/" 60
    if ($fe.Ok) { Write-Ok "frontend          http://127.0.0.1:$FrontendPort/" }
    else { Write-Fail 'frontend did not answer within 60 s - read the "ARGUS frontend" window'; $exit = 1 }
}
Write-Host ''
if ($exit -eq 0) { Write-Host 'Ready. Close the two server windows (or Ctrl+C in them) to stop.' -ForegroundColor Green }
exit $exit
