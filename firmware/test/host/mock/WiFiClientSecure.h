#pragma once
#include "WiFi.h"
struct WiFiClientSecure {
  void setCACert(const char*) {}
  void setHandshakeTimeout(int) {}
  void stop() {}
  void setConnectionTimeout(uint32_t) {}
  int connect(IPAddress ip, int port, const char* host, const char* ca, const char*, const char*);  // broker lokal
};
