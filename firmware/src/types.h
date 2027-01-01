// Tipe bersama antar modul.
#pragma once
#include <Arduino.h>

enum class Role { GATE, ZONE };
enum class Source { LIVE, TEST };
enum class State { FAULT, IDLE, GRANTED, DENIED, NORMAL, WARNING, ALARM };
enum class Driver { ML, RULE, TEST };  // asal kelas: classifier, fallback aturan (detection tanpa prediksi), tombol

enum class Hold { NONE, DATA, DARK, PEOPLE };  // kenapa izin baru ditahan

// Hasil prediksi terakhir (dari MQTT atau dari tombol uji)
struct Snapshot {
  String cls = "";                // kelas ternormalisasi; "" = belum ada data
  float conf = -1;                // confidence model 0..1; -1 = tidak ada
  String model = "";
  Driver driver = Driver::ML;
  int personCount = 0;
  int pending = 0;                // orang di area yang belum cukup lama terlihat untuk dinilai
  bool dark = false;              // gambar terlalu gelap: orang bisa tidak terbaca sama sekali
  float maxViolationS = -1;       // durasi dari server; -1 = tidak ada, pakai timer lokal
  float longestViolationS = -1;   // pelanggar terlama di area, walau bukan yang terberat; untuk batas peringatan/alarm
  float afterAckViolationS = -1;  // sama, tapi hanya yang mulai melanggar sesudah RESET; -1 = tidak ada
  unsigned long receivedMs = 0;   // 0 = belum pernah menerima data
};
