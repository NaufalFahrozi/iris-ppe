// Menjalankan setup()/loop() firmware dengan jam simulasi. Skenario dibaca dari stdin, jejak ditulis ke stdout.
// Baris skenario: "<ms> pin <n> <0|1>", "<ms> wifi <0|1>", "<ms> broker <0|1>", "<ms> msg <topic> <payload>",
//                 "<ms> hex <topic> <payload heksadesimal>", "<ms> end"
#include <deque>
#include <iostream>
#include <map>
#include <set>
#include <sstream>

#include <Adafruit_SSD1306.h>
#include <Arduino.h>
#include <ESP32Servo.h>
#include <PubSubClient.h>
#include <WiFi.h>

void setup();
void loop();

static unsigned long nowMs = 0;
static bool wifiAvail = true, brokerAvail = true, ntp = false;
static unsigned long wifiReadyAt = 0;
static bool wifiStarted = false;
static std::map<int, int> pinsIn, pinsOut;
static std::set<std::string> subs;
struct Msg { std::string topic, payload; };
static std::deque<Msg> inbox;

static void trace(const char* tag, const std::string& s) { std::printf("%lu %s %s\n", nowMs, tag, s.c_str()); }

SerialMock Serial;
EspMock ESP;
WiFiMock WiFi;
TwoWire Wire;

unsigned long millis() { return nowMs; }
unsigned long micros() { return nowMs * 1000; }
void delay(unsigned long ms) { nowMs += ms; }
time_t mock_time(time_t* out) { time_t t = ntp ? 1767000000 + nowMs / 1000 : nowMs / 1000; if (out) *out = t; return t; }
void configTime(long, int, const char*, const char*) { ntp = true; }
void pinMode(int, int) {}
int digitalRead(int pin) { auto it = pinsIn.find(pin); return it == pinsIn.end() ? HIGH : it->second; }
void digitalWrite(int pin, int v) {
  auto it = pinsOut.find(pin);
  if (it != pinsOut.end() && it->second == v) return;
  pinsOut[pin] = v;
  trace("GPIO", std::to_string(pin) + "=" + std::to_string(v));
}
bool ledcAttach(int, int, int) { return true; }
void ledcWriteTone(int pin, int f) { trace("TONE", std::to_string(pin) + "=" + std::to_string(f)); }
void SerialMock::printf(const char* fmt, ...) {
  char b[4096];
  va_list a;
  va_start(a, fmt);
  vsnprintf(b, sizeof b, fmt, a);
  va_end(a);
  std::string s(b);
  while (!s.empty() && s.back() == '\n') s.pop_back();
  trace("SER", s);
}

int WiFiMock::status() { return wifiAvail && wifiStarted && nowMs >= wifiReadyAt ? WL_CONNECTED : 0; }
void WiFiMock::begin(const char*, const char*, int) { wifiStarted = true; wifiReadyAt = nowMs + 1200; }

void Servo::write(int deg) { trace("SERVO", std::to_string(deg)); }
void Adafruit_SSD1306::print(const char* s) {
  buf_ += "|" + std::to_string(x_) + "," + std::to_string(y_) + "x" + std::to_string(size_) + ":" + s;
}
void Adafruit_SSD1306::drawLine(int a, int b, int c, int d, int) {
  std::ostringstream o; o << "|line" << a << "," << b << "," << c << "," << d; buf_ += o.str();
}
void Adafruit_SSD1306::display() { trace("OLED", buf_); }

bool PubSubClient::connected() { if (up_ && (!brokerAvail || !WiFi.status())) up_ = false; return up_; }
bool PubSubClient::connect(const char* id, const char*, const char*, const char* will, int, bool, const char* msg) {
  nowMs += 900;  // handshake TLS menahan loop
  up_ = brokerAvail && WiFi.status();
  trace("CONN", std::string(up_ ? "ok " : "gagal ") + id + " will=" + will + " " + msg);
  if (up_) { subs.clear(); inbox.clear(); }
  return up_;
}
void PubSubClient::disconnect() { up_ = false; trace("DISC", ""); }
bool PubSubClient::subscribe(const char* t) { subs.insert(t); trace("SUB", t); return true; }
bool PubSubClient::publish(const char* t, const char* p, bool r) {
  if (!connected() || 10 + strlen(t) + strlen(p) > size_) return false;
  trace("PUB", std::string(t) + (r ? " R " : " - ") + p);
  return true;
}
bool PubSubClient::loop() {
  if (!connected()) return false;
  if (inbox.empty()) return true;
  Msg m = inbox.front();
  inbox.pop_front();
  size_t rem = 2 + m.topic.size() + m.payload.size(), head = rem < 128 ? 2 : rem < 16384 ? 3 : 4;
  if (rem + head > size_) { trace("DROP", std::to_string(m.payload.size()) + " byte"); return true; }
  std::string t = m.topic + '\0', p = m.payload;
  if (cb_) cb_(&t[0], reinterpret_cast<byte*>(&p[0]), (unsigned)p.size());
  return true;
}

static std::string unhex(const std::string& h) {
  std::string o;
  for (size_t i = 0; i + 1 < h.size(); i += 2) o += (char)std::stoi(h.substr(i, 2), nullptr, 16);
  return o;
}

int main() {
  std::ios::sync_with_stdio(false);
  struct Cmd { unsigned long at; std::string op, rest; };
  std::deque<Cmd> cmds;
  std::string line;
  while (std::getline(std::cin, line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line.empty()) continue;
    std::istringstream in(line);
    Cmd c;
    in >> c.at >> c.op;
    std::getline(in >> std::ws, c.rest);
    cmds.push_back(c);
  }
  auto apply = [](const Cmd& c) {
    std::istringstream in(c.rest);
    int a = 0, b = 0;
    if (c.op == "pin") { in >> a >> b; pinsIn[a] = b; }
    else if (c.op == "wifi") { in >> a; wifiAvail = a; if (!a) wifiStarted = false; }
    else if (c.op == "broker") { in >> a; brokerAvail = a; }
    else if (c.op == "msg" || c.op == "hex") {
      size_t sp = c.rest.find(' ');
      std::string topic = c.rest.substr(0, sp), body = sp == std::string::npos ? "" : c.rest.substr(sp + 1);
      if (subs.count(topic) && brokerAvail && WiFi.status()) inbox.push_back({topic, c.op == "hex" ? unhex(body) : body});
    }
  };
  while (!cmds.empty() && cmds.front().at == 0) { apply(cmds.front()); cmds.pop_front(); }
  setup();
  while (!cmds.empty()) {
    bool end = false;
    while (!cmds.empty() && cmds.front().at <= nowMs) {
      end = cmds.front().op == "end";
      apply(cmds.front());
      cmds.pop_front();
    }
    if (end) break;
    loop();
  }
}
