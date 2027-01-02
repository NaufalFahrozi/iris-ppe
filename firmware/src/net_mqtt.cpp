#include "net_mqtt.h"

#include <ArduinoJson.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>

#include "app.h"
#include "brokers.h"
#include "detection.h"
#include "inputs.h"
#include "report.h"
#include "state_machine.h"
#include "trace.h"

static WiFiClientSecure tlsClient;
static PubSubClient mqtt(tlsClient);
static bool wifiUp = false;
static unsigned long lastWifiAttemptMs = 0, lastMqttAttemptMs = 0;
static int brokerIndex = 0;  // broker yang dicoba berikutnya

#ifdef IRIS_LOCAL_BROKER
#include <ESPmDNS.h>
constexpr uint32_t MDNS_TIMEOUT_MS = 1500;
constexpr int32_t LOCAL_CONNECT_TIMEOUT_MS = 3000;  // laptop di WiFi yang sama; lebih lama dari ini berarti tidak ada

// Alamat laptop bisa berubah tiap tersambung ke hotspot, jadi namanya dicari dulu; IP saat setup cuma cadangan
static IPAddress findLocal(const Broker& b) {
  static bool started = MDNS.begin(nodeName());
  IPAddress ip;
  if (started) ip = MDNS.queryHost(b.mdnsName, MDNS_TIMEOUT_MS);
  if (ip == IPAddress()) ip.fromString(b.host);
  return ip;
}
#endif

// Siapkan sambungan ke broker ini. Untuk broker lokal TLS dibuka di sini supaya sertifikat dicek terhadap namanya,
// bukan IP-nya; PubSubClient memakai sambungan yang sudah terbuka.
static bool openBroker(const Broker& b) {
  tlsClient.setCACert(b.ca);
  mqtt.setServer(b.host, b.port);
#ifdef IRIS_LOCAL_BROKER
  tlsClient.setConnectionTimeout(b.mdnsName ? LOCAL_CONNECT_TIMEOUT_MS : 30000);
  if (b.mdnsName) return tlsClient.connect(findLocal(b), b.port, b.tlsName, b.ca, nullptr, nullptr);
#endif
  return true;
}

bool mqttConnected() { return mqtt.connected(); }

void mqttPublish(const char* leaf, const String& payload, bool retained) {
  if (!mqtt.connected()) return;
  String topic = topicFor(leaf);
  if (!mqtt.publish(topic.c_str(), payload.c_str(), retained)) Serial.printf("[MQTT] publish failed topic=%s\n", topic.c_str());
}

void mqttReconnect() {
  if (mqtt.connected()) mqtt.disconnect();
}

static void onHeartbeat() {
  if (app.lastHeartbeatMs == 0 || millis() - app.lastHeartbeatMs > FAILSAFE_TIMEOUT_MS) Serial.println("[MQTT] heartbeat ok");
  app.lastHeartbeatMs = millis();
}

static void onDetection(const JsonDocument& doc, uint32_t rxUs) {
  Snapshot s;
  if (const char* error = parseDetection(doc, s)) {
    Serial.printf("[MQTT] detection ditolak: %s\n", error);
    return;
  }
  noteArrival();
  if (isTest()) return;  // mode TEST memakai tombol
  if (long seq = doc["seq"] | 0L) traceReceived(seq, rxUs);
  commitSnapshot(s);
}

static void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  uint32_t rxUs = micros();
  String t(topic);
  if (t == heartbeatTopic()) {
    onHeartbeat();
    return;
  }
  JsonDocument doc;
  if (deserializeJson(doc, payload, length)) {
    Serial.printf("[MQTT] invalid JSON on %s\n", topic);
    return;
  }
  if (t == modeTopic()) {
    String mode = doc["mode"] | "";
    Serial.printf("[MQTT] rx mode=%s\n", mode.substring(0, 12).c_str());
    if (mode == "gate") requestRole(Role::GATE);
    if (mode == "zone") requestRole(Role::ZONE);
  } else if (t == topicFor("detection")) {
    onDetection(doc, rxUs);
  } else if (t == topicFor("override")) {
    const char* cmd = doc["cmd"] | "";
    Serial.printf("[MQTT] rx override cmd=%s\n", cmd);
    if (!strcmp(cmd, "reset")) handleReset("mqtt");
  }
}

void beginNetwork() {
  WiFi.mode(WIFI_STA);
  tlsClient.setHandshakeTimeout(30);  // detik; 8 s terlalu singkat untuk simulasi di browser wokwi.com
  mqtt.setBufferSize(2048);           // payload detection: ~350 byte untuk 1 orang, +~95 byte/orang (default 256)
  mqtt.setCallback(onMqttMessage);
}

static bool wifiReady(unsigned long now) {
  if (WiFi.status() == WL_CONNECTED) {
    if (!wifiUp) {
      wifiUp = true;
      Serial.printf("[NET] wifi connected ip=%s\n", WiFi.localIP().toString().c_str());
      // Alamat IP time.google.com, bukan namanya: pencarian nama NTP yang belum selesai membuat board restart sendiri
      // saat nama broker dicari bersamaan (assert udp_new_ip_type di lwIP).
      configTime(0, 0, "216.239.35.0", "216.239.35.4");
    }
    return true;
  }
  if (wifiUp) {
    wifiUp = false;
    Serial.println("[NET] wifi lost");
    tlsClient.stop();   // sesi lama tidak dipakai lagi: begitu WiFi kembali, langsung sambung baru
    mqtt.connected();   // PubSubClient baru mencatat sesinya putus kalau ditanya
  }
  if (lastWifiAttemptMs == 0 || now - lastWifiAttemptMs > 2 * NET_RETRY_MS) {
    lastWifiAttemptMs = now;
    Serial.printf("[NET] wifi connecting ssid=%s\n", WIFI_SSID);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD, WIFI_CHANNEL);
  }
  return false;
}

static bool connectMqtt() {
  // Handshake TLS bisa menahan loop lama: kunci gerbang dulu agar tidak tertahan dalam keadaan terbuka. Data lama ikut
  // dibuang, supaya palang tidak terbuka lagi sebelum ada data dan heartbeat baru.
  if (!isTest()) {
    if (app.state != State::FAULT) enterState(State::FAULT);
    forgetData();
    app.lastHeartbeatMs = 0;
  }
  String clientId = String("iris-") + nodeName() + "-" + String((uint32_t)ESP.getEfuseMac(), HEX);
  String willTopic = topicFor("status");
  String will = String("{\"node\":\"") + nodeName() + "\",\"state\":\"OFFLINE\"}";
  const Broker& b = BROKERS[brokerIndex];
  Serial.printf("[MQTT] connecting %s:%d (TLS) id=%s\n", b.tlsName, b.port, clientId.c_str());
  bool useAuth = strlen(b.username) > 0;
  if (!openBroker(b) || !mqtt.connect(clientId.c_str(), useAuth ? b.username : nullptr, useAuth ? b.password : nullptr,
                                      willTopic.c_str(), 0, true, will.c_str())) {
    Serial.printf("[MQTT] connect failed rc=%d\n", mqtt.state());
    brokerIndex = (brokerIndex + 1) % BROKER_COUNT;
    return false;
  }
  brokerIndex = 0;  // kalau nanti putus, mulai lagi dari broker lokal
  mqtt.subscribe(heartbeatTopic().c_str());
  mqtt.subscribe(topicFor("detection").c_str());
  mqtt.subscribe(topicFor("override").c_str());
  mqtt.subscribe(modeTopic().c_str());
  Serial.printf("[MQTT] connected, subscribed %s/{%s,server}/...\n", MQTT_TOPIC_PREFIX, nodeName());
  publishStatus();
  return true;
}

void networkLoop() {
  unsigned long now = millis();
  if (!wifiReady(now)) return;
  if (!mqtt.connected()) {
    if (lastMqttAttemptMs != 0 && now - lastMqttAttemptMs < NET_RETRY_MS) return;
    lastMqttAttemptMs = now;
    bool ok = connectMqtt();
    for (int i = 1; !ok && i < BROKER_COUNT; i++) ok = connectMqtt();  // langsung coba cadangannya
    if (isTest()) lastMqttAttemptMs = millis();  // percobaan bisa lebih lama dari jedanya; sisakan waktu untuk tombol
    if (!ok) return;
  }
  mqtt.loop();
}
