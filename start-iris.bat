@echo off
rem IRIS launcher: double-click, pilih mode dari menu. Dashboard dan vision dibuka di jendela masing-masing.
rem ESP32: rakitan fisik (modenya dipindah dari dashboard) atau simulasi wokwi.com (tombol play dan slide switch diklik manual).
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title IRIS Launcher

set "PY=.venv\Scripts\python.exe"
set "WOKWI=https://wokwi.com/projects/479194485722835969"
set "DASH=http://localhost:8501"

rem ---------- Pemeriksaan awal ----------
if not exist "%PY%" (
  echo [X] Folder .venv belum ada. Ikuti bagian "Coba sendiri" di README.md.
  goto :end
)
"%PY%" -c "import sys" >nul 2>&1
if errorlevel 1 (
  echo [X] Python untuk .venv belum terpasang. Jalankan:  uv python install 3.12.12
  goto :end
)
if not exist "models\iris-best.pt" (
  echo [X] Model belum ada di models\iris-best.pt. Download dari GitHub Releases ^(lihat README.md^).
  goto :end
)

:menu
cls
echo ==============================================
echo   IRIS - Smart PPE Compliance Gate ^& Monitoring
echo ==============================================
echo.
echo   1. Gerbang  (helm + rompi)
echo   2. Zona     (helm + rompi)
echo   3. Simulator tanpa kamera (data contoh)
echo   4. Dashboard, kamera gerbang dan zona dipilih di layarnya
echo   5. Dashboard simulasi (tanpa internet/ESP32/kamera)
echo   0. Keluar
echo.
set "CHOICE="
set /p "CHOICE=Pilih nomor: "

set "NODE=gate1"
set "PREVIEW=8765"
set "ROLE=GATE (kiri)"
set "TAB=Gerbang"
if "%CHOICE%"=="1" goto :vision
if "%CHOICE%"=="2" (set "NODE=zoneA" & set "PREVIEW=8766" & set "ROLE=ZONE (kanan)" & set "TAB=Zona" & goto :vision)
if "%CHOICE%"=="3" goto :simulator
if "%CHOICE%"=="4" (call :broker & call :dashboard & goto :end)
if "%CHOICE%"=="5" (set "DASHARGS=-- --sim" & call :dashboard & goto :end)
if "%CHOICE%"=="0" goto :end
goto :menu

:vision
echo.
echo Kamera yang terbaca:
"%PY%" vision\cameras.py
set "CAM=JETE-W7"
set /p "CAM=Nama atau nomor kamera [Enter = JETE-W7]: "
call :askesp
call :checkgpu
call :broker
call :dashboard
call :esp32
echo.
echo Menjalankan vision: kamera %CAM%, node %NODE%
echo Tutup dengan menekan q di jendela "IRIS vision".
start "IRIS Vision (%NODE%)" cmd /k ""%PY%" vision\run_vision.py --source "%CAM%" --node %NODE% --show --preview-port %PREVIEW%"
goto :end

:simulator
set "NODE=gate1"
set "SCEN=demo"
set /p "SIMZ=Mode simulator - 1 = Gerbang, 2 = Zona [Enter = 1]: "
if "%SIMZ%"=="2" (set "NODE=zoneA" & set "ROLE=ZONE (kanan)" & set "TAB=Zona" & set "SCEN=zone-escalation")
call :askesp
call :broker
call :dashboard
call :esp32
start "IRIS Simulator (%NODE%)" cmd /k ""%PY%" vision\sim_publisher.py --node %NODE% --scenario %SCEN% --loop"
goto :end

rem ---------- Subrutin ----------
:broker
rem Broker lokal dipakai otomatis kalau sudah disiapkan (broker\local_broker.py setup); tanpa itu broker publik
if not exist "broker\local\server.crt" exit /b
set "IRIS_BROKER=local"
"%PY%" -c "import socket; socket.create_connection(('localhost', 8883), 2)" >nul 2>&1
if errorlevel 1 (
  echo Menyalakan broker lokal...
  start "IRIS Broker" /min cmd /k ""%PY%" broker\local_broker.py run"
  ping -n 3 127.0.0.1 >nul
) else (
  echo Broker lokal sudah berjalan.
)
exit /b

:dashboard
rem cek langsung ke alamat dashboard (netstat tidak selalu menampilkan port ini)
"%PY%" -c "import urllib.request as u; u.urlopen('%DASH%', timeout=2)" >nul 2>&1
if errorlevel 1 (
  echo Menyalakan dashboard...
  start "IRIS Dashboard" cmd /k ""%PY%" -m streamlit run dashboard\app.py %DASHARGS%"
  ping -n 7 127.0.0.1 >nul
) else (
  echo Dashboard sudah berjalan. Sumber data ^(Live/Simulasi^) bisa diganti lewat tombol di kanan atas.
)
start "" "%DASH%"
exit /b

:askesp
set "ESP=1"
set /p "ESP=ESP32 - 1 = rakitan fisik, 2 = simulasi Wokwi [Enter = 1]: "
exit /b

:esp32
if "%ESP%"=="2" (call :wokwi) else (call :board)
exit /b

:board
echo.
echo ---------------- Rakitan fisik ESP32 ----------------
echo  1. Colok ESP32 ke USB, tunggu layarnya menyala
echo  2. Alatnya masih di titik lain? Dashboard, tab %TAB%, klik "Pindahkan alat ke sini"
echo  3. Hotspot WiFi harus 2,4 GHz dan WPA2, ESP32 tidak bisa 5 GHz
echo ------------------------------------------------------
exit /b

:wokwi
start "" "%WOKWI%"
echo.
echo ---------------- Langkah di wokwi.com ----------------
echo  1. Klik tombol play hijau, tunggu "[MQTT] connected" (+-30 detik)
echo  2. Slide switch SOURCE ke kiri (LIVE)
echo  3. Slide switch ROLE ke %ROLE%
echo ------------------------------------------------------
exit /b

:checkgpu
"%PY%" -c "import sys, torch; sys.exit(0 if torch.cuda.is_available() else 1)" >nul 2>&1
if errorlevel 1 (
  echo [!] GPU tidak terdeteksi: vision akan lambat. Colok charger; jika baru bangun dari sleep, restart laptop.
) else (
  echo [OK] GPU terdeteksi.
)
exit /b

:end
echo.
pause
