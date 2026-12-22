#include "trace.h"

#ifdef IRIS_TRACE
#include <ArduinoJson.h>

#include "net_mqtt.h"

static long pendingSeq = 0;  // 0 = tidak ada yang perlu dibalas
static uint32_t rx = 0, marks[3] = {};
static bool marked[3] = {};

void traceReceived(long seq, uint32_t rxUs) {
  pendingSeq = seq;
  rx = rxUs;
  for (bool& m : marked) m = false;
}

void traceMark(TracePoint p) {
  if (!pendingSeq) return;
  marks[(int)p] = micros();
  marked[(int)p] = true;
}

void traceFlush() {
  if (!pendingSeq) return;
  static const char* const NAMES[] = {"servo", "led", "done"};
  JsonDocument doc;
  doc["seq"] = pendingSeq;
  doc["rx"] = rx;
  for (int i = 0; i < 3; i++)
    if (marked[i]) doc[NAMES[i]] = marks[i];
  doc["tx"] = (uint32_t)micros();
  String payload;
  serializeJson(doc, payload);
  mqttPublish("trace", payload, false);
  pendingSeq = 0;
}
#endif
