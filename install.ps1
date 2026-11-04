# PowerShell 5.1+. This file is ASCII to avoid Windows PowerShell encoding issues.
$ErrorActionPreference = 'Stop'
$taskProbe = 'import sys,sqlite3; assert sys.version_info >= (3,9); sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE t USING fts5(x)")'
foreach ($taskCandidate in @('py','python','python3')) {
    if (Get-Command $taskCandidate -ErrorAction SilentlyContinue) {
        $taskPrefix = @()
        if ($taskCandidate -eq 'py') { $taskPrefix = @('-3') }
        & $taskCandidate @taskPrefix -c $taskProbe 2>$null
        if ($LASTEXITCODE -eq 0) {
            & $taskCandidate @taskPrefix -X utf8 (Join-Path $PSScriptRoot 'install.py') @args
            exit $LASTEXITCODE
        }
    }
}
Write-Host 'Python 3.9+ with SQLite FTS5 is required. See docs/INSTALL.md.'
exit 2
