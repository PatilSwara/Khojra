param([string]$PythonPath = '')
$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $project
$venvPython = Join-Path $project '.venv\Scripts\python.exe'
$venvReady = $false
if (Test-Path -LiteralPath $venvPython) {
    try {
        $ErrorActionPreference = 'Continue'
        & $venvPython -c 'import sys; assert sys.version_info[:2] == (3, 12)' 2>$null
        $venvReady = ($LASTEXITCODE -eq 0)
    } catch {
        $venvReady = $false
    } finally {
        $ErrorActionPreference = 'Stop'
    }
}
if (-not $venvReady) {
    if (-not $PythonPath) {
        $candidates = @()
        $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
        if ($pyLauncher) { $candidates += $pyLauncher.Source }
        $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
        if ($pythonCommand) { $candidates += $pythonCommand.Source }
        $bundles = Get-ChildItem -LiteralPath (Join-Path $env:ProgramFiles 'WindowsApps') -Directory -Filter 'OpenAI.CodexPrimaryRuntime*' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending
        foreach ($bundle in $bundles) { $candidates += (Join-Path $bundle.FullName 'dependencies\python\python.exe') }
        foreach ($candidate in $candidates) {
            if (-not (Test-Path -LiteralPath $candidate)) { continue }
            & $candidate -c 'import sys, ensurepip; assert sys.version_info[:2] == (3, 12)' 2>$null
            if ($LASTEXITCODE -eq 0) { $PythonPath = $candidate; break }
        }
    }
    if (-not $PythonPath) { throw 'Python 3.12 was not found. Install it or pass -PythonPath.' }
    & $PythonPath -m venv --clear (Join-Path $project '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create Python environment.' }
}
& $venvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Python package installation failed.' }
npm.cmd ci
if ($LASTEXITCODE -ne 0) { throw 'Root package installation failed.' }
npm.cmd ci --prefix frontend
if ($LASTEXITCODE -ne 0) { throw 'Frontend package installation failed.' }
Write-Host 'Khojra packages ready. No jobs API request was made.'
