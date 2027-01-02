// IRIS — firmware node ESP32 (gerbang & zona).
// Prediksi classifier datang lewat MQTT; mode TEST (tombol) hanya ada di simulasi. Rancangan dan modul: docs/design.md
// Satu-satunya "sensor" IRIS adalah kamera di server vision; input fisik ESP32 hanya tombol RESET dan jumper ROLE.
#include <Arduino.h>

#include "actuators.h"
#include "app.h"
#include "display.h"
#include "inputs.h"
#include "net_mqtt.h"
#include "report.h"
#include "state_machine.h"
#include "trace.h"

constexpr unsigned long DISPLAY_PERIOD_MS = 500;

void setup() {
  Serial.begin(115200);
  beginInputs();
  beginActuators();
  beginDisplay();
  Serial.printf("[BOOT] IRIS node=%s role=%s source=%s\n", nodeName(), isGate() ? "GATE" : "ZONE", isTest() ? "TEST" : "LIVE");
  beginNetwork();
  app.stateSince = millis();
  drawDisplay();
}

void loop() {
  static String lastCls;
  static Hold lastHold = Hold::NONE;
  static bool lastDark = false;
  static unsigned long lastDisplayMs = 0;

  networkLoop();
  readInputs();

  State next = evaluate();
  Hold hold = next == State::IDLE ? grantHold() : Hold::NONE;
  if (next != app.state || ackExpired()) {
    enterState(next);
  } else if (app.snap.cls != lastCls || hold != lastHold || app.snap.dark != lastDark) {
    Serial.printf("[STATE] %s cls=%s missing=%s\n", stateName(app.state), app.snap.cls.c_str(), missingList().c_str());
    drawDisplay();
    publishStatus();
  }
  lastCls = app.snap.cls;
  lastHold = hold;
  lastDark = app.snap.dark;
  traceFlush();

  updateIndicators();
  drawWorkerDisplay();
  if (millis() - lastDisplayMs > DISPLAY_PERIOD_MS) {  // perbarui durasi di OLED simulasi (hanya digambar jika berubah)
    lastDisplayMs = millis();
    drawDisplay();
  }
  if (millis() - app.lastStatusMs > STATUS_PERIOD_MS) {
    app.lastStatusMs = millis();
    publishStatus();
  }
  delay(10);
}
