#pragma once
struct TwoWire { void begin(int, int) {} void setClock(long) {} };
extern TwoWire Wire;
