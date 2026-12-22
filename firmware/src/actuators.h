// LED, buzzer, dan servo palang.
#pragma once

void beginActuators();
void setGate(bool open);
void updateIndicators();  // LED dan pola buzzer mengikuti state
