$ErrorActionPreference = "Stop"
Write-Host "[*] SocketAI installer"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "python not found. Install Python 3.10+ from python.org (tick 'Add Python to PATH')."
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "docker not found. Install Docker Desktop, then re-run."
}

# Always use `python -m pipx ...` — works regardless of whether pipx.exe is on PATH yet
Write-Host "[*] ensuring pipx is installed..."
python -m pip install --user --upgrade pipx | Out-Null
python -m pipx ensurepath | Out-Null

# Refresh PATH in THIS session so we can call socketai right after install
$localBin = Join-Path $env:USERPROFILE ".local\bin"
$userScripts = python -c "import sysconfig; print(sysconfig.get_path('scripts', f'{__import__(\"sys\").platform}_user'))"
$env:Path = "$localBin;$userScripts;$env:Path"

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "[*] installing socketai CLI from $here\socketai-cli"
python -m pipx install --force "$here\socketai-cli"

# Configure stack dir — call socketai via its full path to avoid PATH lookup quirks
$socketaiExe = Join-Path $localBin "socketai.exe"
if (Test-Path $socketaiExe) {
    & $socketaiExe config --stack-dir "$here"
    Write-Host "[ok] installed and configured."
} else {
    Write-Warning "socketai.exe not found at $socketaiExe. After restarting PowerShell, run: socketai config --stack-dir `"$here`""
}

Write-Host ""
Write-Host "Open a NEW PowerShell window, then:"
Write-Host "  socketai start          # bring up the stack (first run takes 3-6 min)"
Write-Host "  socketai                # interactive chat"