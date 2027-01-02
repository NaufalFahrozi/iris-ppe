// Menjalankan setup()/loop() firmware dengan jam simulasi. Skenario dibaca dari stdin, trace ditulis ke stdout.
// Baris skenario: "<ms> pin <n> <0|1>", "<ms> wifi <0|1>", "<ms> broker <0|1>" (publik), "<ms> lokal <0|1>" (broker laptop),
//                 "<ms> nvs <kunci> <angka>" (isi NVS, dibaca saat boot), "<ms> msg <topic> <payload>",
//                 "<ms> hex <topic> <payload heksadesimal>", "<ms> end"
//                 "0 jam <ms>": millis() firmware mulai dari angka ini (untuk menguji millis() yang kembali ke nol)
// Dengan argumen --live jamnya jam asli dan perintah dijalankan begitu terbaca (dipakai virtual_board.py).
#include <chrono>
#include <deque>
#include <iostream>
#include <map>
#include <mutex>
#include <set>
#include <sstream>
#include <thread>

#include <Adafruit_SSD1306.h>
#include <Arduino.h>
#include <ESP32Servo.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <PubSubClient.h>
#include <Ticker.h>
#include <WiFi.h>

void setup();
void loop();

static bool live = false;
static unsigned long simMs = 0, clockOffset = 0;
static unsigned long long liveUs() {
  using namespace std::chrono;
  static const auto t0 = steady_clock::now();
  return duration_cast<microseconds>(steady_clock::now() - t0).count();
}
static unsigned long nowMs() { return live ? (unsigned long)(liveUs() / 1000) : simMs; }
static bool wifiAvail = true, brokerAvail = true, localAvail = false, ntp = false;
static bool viaLocal = false;  // sambungan TLS yang sedang terbuka menuju broker lokal
static unsigned long wifiReadyAt = 0;
static bool wifiStarted = false;
static std::map<int, int> pinsIn, pinsOut;
static std::set<std::string> subs;
static std::map<std::string, int> nvs;
struct Msg { std::string topic, payload; };
static std::deque<Msg> inbox;

static void trace(const char* tag, const std::string& s) { std::printf("%lu %s %s\n", nowMs(), tag, s.c_str()); if (live) std::fflush(stdout); }

SerialMock Serial;
EspMock ESP;
WiFiMock WiFi;
TwoWire Wire;

unsigned long millis() { return nowMs() + clockOffset; }
unsigned long micros() { return live ? (unsigned long)liveUs() : simMs * 1000; }
// Timer jalan terus walau loop() sedang tertahan, seperti esp_timer di board
static void (*tick)() = nullptr;
static unsigned long tickMs = 0, nextTick = 0;
void Ticker::attach_ms(uint64_t ms, void (*callback)()) {
  tick = callback, tickMs = ms, nextTick = nowMs() + ms;
  if (live) std::thread([] { for (;;) { std::this_thread::sleep_for(std::chrono::milliseconds(tickMs)); tick(); } }).detach();
}
void delay(unsigned long ms) {
  if (live) return std::this_thread::sleep_for(std::chrono::milliseconds(ms));
  const unsigned long until = simMs + ms;
  for (; tick && nextTick <= until; nextTick += tickMs) { simMs = nextTick; tick(); }
  simMs = until;
}
time_t mock_time(time_t* out) { time_t t = ntp ? (live ? std::chrono::system_clock::to_time_t(std::chrono::system_clock::now()) : 1767000000 + nowMs() / 1000) : nowMs() / 1000; if (out) *out = t; return t; }
void configTime(long, int, const char*, const char*) { ntp = true; }
void pinMode(int, int) {}
int digitalRead(int pin) { auto it = pinsIn.find(pin); return it == pinsIn.end() ? HIGH : it->second; }

// Empat chip MAX7219 berantai, seperti di datasheet: 16 bit terakhir yang masuk milik chip terdekat ke DIN. Gambarnya
// dilaporkan seperti terlihat dari depan dengan konektor DIN di kanan, posisi tegak modul FC-16.
struct MatrixMock {
  static constexpr int DIN = 25, CS = 26, CLK = 27;
  int level[3] = {1, 1, 1};
  uint64_t shift = 0;
  uint8_t digit[4][16] = {};
  std::string last;
  void write(int pin, int v) {
    bool rising = v && !level[pin - DIN];
    level[pin - DIN] = v;
    if (rising && pin == CLK) shift = shift << 1 | (uint64_t)level[0];
    if (!rising || pin != CS) return;
    bool power = false;
    for (int chip = 0; chip < 4; chip++) {
      uint16_t w = shift >> (16 * chip);
      digit[chip][w >> 8 & 15] = w & 255;
      power |= (w >> 8 & 15) == 12;
    }
    if (power) show();
  }
  void show() {
    std::string s;
    for (int row = 0; row < 8; row++) {
      for (int x = 0; x < 32; x++) s += digit[(31 - x) / 8][row + 1] >> ((31 - x) % 8) & 1 ? '#' : '.';
      s += row < 7 ? "/" : "";
    }
    for (int chip = 0; chip < 4; chip++)
      if (digit[chip][9] || digit[chip][11] != 7 || digit[chip][12] != 1 || digit[chip][15] || digit[chip][10] > 8) s = "setting salah";
    if (s != last) trace("MATRIX", last = s);
  }
};
static MatrixMock matrix;

void digitalWrite(int pin, int v) {
  if (pin >= MatrixMock::DIN && pin <= MatrixMock::CLK) return matrix.write(pin, v);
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

int WiFiMock::status() { return wifiAvail && wifiStarted && nowMs() >= wifiReadyAt ? WL_CONNECTED : 0; }
void WiFiMock::begin(const char*, const char*, int) { wifiStarted = true; wifiReadyAt = nowMs() + 1200; }

void Servo::write(int deg) { trace("SERVO", std::to_string(deg)); }
void Adafruit_SSD1306::print(const char* s) {
  buf_ += "|" + std::to_string(x_) + "," + std::to_string(y_) + "x" + std::to_string(size_) + ":" + s;
}
void Adafruit_SSD1306::drawLine(int a, int b, int c, int d, int) {
  std::ostringstream o; o << "|line" << a << "," << b << "," << c << "," << d; buf_ += o.str();
}
void Adafruit_SSD1306::display() { trace("OLED", buf_); }

bool Preferences::begin(const char*, bool) { return true; }
uint8_t Preferences::getUChar(const char* key, uint8_t fallback) { auto it = nvs.find(key); return it == nvs.end() ? fallback : it->second; }
size_t Preferences::putUChar(const char* key, uint8_t v) { nvs[key] = v; trace("NVS", std::string(key) + "=" + std::to_string(v)); return 1; }

MDNSMock MDNS;
IPAddress MDNSMock::queryHost(const char* name, uint32_t ms) {
  if (localAvail) return {"192.0.2.77"};
  delay(ms);
  trace("MDNS", std::string(name) + " tidak menjawab");
  return {};
}
int WiFiClientSecure::connect(IPAddress ip, int port, const char* host, const char*, const char*, const char*) {
  delay(localAvail ? 300 : 3000);
  viaLocal = localAvail;
  trace("TLS", std::string(localAvail ? "ok " : "gagal ") + ip.toString().c_str() + ":" + std::to_string(port) + " " + host);
  return localAvail;
}
static bool brokerUp() { return viaLocal ? localAvail : brokerAvail; }

bool PubSubClient::connected() { if (up_ && (!brokerUp() || !WiFi.status())) up_ = viaLocal = false; return up_; }
bool PubSubClient::connect(const char* id, const char*, const char*, const char* will, int, bool, const char* msg) {
  delay(900);  // handshake TLS menahan loop
  up_ = brokerUp() && WiFi.status();
  trace("CONN", std::string(up_ ? "ok " : "gagal ") + id + " will=" + will + " " + msg);
  if (up_) { subs.clear(); inbox.clear(); }
  return up_;
}
void PubSubClient::disconnect() { up_ = viaLocal = false; trace("DISC", ""); }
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

struct Cmd { unsigned long at; std::string op, rest; };

static bool parseLine(std::string line, Cmd& c) {
  if (!line.empty() && line.back() == '\r') line.pop_back();
  if (line.empty()) return false;
  std::istringstream in(line);
  in >> c.at >> c.op;
  std::getline(in >> std::ws, c.rest);
  return true;
}

static void apply(const Cmd& c) {
  std::istringstream in(c.rest);
  int a = 0, b = 0;
  if (c.op == "pin") { in >> a >> b; pinsIn[a] = b; }
  else if (c.op == "nvs") { std::string key; in >> key >> a; nvs[key] = a; }
  else if (c.op == "wifi") { in >> a; wifiAvail = a; if (!a) wifiStarted = false; }
  else if (c.op == "broker") { in >> a; brokerAvail = a; }
  else if (c.op == "jam") { in >> clockOffset; }
  else if (c.op == "lokal") { in >> a; localAvail = a; }
  else if (c.op == "msg" || c.op == "hex") {
    size_t sp = c.rest.find(' ');
    std::string topic = c.rest.substr(0, sp), body = sp == std::string::npos ? "" : c.rest.substr(sp + 1);
    if (subs.count(topic) && brokerUp() && WiFi.status()) inbox.push_back({topic, c.op == "hex" ? unhex(body) : body});
  }
}

static int runLive() {
  std::deque<Cmd> pending;
  std::mutex m;
  bool end = false;
  std::thread([&] {
    std::string line;
    while (std::getline(std::cin, line)) {
      Cmd c;
      if (!parseLine(line, c)) continue;
      std::lock_guard<std::mutex> l(m);
      pending.push_back(c);
    }
    std::lock_guard<std::mutex> l(m);
    end = true;
  }).detach();
  std::this_thread::sleep_for(std::chrono::milliseconds(200));  // posisi jumper awal harus sudah terbaca
  auto drain = [&] {
    std::lock_guard<std::mutex> l(m);
    for (; !pending.empty(); pending.pop_front()) {
      if (pending.front().op == "end") end = true;
      apply(pending.front());
    }
    return !end;
  };
  drain();
  setup();
  while (drain()) loop();
  std::fflush(stdout);
  std::_Exit(0);  // thread pembaca mungkin masih menunggu stdin
}

int main(int argc, char** argv) {
  std::ios::sync_with_stdio(false);
  live = argc > 1 && !strcmp(argv[1], "--live");
  if (live) return runLive();
  std::deque<Cmd> cmds;
  std::string line;
  Cmd c;
  while (std::getline(std::cin, line))
    if (parseLine(line, c)) cmds.push_back(c);
  while (!cmds.empty() && cmds.front().at == 0) { apply(cmds.front()); cmds.pop_front(); }
  setup();
  while (!cmds.empty()) {
    bool end = false;
    while (!cmds.empty() && cmds.front().at <= simMs) {
      end = cmds.front().op == "end";
      apply(cmds.front());
      cmds.pop_front();
    }
    if (end) break;
    loop();
  }
}
