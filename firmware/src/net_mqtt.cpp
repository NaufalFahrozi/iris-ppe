#include "net_mqtt.h"

#include <ArduinoJson.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>

#include "app.h"
#include "ca_cert.h"
#include "detection.h"
#include "inputs.h"
#include "report.h"
#include "state_machine.h"
#include "trace.h"

static WiFiClientSecure tlsClient;
static PubSubClient mqtt(tlsClient);
static bool wifiUp = false;
static unsigned long lastWifiAttemptMs = 0, lastMqttAttemptMs = 0;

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
  if (isTest()) return;  // mode TEST memakai tombol
  Snapshot s;
  if (const char* error = parseDetection(doc, s)) {
    Serial.printf("[MQTT] detection ditolak: %s\n", error);
    return;
  }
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
  if (t == topicFor("detection")) {
    onDetection(doc, rxUs);
  } else if (t == topicFor("override")) {
    const char* cmd = doc["cmd"] | "";
    Serial.printf("[MQTT] rx override cmd=%s\n", cmd);
    if (!strcmp(cmd, "reset")) handleReset("mqtt");
  }
}

void beginNetwork() {
  WiFi.mode(WIFI_STA);
  tlsClient.setCACert(CA_CERT);       // verifikasi sertifikat broker (bukan setInsecure)
  tlsClient.setHandshakeTimeout(30);  // detik; 8 s terlalu singkat untuk simulasi di browser wokwi.com
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(2048);           // payload detection: ~350 byte untuk 1 orang, +~95 byte/orang (default 256)
  mqtt.setCallback(onMqttMessage);
}

static bool wifiReady(unsigned long now) {
  if (WiFi.status() == WL_CONNECTED) {
    if (!wifiUp) {
      wifiUp = true;
      Serial.printf("[NET] wifi connected ip=%s\n", WiFi.localIP().toString().c_str());
      configTime(0, 0, "pool.ntp.org", "time.google.com");
    }
    return true;
  }
  if (wifiUp) {
    wifiUp = false;
    Serial.println("[NET] wifi lost");
  }
  if (lastWifiAttemptMs == 0 || now - lastWifiAttemptMs > 2 * NET_RETRY_MS) {
    lastWifiAttemptMs = now;
    Serial.printf("[NET] wifi connecting ssid=%s\n", WIFI_SSID);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD, WIFI_CHANNEL);
  }
  return false;
}

static bool connectMqtt() {
  // Handshake TLS bisa menahan loop lama: kunci gerbang dulu agar tidak tertahan dalam keadaan terbuka
  if (!isTest() && app.state != State::FAULT) enterState(State::FAULT);
  String clientId = String("iris-") + nodeName() + "-" + String((uint32_t)ESP.getEfuseMac(), HEX);
  String willTopic = topicFor("status");
  String will = String("{\"node\":\"") + nodeName() + "\",\"state\":\"OFFLINE\"}";
  Serial.printf("[MQTT] connecting %s:%d (TLS) id=%s\n", MQTT_HOST, MQTT_PORT, clientId.c_str());
  bool useAuth = strlen(MQTT_USERNAME) > 0;
  if (!mqtt.connect(clientId.c_str(), useAuth ? MQTT_USERNAME : nullptr, useAuth ? MQTT_PASSWORD : nullptr,
                    willTopic.c_str(), 0, true, will.c_str())) {
    Serial.printf("[MQTT] connect failed rc=%d\n", mqtt.state());
    return false;
  }
  mqtt.subscribe(heartbeatTopic().c_str());
  mqtt.subscribe(topicFor("detection").c_str());
  mqtt.subscribe(topicFor("override").c_str());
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
    if (!connectMqtt()) return;
  }
  mqtt.loop();
}
