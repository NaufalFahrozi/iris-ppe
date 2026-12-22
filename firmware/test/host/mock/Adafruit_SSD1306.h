#pragma once
#include "Arduino.h"
#include "Wire.h"
#define SSD1306_WHITE 1
#define SSD1306_SWITCHCAPVCC 2
struct Adafruit_SSD1306 {
  Adafruit_SSD1306(int, int, TwoWire*, int) {}
  bool begin(int, int) { return true; }
  void clearDisplay() { buf_.clear(); }
  void setTextColor(int) {}
  void setTextSize(int s) { size_ = s; }
  void setCursor(int x, int y) { x_ = x; y_ = y; }
  void print(const char* s);
  void print(const String& s) { print(s.c_str()); }
  void drawLine(int, int, int, int, int);
  void display();
 private:
  std::string buf_;
  int size_ = 1, x_ = 0, y_ = 0;
};
