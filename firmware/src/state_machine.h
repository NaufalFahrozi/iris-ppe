// State gerbang dan zona. Diagram: docs/design.md
#pragma once
#include "types.h"

State evaluate();             // state yang seharusnya, menurut mode dan data terbaru
void enterState(State next);  // pindah state: palang, event, OLED, status
bool ackExpired();            // alarm dibungkam, tapi pelanggaran yang sekarang baru dimulai sesudahnya
