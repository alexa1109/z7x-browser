param(
    [switch]$Bootstrap,
    [string]$Version = '1.3.6',
    [int]$VersionCode = 17
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonCandidates = @('python', 'py', 'D:\anaconda\envs\py3.12\python.exe')
$pythonCommand = $null
foreach ($candidate in $pythonCandidates) {
    $resolved = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($resolved) { $pythonCommand = $resolved.Source; break }
}
if (-not $pythonCommand) { throw 'Python 3.10+ is required. Install Python or run scripts/build.py with your Python executable.' }
if ($Bootstrap) {
    & $pythonCommand (Join-Path $PSScriptRoot 'bootstrap.py')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& $pythonCommand (Join-Path $PSScriptRoot 'build.py') --version $Version --version-code $VersionCode
exit $LASTEXITCODE
