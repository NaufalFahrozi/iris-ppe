// WiFi + MQTT lewat TLS. Coba ulang tiap NET_RETRY_MS tanpa menghentikan logika lokal.
#pragma once
#include <Arduino.h>

void beginNetwork();
void networkLoop();
bool mqttConnected();
void mqttPublish(const char* leaf, const String& payload, bool retained);  // diam-diam dilewati saat offline
void mqttReconnect();  // putuskan supaya tersambung ulang dengan topic node yang baru
