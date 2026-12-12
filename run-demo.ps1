<#
.SYNOPSIS
  Mở giao diện web của demo (X-06): chọn mẫu, xem câu lệnh bị báo, kéo ngưỡng.

.DESCRIPTION
  Gọi `python -m sbpvd.demo.webapp` trong implement/. Trình duyệt tự mở http://127.0.0.1:8765.
  Trang toàn trình (8 bước, dùng khi trình bày): http://127.0.0.1:8765/toan-trinh, mở khi cửa sổ này in
  "Trang toàn trình sẵn sàng". Dừng bằng Ctrl+C trong cửa sổ này.
  Hướng dẫn: implement/docs/demo-guide.md, mục 9 và 10.

.EXAMPLE
  .\run-demo.ps1                 # checkpoint final, mở trình duyệt
  .\run-demo.ps1 -Port 9000      # đổi cổng nếu 8765 đang bận
  .\run-demo.ps1 -NoBrowser      # không tự mở trình duyệt

  Nếu Windows chặn chạy script: powershell -ExecutionPolicy Bypass -File .\run-demo.ps1
#>
param(
    [int] $Port = 8765,
    [string] $Checkpoint = "",
    [switch] $NoBrowser,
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
if ($NoBrowser) { $cliArgs += "--no-browser" }

Push-Location $impl
try {
    & $Python @cliArgs
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $code
