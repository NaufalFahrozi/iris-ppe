// Tombol dan jumper mode.
#pragma once

void beginInputs();
void readInputs();                     // jumper mode, tombol uji (mode TEST), dan tombol RESET
void handleReset(const char* origin);  // bungkam buzzer; dari tombol atau dari dashboard
