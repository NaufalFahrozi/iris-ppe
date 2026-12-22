// Status dan event: Serial + MQTT. Format payload: docs/design.md
#pragma once
#include <Arduino.h>

void publishStatus();
void publishEvent(const char* type);
String missingList();  // "helmet,vest" atau "-", untuk log Serial
