#pragma once
#include "Arduino.h"
#define WL_CONNECTED 3
#define WIFI_STA 1
struct IPMock { String toString() const { return "192.0.2.10"; } };
struct WiFiMock {
  int status();
  void begin(const char*, const char*, int = 0);
  void mode(int) {}
  IPMock localIP() { return {}; }
  int RSSI() { return -50; }
};
extern WiFiMock WiFi;
