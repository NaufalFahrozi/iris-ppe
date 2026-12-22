// Tiruan Arduino untuk menjalankan firmware di laptop (lihat ../README.md). Jam-nya simulasi, bukan jam asli.
#pragma once
#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <time.h>

using byte = uint8_t;
using boolean = bool;
using std::max;
using std::min;

#define HIGH 1
#define LOW 0
#define OUTPUT 3
#define INPUT_PULLUP 5
#define HEX 16
#define IRAM_ATTR
#define F(x) x

class String {
 public:
  String(const char* s = "") : s_(s ? s : "") {}
  String(const std::string& s) : s_(s) {}
  String(char c) : s_(1, c) {}
  String(int v) : s_(std::to_string(v)) {}
  String(unsigned v, int base = 10) : s_(num(v, base)) {}
  String(long v) : s_(std::to_string(v)) {}
  String(unsigned long v, int base = 10) : s_(num(v, base)) {}
  String(float v, int d = 2) : s_(dec(v, d)) {}
  String(double v, int d = 2) : s_(dec(v, d)) {}
  const char* c_str() const { return s_.c_str(); }
  unsigned length() const { return (unsigned)s_.size(); }
  bool reserve(unsigned n) { s_.reserve(n); return true; }
  bool concat(const char* p) { s_ += p; return true; }
  bool concat(const char* p, unsigned n) { s_.append(p, n); return true; }
  bool concat(char c) { s_ += c; return true; }
  char operator[](unsigned i) const { return i < s_.size() ? s_[i] : 0; }
  String& operator+=(const String& o) { s_ += o.s_; return *this; }
  String& operator+=(const char* o) { s_ += o; return *this; }
  String& operator+=(char o) { s_ += o; return *this; }
  bool operator==(const String& o) const { return s_ == o.s_; }
  bool operator==(const char* o) const { return s_ == o; }
  bool operator!=(const String& o) const { return s_ != o.s_; }
  bool operator!=(const char* o) const { return s_ != o; }
  bool startsWith(const char* p) const { return s_.rfind(p, 0) == 0; }
  bool endsWith(const char* p) const { size_t n = strlen(p); return s_.size() >= n && s_.compare(s_.size() - n, n, p) == 0; }
  String substring(unsigned a, unsigned b) const { return a >= s_.size() ? "" : s_.substr(a, b - a); }
  void trim() {
    size_t a = 0, b = s_.size();
    while (a < b && isspace((unsigned char)s_[a])) a++;
    while (b > a && isspace((unsigned char)s_[b - 1])) b--;
    s_ = s_.substr(a, b - a);
  }
  void toLowerCase() { for (char& c : s_) c = (char)tolower((unsigned char)c); }

 private:
  static std::string num(unsigned long v, int base) { char b[24]; snprintf(b, sizeof b, base == 16 ? "%lx" : "%lu", v); return b; }
  static std::string dec(double v, int d) { char b[48]; snprintf(b, sizeof b, "%.*f", d, v); return b; }
  std::string s_;
};
inline String operator+(String a, const String& b) { a += b; return a; }
inline String operator+(String a, const char* b) { a += b; return a; }
inline String operator+(const char* a, const String& b) { String r(a); r += b; return r; }

unsigned long millis();
unsigned long micros();
void delay(unsigned long ms);
void pinMode(int pin, int mode);
void digitalWrite(int pin, int v);
int digitalRead(int pin);
bool ledcAttach(int pin, int freq, int bits);
void ledcWriteTone(int pin, int freq);
void configTime(long, int, const char*, const char*);
time_t mock_time(time_t* out);
#define time(x) mock_time(x)

struct SerialMock {
  void begin(long) {}
  void printf(const char* fmt, ...);
  void println(const char* s) { printf("%s\n", s); }
  void print(const char* s) { printf("%s", s); }
};
extern SerialMock Serial;

struct EspMock {
  uint64_t getEfuseMac() { return 0x1122334455ULL; }
  uint32_t getFreeHeap() { return 200000; }
  uint32_t getMinFreeHeap() { return 180000; }
};
extern EspMock ESP;
