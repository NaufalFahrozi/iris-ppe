// Status dan event: Serial + MQTT. Format payload: docs/design.md
#pragma once
#include <Arduino.h>

#include "types.h"

void publishStatus();
void publishEvent(const char* type);
void publishMoved(Role to);  // node ini ditinggalkan karena alatnya pindah mode
String missingList();  // "helmet,vest" atau "-", untuk log Serial
