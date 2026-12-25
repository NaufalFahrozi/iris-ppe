#include "inputs.h"

#include "app.h"
#include "detection.h"
#include "net_mqtt.h"
#include "state_machine.h"

// Tombol aktif-LOW dengan debounce; pressed() true sekali per tekanan
struct Button {
  int pin;
  bool stable = false;
  bool lastRead = false;
  unsigned long changedAt = 0;

  void begin() { pinMode(pin, INPUT_PULLUP); }

  bool pressed() {
    bool reading = digitalRead(pin) == LOW;
    unsigned long now = millis();
    if (reading != lastRead) {
      lastRead = reading;
      changedAt = now;
    }
    if (now - changedAt > DEBOUNCE_MS && reading != stable) {
      stable = reading;
      return stable;
    }
    return false;
  }
};

static Button btnReset{PIN_BTN_RESET};

// Switch hanya menyambung ke GND; posisi lepas = HIGH
static Role roleSwitch() { return digitalRead(PIN_SW_ROLE) == HIGH ? Role::ZONE : Role::GATE; }

#ifdef IRIS_TEST_INPUTS
static Button btnPerson{PIN_BTN_PERSON}, btnHelmet{PIN_BTN_HELMET}, btnVest{PIN_BTN_VEST};
static bool testPerson = false, testHelmet = false, testVest = false;

static Source sourceSwitch() { return digitalRead(PIN_SW_SOURCE) == HIGH ? Source::TEST : Source::LIVE; }

static void beginTestInputs() {
  pinMode(PIN_SW_SOURCE, INPUT_PULLUP);
  btnPerson.begin();
  btnHelmet.begin();
  btnVest.begin();
}

// Jumper SOURCE yang copot berarti TEST: jangan mulai dari "patuh"
static void clearTestButtons() { testPerson = testHelmet = testVest = false; }

// Mode TEST: tombol toggle mensimulasikan hasil prediksi satu orang
static void readTestButtons() {
  bool changed = false;
  if (btnPerson.pressed()) { testPerson = !testPerson; changed = true; }
  if (btnHelmet.pressed()) { testHelmet = !testHelmet; changed = true; }
  if (btnVest.pressed()) { testVest = !testVest; changed = true; }
  if (changed) Serial.printf("[INPUT] person=%d helmet=%d vest=%d\n", testPerson, testHelmet, testVest);

  Snapshot s;
  s.personCount = testPerson ? 1 : 0;
  s.cls = classFromPpe(testPerson, testHelmet, testVest);  // tombol meniru keluaran classifier
  s.driver = Driver::TEST;
  s.receivedMs = millis();  // tombol selalu "segar"
  app.snap = s;
}
#else
static Source sourceSwitch() { return Source::LIVE; }
static void beginTestInputs() {}
static void clearTestButtons() {}
static void readTestButtons() {}
#endif

void beginInputs() {
  pinMode(PIN_SW_ROLE, INPUT_PULLUP);
  btnReset.begin();
  beginTestInputs();
  app.role = roleSwitch();
  app.source = sourceSwitch();
}

void handleReset(const char* origin) {
  if ((app.state == State::DENIED || app.state == State::ALARM) && !app.alarmAcked) {
    app.alarmAcked = true;
    app.ackedMs = millis();
    app.snap.afterAckViolationS = -1;  // milik RESET sebelumnya
    Serial.printf("[INPUT] reset (%s) -> alarm acknowledged (buzzer off)\n", origin);
  } else {
    Serial.printf("[INPUT] reset (%s) pressed (no active alarm)\n", origin);
  }
}

static void readModeSwitches() {
  Role r = roleSwitch();
  Source s = sourceSwitch();
  if (r == app.role && s == app.source) return;
  bool roleChanged = r != app.role;
  app.role = r;
  app.source = s;
  Serial.printf("[MODE] role=%s source=%s node=%s\n", isGate() ? "GATE" : "ZONE", isTest() ? "TEST" : "LIVE", nodeName());
  forgetData();  // data mode lama tidak berlaku
  clearTestButtons();
  if (roleChanged) {
    holdGrants();
    mqttReconnect();
  }
  enterState(State::FAULT);
  app.rearming = false;
}

void readInputs() {
  readModeSwitches();
  if (isTest()) readTestButtons();
  if (btnReset.pressed()) handleReset("button");
}
