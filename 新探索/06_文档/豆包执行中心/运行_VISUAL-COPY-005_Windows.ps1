# AI-CAR-VISUAL-COPY-005 Windows 定向与全量回归执行器
# 在仓库外 detached worktree 中运行；日志写入系统临时目录，不污染仓库。
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$ScriptRoot = Join-Path $ProjectRoot "新探索\05_脚本"
$TestRoot = Join-Path $ScriptRoot "tests"
if (-not (Test-Path $TestRoot)) { throw "找不到测试目录：$TestRoot" }

$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$LogRoot = Join-Path $env:TEMP "AI-CAR-VISUAL-COPY-005-$Stamp"
New-Item -ItemType Directory -Path $LogRoot -Force | Out-Null
$Results = New-Object System.Collections.Generic.List[object]

function Invoke-Logged {
    param([string]$Name, [string[]]$Arguments)
    $Log = Join-Path $LogRoot ($Name + ".log")
    Write-Host ">>> $Name"
    Push-Location $ScriptRoot
    try {
        & python @Arguments *> $Log
        $Code = $LASTEXITCODE
    }
    finally { Pop-Location }
    $Results.Add([pscustomobject]@{ Name = $Name; ExitCode = $Code; Log = $Log })
    if ($Code -ne 0) { Write-Warning "$Name failed (exit $Code); log: $Log" }
    else { Write-Host "$Name PASS" }
}

$Patterns = @(
    "test_receipt_history_and_move.py",
    "test_editorial_visual_plan.py",
    "test_editorial_visual_assets.py",
    "test_editorial_visual_media.py",
    "test_editorial_visual_storyboard.py",
    "test_editorial_visual_workflow.py",
    "test_photo_composition.py",
    "test_editorial_shot_templates.py"
)
foreach ($Pattern in $Patterns) {
    $SafeName = [IO.Path]::GetFileNameWithoutExtension($Pattern)
    Invoke-Logged -Name $SafeName -Arguments @("-m", "unittest", "discover", "-s", "tests", "-p", $Pattern, "-v")
}

Invoke-Logged -Name "compileall" -Arguments @("-m", "compileall", "-q", "core", "tests")

$LockContentionCode = @'
import sys
import unittest
sys.path.insert(0, 'tests')
name = 'test_receipt_history_and_move.ReceiptHistoryTests.test_multiprocess_same_key_no_history_loss'
runner = unittest.TextTestRunner(verbosity=1)
for round_number in range(30):
    result = runner.run(unittest.defaultTestLoader.loadTestsFromName(name))
    if not result.wasSuccessful():
        print('lock-contention stress failed on round', round_number + 1)
        sys.exit(1)
'@
Invoke-Logged -Name "same-key-lock-contention-30-rounds" -Arguments @("-c", $LockContentionCode)

$ConcurrencyCode = @'
import sys
import unittest
sys.path.insert(0, 'tests')
name = 'test_receipt_history_and_move.ReceiptHistoryTests.test_mechanism_marker_initialization_is_multiprocess_safe'
runner = unittest.TextTestRunner(verbosity=2)
for _ in range(10):
    result = runner.run(unittest.defaultTestLoader.loadTestsFromName(name))
    if not result.wasSuccessful():
        sys.exit(1)
'@
Invoke-Logged -Name "concurrency-init-10-rounds" -Arguments @("-c", $ConcurrencyCode)

for ($Round = 1; $Round -le 3; $Round++) {
    Invoke-Logged -Name ("full-suite-round-" + $Round) -Arguments @("-m", "unittest", "discover", "-s", "tests", "-v")
}

Write-Host ""
Write-Host "=== SUMMARY ==="
$Results | Format-Table -AutoSize
Write-Host "Logs: $LogRoot"
$Failures = @($Results | Where-Object { $_.ExitCode -ne 0 })
if ($Failures.Count -gt 0) {
    Write-Error "$($Failures.Count) test step(s) failed. Inspect logs above."
    exit 1
}
Write-Host "All automated test steps passed. Mutation tests and worktree checks remain separate manual steps."
exit 0
