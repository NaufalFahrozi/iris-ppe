#pragma once
#include "Arduino.h"
#define WL_CONNECTED 3
#define WIFI_STA 1
struct IPAddress {
  String text;
  bool operator==(const IPAddress& o) const { return text == o.text; }
  bool fromString(const char* s) { text = s; return true; }
  String toString() const { return text; }
};
struct WiFiMock {
  int status();
  void begin(const char*, const char*, int = 0);
  void mode(int) {}
  IPAddress localIP() { return {"192.0.2.10"}; }
  int RSSI() { return -50; }
};
extern WiFiMock WiFi;
