#pragma once
struct Servo { void setPeriodHertz(int) {} int attach(int, int, int) { return 0; } void write(int deg); };
