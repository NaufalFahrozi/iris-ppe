#pragma once
#include <cstdint>
struct Ticker { void attach_ms(uint64_t ms, void (*callback)()); };
