// Servo palang yang bergerak bertahap. Dipakai firmware utama dan cek kabel.
#pragma once

void beginGateServo();         // langsung ke posisi tutup
void moveGateServo(bool open);  // tidak menunggu; perintah baru di tengah gerakan langsung berbalik arah
