#pragma once
#include "WiFi.h"
struct MDNSMock { bool begin(const char*) { return true; } IPAddress queryHost(const char* name, uint32_t timeoutMs); };
extern MDNSMock MDNS;
