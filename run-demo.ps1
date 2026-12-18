<#
.SYNOPSIS
  Mở giao diện web của demo: trang demo (R-06) và công cụ phát hiện (X-06).

.DESCRIPTION
  Gọi `python -m sbpvd.demo.webapp` trong implement/. Trình duyệt tự mở trang demo
  http://127.0.0.1:8765/demo (dùng khi trình bày); đợi cửa sổ này in "Trang demo sẵn sàng".
  Công cụ phát hiện ở http://127.0.0.1:8765, trang phụ khi hỏi đáp ở http://127.0.0.1:8765/toan-trinh.
  Dừng bằng Ctrl+C trong cửa sổ này. Hướng dẫn: implement/docs/demo-guide.md, mục 9 đến 11.

.EXAMPLE
  .\run-demo.ps1                 # checkpoint final, mở trình duyệt
  .\run-demo.ps1 -Port 9000      # đổi cổng nếu 8765 đang bận
  .\run-demo.ps1 -NoBrowser      # không tự mở trình duyệt
  .\run-demo.ps1 -Ensemble       # bộ gộp 3 mô hình của X-09 thay cho checkpoint final

  Nếu Windows chặn chạy script: powershell -ExecutionPolicy Bypass -File .\run-demo.ps1
#>
param(
    [int] $Port = 8765,
    [string] $Checkpoint = "",
    [switch] $NoBrowser,
    [switch] $Ensemble,
    [string] $Python = ""
)

$ErrorActionPreference = "Stop"
$impl = Join-Path $PSScriptRoot "implement"
if (-not $Python) {
    foreach ($candidate in @((Join-Path $impl ".venv\Scripts\python.exe"), (Join-Path $impl ".venv/bin/python"))) {
        if (Test-Path $candidate) { $Python = $candidate; break }
    }
}
if (-not $Python) { $Python = "python" }

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"

$cliArgs = @("-m", "sbpvd.demo.webapp", "--port", "$Port")
if ($Checkpoint) { $cliArgs += @("--checkpoint", $Checkpoint) }
if ($Ensemble) { $cliArgs += "--ensemble" }
if ($NoBrowser) { $cliArgs += "--no-browser" }

Push-Location $impl
try {
    & $Python @cliArgs
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $code
