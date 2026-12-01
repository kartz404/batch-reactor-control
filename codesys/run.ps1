# Build the CODESYS project from codesys/src and run the OQ tests on the CODESYS
# simulation runtime, then write docs/CODESYS_OQ_results.md.
# Usage (from the repo root):  powershell -File codesys\run.ps1
param(
    [string]$Codesys = "C:\Program Files\CODESYS 3.5.22.40\CODESYS\Common\CODESYS.exe",
    [string]$Profile = "CODESYS V3.5 SP22 Patch 4"
)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:BRC_CODESYS_DIR = $here
$p = Start-Process -FilePath $Codesys -Wait -PassThru -NoNewWindow -ArgumentList `
    "--profile=`"$Profile`"", "--noUI", "--runscript=`"$here\build_and_test.py`""
Write-Host "CODESYS exit code $($p.ExitCode)"
Get-Content "$here\out\build_log.txt" | Select-String "BUILD|STOP|EXCEPTION|done"
python "$here\report.py"
