// IRIS — konfigurasi pin dan konstanta. Detail & alasan: docs/design.md
// Build Wokwi (env `wokwi` di platformio.ini, atau export_wokwi_web.py) mendefinisikan IRIS_WOKWI.
#pragma once

// Mode TEST (tombol PERSON/HELMET/VEST meniru kamera) hanya ada di simulasi. Di rakitan fisik ketiga pinnya dipakai
// layar pekerja.
#ifdef IRIS_WOKWI
#define IRIS_TEST_INPUTS
#define IRIS_OLED  // OLED hanya ada di simulasi; alat asli memakai LED matrix dan dashboard
#endif

// ---- Pin (lihat docs/design.md bagian 3): input di sisi kiri board, output di sisi kanan ----
// Output (sisi kanan, urut dari atas)
constexpr int PIN_BUZZER = 23;
#ifdef IRIS_OLED
constexpr int PIN_SDA = 22;
constexpr int PIN_SCL = 21;
constexpr int OLED_ADDR = 0x3C;
#endif
constexpr int PIN_SERVO = 19;
constexpr int PIN_LED_GREEN = 18;
constexpr int PIN_LED_YELLOW = 17;
constexpr int PIN_LED_RED = 16;
// Input (sisi kiri, urut dari atas); semua ke GND dengan pull-up internal (aktif LOW)
constexpr int PIN_BTN_RESET = 14;
#ifdef IRIS_TEST_INPUTS
constexpr int PIN_SW_ROLE = 32;     // ke GND = GATE, lepas = ZONE; rakitan fisik memakai dashboard
constexpr int PIN_SW_SOURCE = 33;   // ke GND = LIVE (MQTT), lepas = TEST (tombol)
constexpr int PIN_BTN_PERSON = 25;
constexpr int PIN_BTN_HELMET = 26;
constexpr int PIN_BTN_VEST = 27;
#else
// Layar pekerja MAX7219 32x8 (output)
constexpr int PIN_MATRIX_DIN = 25;
constexpr int PIN_MATRIX_CS = 26;
constexpr int PIN_MATRIX_CLK = 27;
#endif

// ---- Jenis buzzer ----
#ifdef IRIS_WOKWI
constexpr bool BUZZER_ACTIVE = false;  // buzzer Wokwi = piezo pasif, butuh nada PWM
#else
constexpr bool BUZZER_ACTIVE = true;   // rakitan fisik: buzzer aktif (bunyi cukup dengan HIGH)
#endif

// ---- Jaringan & MQTT (broker publik, tidak ada rahasia; lihat docs/design.md bagian 5) ----
// SSID/password WiFi asli ada di secrets.h (tidak di-commit; salin dari secrets.example.h).
// Tanpa secrets.h (atau pada build Wokwi), firmware memakai WiFi virtual Wokwi.
#if !defined(IRIS_WOKWI) && __has_include("secrets.h")
#include "secrets.h"
constexpr int WIFI_CHANNEL = 0;                      // 0 = cari otomatis (hotspot asli)
#else
#define WIFI_SSID "Wokwi-GUEST"
#define WIFI_PASSWORD ""
constexpr int WIFI_CHANNEL = 6;                      // channel 6 mempercepat koneksi Wokwi-GUEST
#endif
constexpr const char* MQTT_HOST = "broker.hivemq.com";
constexpr int MQTT_PORT = 8883;                      // TLS
constexpr const char* MQTT_USERNAME = "";            // kosong untuk broker publik
constexpr const char* MQTT_PASSWORD = "";
#ifndef IRIS_TOPIC_PREFIX  // build uji memakai prefix lain supaya tidak mengganggu node asli
#define IRIS_TOPIC_PREFIX "sic8-montblanc/iris"
#endif
constexpr const char* MQTT_TOPIC_PREFIX = IRIS_TOPIC_PREFIX;
constexpr unsigned long NET_RETRY_MS = 5000;

// ---- Identitas node ----
constexpr const char* NODE_GATE = "gate1";
constexpr const char* NODE_ZONE = "zoneA";
constexpr const char* BOARD_ID = "board1";  // alamat perintah mode; beda untuk tiap ESP32 kalau alatnya lebih dari satu

// ---- Waktu (nilai awal, difinalkan saat pengujian) ----
constexpr unsigned long FAILSAFE_TIMEOUT_MS = 8000;  // tanpa data selama ini -> FAULT (5 s memicu FAULT palsu
                                                     // akibat jeda broker publik saat uji video, 2026-10-29)
constexpr unsigned long GRANT_FRESH_MS = 2000;       // izin baru hanya dari data yang tidak lebih tua dari ini
constexpr unsigned long BACKLOG_HOLD_MAX_MS = 8000;  // setelah data tersendat, izin ditahan 1/4 lama jedanya (dari
                                                     // GRANT_FRESH_MS sampai nilai ini) supaya antrean lama habis dulu
#ifndef IRIS_OPEN_WINDOW_MS                          // tes pembanding dengan firmware Stage 3 memakai 5000
#define IRIS_OPEN_WINDOW_MS 0
#endif
constexpr unsigned long OPEN_LIMIT_MS = IRIS_OPEN_WINDOW_MS;  // 0 = palang terbuka selama orangnya patuh dan masih ada
constexpr unsigned long GATE_UNSURE_MS = 3000;       // palang terbuka ditutup kalau data tersendat, gambar gelap, atau
                                                     // ada orang yang belum dinilai selama ini
constexpr unsigned long FLOW_STEP_MS = 500;          // jeda antarpesan yang masih dihitung "mengalir" (normalnya 200 ms)
#ifndef IRIS_GATE_EMPTY_HOLD_MS                      // tes pembanding dengan firmware Stage 3 memakai 0
#define IRIS_GATE_EMPTY_HOLD_MS 1000
#endif
constexpr unsigned long GATE_EMPTY_HOLD_MS = IRIS_GATE_EMPTY_HOLD_MS;  // orang hilang sekejap tidak menutup palang
constexpr unsigned long GATE_REARM_MS = 2000;        // jeda tutup sebelum boleh buka lagi
constexpr float ZONE_WARN_S = 3.0;                   // pelanggaran < ini diabaikan
constexpr float ZONE_ALARM_S = 8.0;                  // batas eskalasi ke alarm
constexpr unsigned long ZONE_NO_PPE_HOLD_MS = 1000;  // tanpa_apd harus bertahan selama ini sebelum alarm langsung
constexpr unsigned long ZONE_EMPTY_HOLD_MS = 2000;   // orang hilang dari kamera < ini tidak mengakhiri peringatan
constexpr unsigned long STATUS_PERIOD_MS = 5000;     // status periodik
constexpr unsigned long DEBOUNCE_MS = 30;

// ---- Aktuator ----
constexpr int SERVO_CLOSED_DEG = 0;
constexpr int SERVO_OPEN_DEG = 90;
#ifndef IRIS_GATE_MOVE_MS                            // tes logic memakai 0
#define IRIS_GATE_MOVE_MS 500
#endif
constexpr unsigned long GATE_MOVE_MS = IRIS_GATE_MOVE_MS;  // lama palang naik atau turun; 0 = langsung lompat (cara lama)
constexpr int BUZZER_FREQ_HZ = 2000;
constexpr bool MATRIX_DIN_LEFT = false;              // true kalau konektor DIN layar di kiri dilihat dari depan
constexpr int MATRIX_INTENSITY = 3;                  // 0-15; arus naik bersama angka ini, USB dibagi dengan servo
constexpr unsigned long MATRIX_WORD_MS = 800;        // lama tiap kata saat bergantian
