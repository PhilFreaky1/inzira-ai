<#
  INZIRA AI — start the EXISTING project from step 1.
  This does not create a new project or a new dashboard.
  Usage:  .\START.ps1            (runs checks, then the server)
          .\START.ps1 -OpenBrowser
#>
param(
  [switch]$SkipTests,
  [switch]$OpenBrowser
)

$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot

$busy = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($busy) {
  Write-Host "INZIRA AI is already running: http://127.0.0.1:8000/demo"
  Write-Host "Open a new tab; do not start a second server."
  if ($OpenBrowser) { Start-Process "http://127.0.0.1:8000/demo" }
  exit 0
}

Write-Host "INZIRA AI - existing project: ingabo-traffic-ai"
Write-Host "Step 1/3: checking Python..."
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw "Python launcher 'py' not found." }

if (-not $SkipTests) {
  Write-Host "Step 2/3: running 45 tests..."
  py -3 -m unittest discover -s tests -q
  if ($LASTEXITCODE -ne 0) { throw "Tests failed - server not started." }
} else {
  Write-Host "Step 2/3: tests skipped (-SkipTests)."
}

Write-Host "Step 3/3: starting server + simulator..."
if ($OpenBrowser) { Start-Process "http://127.0.0.1:8000/demo" }
Write-Host "Demo:  http://127.0.0.1:8000/demo"
Write-Host "Sign in: http://127.0.0.1:8000/login  (create Admin first if needed - see README)"
Write-Host "Press Ctrl+C to stop."
py -3 main.py --simulate
