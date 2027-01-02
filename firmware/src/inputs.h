// Tombol RESET dan mode gerbang/zona.
#pragma once
#include "types.h"

void beginInputs();
void readInputs();                     // mode, tombol uji (mode TEST), dan tombol RESET
void requestRole(Role role);           // pindah gerbang/zona dari dashboard; diterapkan di readInputs() berikutnya
void handleReset(const char* origin);  // bungkam buzzer; dari tombol atau dari dashboard
