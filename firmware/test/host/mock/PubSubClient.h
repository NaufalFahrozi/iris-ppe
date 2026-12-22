#pragma once
#include "Arduino.h"
#include "WiFiClientSecure.h"
// Meniru batas ukuran PubSubClient 2.8: paket masuk yang lebih besar dari buffer dibuang tanpa callback.
struct PubSubClient {
  using Callback = void (*)(char*, byte*, unsigned int);
  explicit PubSubClient(WiFiClientSecure&) {}
  void setServer(const char*, int) {}
  bool setBufferSize(unsigned n) { size_ = n; return true; }
  void setCallback(Callback cb) { cb_ = cb; }
  bool connected();
  bool connect(const char* id, const char* user, const char* pass, const char* will, int qos, bool retain, const char* msg);
  void disconnect();
  bool subscribe(const char* topic);
  bool publish(const char* topic, const char* payload, bool retained);
  int state() { return -2; }
  bool loop();
 private:
  unsigned size_ = 256;
  Callback cb_ = nullptr;
  bool up_ = false;
};
