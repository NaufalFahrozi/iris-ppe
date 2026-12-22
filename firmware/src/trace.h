// Penanda waktu untuk mengukur latensi. Hanya ada di build uji (env `esp32uji`, -DIRIS_TRACE); di build biasa kosong.
// Untuk tiap detection yang membawa `seq`, node membalas ke <prefix>/<node>/trace dengan micros() di tiap titik.
// Analisisnya: vision/latency.py
#pragma once
#include <Arduino.h>

enum class TracePoint { SERVO, LED, DONE };  // DONE: setelah event, OLED, dan status selesai

#ifdef IRIS_TRACE
void traceReceived(long seq, uint32_t rxUs);
void traceMark(TracePoint p);
void traceFlush();
#else
inline void traceReceived(long, uint32_t) {}
inline void traceMark(TracePoint) {}
inline void traceFlush() {}
#endif
