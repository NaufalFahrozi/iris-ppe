// Daftar broker MQTT, dicoba berurutan. Broker lokal (kalau disiapkan lewat broker/local_broker.py setup) didahulukan,
// broker publik jadi cadangan. Dua-duanya TLS dengan verifikasi sertifikat.
#pragma once
#include "ca_cert.h"
#include "config.h"

struct Broker {
  const char* label;
  const char* mdnsName;  // nama laptop di jaringan lokal; nullptr = `host` bisa langsung dipakai
  const char* host;      // alamat, atau IP cadangan kalau mDNS tidak menjawab
  const char* tlsName;   // nama di sertifikat
  int port;
  const char* username;  // kosong = tanpa login
  const char* password;
  const char* ca;
};

#if !defined(IRIS_WOKWI) && __has_include("local_broker.h")
#define IRIS_LOCAL_BROKER
#include "local_broker.h"
#endif

static const Broker BROKERS[] = {
#ifdef IRIS_LOCAL_BROKER
    {"lokal", LOCAL_BROKER_NAME, LOCAL_BROKER_IP, LOCAL_BROKER_TLS_NAME, LOCAL_BROKER_PORT, LOCAL_BROKER_USERNAME,
     LOCAL_BROKER_PASSWORD, LOCAL_BROKER_CA},
#endif
    {"publik", nullptr, MQTT_HOST, MQTT_HOST, MQTT_PORT, MQTT_USERNAME, MQTT_PASSWORD, CA_CERT},
};
constexpr int BROKER_COUNT = sizeof(BROKERS) / sizeof(BROKERS[0]);
