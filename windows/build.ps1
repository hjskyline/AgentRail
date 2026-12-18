$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
python -m PyInstaller --noconfirm --clean --onedir --windowed --noupx --paths core --icon windows/AppIcon.ico --name AgentRail windows/agentrail.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
Copy-Item -Path LICENSE,README.md,README.zh-CN.md,THIRD_PARTY.md -Destination dist/AgentRail/
$pythonRoot = python -c 'import sys; print(sys.base_prefix)'
Copy-Item "$pythonRoot/LICENSE.txt" dist/AgentRail/Python-LICENSE.txt
Get-ChildItem "$pythonRoot/tcl" -Directory | Where-Object { $_.Name -match '^t(cl|k)8' } | ForEach-Object {
  if (Test-Path "$($_.FullName)/license.terms") {
    Copy-Item "$($_.FullName)/license.terms" "dist/AgentRail/$($_.Name)-license.txt"
  }
}
$proc = Start-Process -FilePath dist/AgentRail/AgentRail.exe -ArgumentList '--self-test' -PassThru
if (-not $proc.WaitForExit(45000)) { $proc.Kill(); throw 'Smoke test timed out' }
if ($proc.ExitCode -ne 0) { throw 'Windows app self-test failed' }
Compress-Archive -Path dist/AgentRail -DestinationPath dist/AgentRail-Windows-x64.zip -Force
