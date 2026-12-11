# Uji mode zona IRIS dengan satu perintah (dari root repo):
#   & .\stage3-hardware\uji-zona\uji-zona.ps1
#   & .\stage3-hardware\uji-zona\uji-zona.ps1 -Cam 1          (kalau HP tidak tersambung, webcam USB jadi indeks 1)
#   & .\stage3-hardware\uji-zona\uji-zona.ps1 -Node gate1     (uji ulang mode gerbang)
#
# Yang dijalankan:
#   1. Dashboard Streamlit dua panel di jendela terpisah (kalau port 8501 belum dipakai)
#   2. Pencatat MQTT (FPS dari heartbeat, latency, event) di jendela terpisah
#   3. Vision di jendela ini, dengan rekam fitur CSV (tombol 1-4 = label, 0 = jeda, q = selesai)
#   4. Setelah vision ditutup: pencatat MQTT dihentikan dan laporan dibuat otomatis
# Semua hasil masuk stage3-hardware\uji-zona\hasil\ dengan cap waktu yang sama.

param(
    [string]$Cam = "2",
    [string]$Node = "zoneA"
)

$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "Virtualenv .venv tidak ditemukan di $root" -ForegroundColor Red; exit 1 }

$stamp = Get-Date -Format "yyyyMMdd-HHmm"
$out = Join-Path $PSScriptRoot "hasil"
New-Item -ItemType Directory -Force $out | Out-Null
$mqttFile = Join-Path $out "mqtt-$stamp.jsonl"
$csvFile = Join-Path $out "fitur-$stamp.csv"

Write-Host "== Uji $Node ($stamp) ==" -ForegroundColor Cyan
Write-Host "Cek dulu: hotspot HP 2.4 GHz WPA2, webcam + ESP32 tercolok, kabel ROLE D32 dilepas dari GND (zona)."
Write-Host "OLED harus menulis 'IRIS $Node'. Buka OBS SETELAH jendela vision muncul."
Write-Host ""

# 1. Dashboard
$busy = Get-NetTCPConnection -LocalPort 8501 -State Listen -ErrorAction SilentlyContinue
if ($busy) {
    Write-Host "Dashboard sudah jalan di http://localhost:8501"
} else {
    Start-Process -FilePath $py -ArgumentList "-m", "streamlit", "run", "dashboard\app.py", "--server.headless", "true" `
        -WorkingDirectory $root -WindowStyle Minimized
    Write-Host "Dashboard dinyalakan: http://localhost:8501 (dua panel, Gerbang + Zona A)"
}

# 2. Pencatat MQTT
$logger = Start-Process -FilePath $py -ArgumentList "stage3-hardware\uji-zona\mqtt_log.py", "`"$mqttFile`"" `
    -WorkingDirectory $root -WindowStyle Minimized -PassThru
Write-Host "Pencatat MQTT jalan (PID $($logger.Id)) -> $mqttFile"
Write-Host ""
Write-Host "Vision dimulai. Di jendela 'IRIS vision': tekan 1 PATUH, 2 TANPA_HELM, 3 TANPA_ROMPI, 4 TANPA_APD sesuai"
Write-Host "APD yang SEDANG dipakai aktor, 0 = jeda. Frame berisi 2 orang otomatis tidak direkam. q = selesai."
Write-Host ""

# 3. Vision (blok sampai jendela ditutup dengan q)
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONIOENCODING = "utf-8"
& $py vision\run_vision.py --source $Cam --node $Node --show --log-csv $csvFile --session "uji-$Node-$stamp"

# 4. Tutup pencatat dan buat laporan
Start-Sleep -Seconds 2
if (-not $logger.HasExited) { Stop-Process -Id $logger.Id }
Write-Host ""
Write-Host "== Laporan ==" -ForegroundColor Cyan
& $py stage3-hardware\uji-zona\analisis.py --stamp $stamp --node $Node
Write-Host ""
Write-Host "Hasil lengkap: $out" -ForegroundColor Green
