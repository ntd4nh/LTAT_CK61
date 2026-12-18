<#
.SYNOPSIS
  Chạy toàn bộ thí nghiệm của đồ án (I-04, E-04): từ data-v1 đến bảng kết quả, hình, demo và mẫu lỗi.

.DESCRIPTION
  Gọi `python -m sbpvd.scripts.run_full` trong implement/. Bị ngắt (tắt máy, Ctrl+C, mất điện) thì chạy lại
  ĐÚNG lệnh cũ: run đã xong được bỏ qua, run đang dở chạy tiếp từ epoch cuối.
  Hướng dẫn đầy đủ: implement/docs/reproduce.md.

.EXAMPLE
  .\run-full.ps1 -Check              # 1) kiểm tra kỹ thuật trên dữ liệu thật + ước tính thời gian (không đọc test)
  .\run-full.ps1 -Grid full          # 2) lưới đầy đủ của P-04 mục 6.1
  .\run-full.ps1 -Grid reduced       #    hoặc lưới thu gọn (ghi rõ trong registry và báo cáo)
  .\run-full.ps1 -Mock               # chạy thử trọn chuỗi trên dữ liệu giả (vài phút)
  .\run-full.ps1 -X01 -Grid reduced  # X-01 (so lớp GNN như RQ3 của bài báo), chỉ sau khi E-04 xong
  .\run-full.ps1 -X08                # X-08 (SmartCheck), sau khi chạy sbpvd.eval.smartcheck_baseline; không huấn luyện
  .\run-full.ps1 -X09                # X-09 (gộp 3 mô hình SS-GNN của E-04); không huấn luyện
  .\run-full.ps1 -X05 -Check         # X-05 (cạnh def-use): ước tính thời gian; bỏ -Check để chạy (lưới full)
  .\run-full.ps1 -X04 -Check         # X-04 (tràn số): ước tính thời gian; chạy thật: -X04 -Grid reduced

  Nếu Windows chặn chạy script: powershell -ExecutionPolicy Bypass -File .\run-full.ps1 -Grid full
#>
param(
    [ValidateSet("full", "reduced")] [string] $Grid = "full",
    [string] $Device = "auto",
    [switch] $Check,
    [switch] $Mock,
    [switch] $PostTrainAgent,
    [switch] $X01,
    [switch] $X08,
    [switch] $X05,
    [switch] $X04,
    [switch] $X09,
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
if (-not $env:OPENBLAS_NUM_THREADS) { $env:OPENBLAS_NUM_THREADS = "1" }

$cliArgs = @("-m", "sbpvd.scripts.run_full", "--device", $Device)
if ($Mock) { $cliArgs += @("--mock", "--grid", "smoke", "--report-mock") } else { $cliArgs += @("--grid", $Grid) }
if ($Check) { $cliArgs += "--check" }
if ($PostTrainAgent) { $cliArgs += "--post-train-agent" }
if ($X01) { $cliArgs += "--x01" }
if ($X08) { $cliArgs += "--x08" }
if ($X05) { $cliArgs += "--x05" }
if ($X04) { $cliArgs += "--x04" }
if ($X09) { $cliArgs += "--x09" }

Write-Host "Python: $Python"
Write-Host "Lệnh:   python $($cliArgs -join ' ')   (trong implement/)"
Push-Location $impl
try {
    & $Python @cliArgs
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($code -eq 130) { Write-Host "Bị ngắt. Chạy lại đúng lệnh này để chạy tiếp." }
exit $code
