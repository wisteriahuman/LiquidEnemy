/*
 * LiquidEnemy v2 - Arduino Alert Module
 *
 * Features:
 *   - RGB LED (3-level danger indication)
 *   - Parallel LCD (16x2) status display
 *   - Speaker/Buzzer for audio alerts
 *   - Mode button (NORMAL/SILENT/TEST)
 *
 * Hardware (Arduino Uno R4 MINIMA):
 *   - RGB LED: Pin 9 (Red), 10 (Green), 11 (Blue) - PWM
 *   - LCD: RS=7, E=8, D4=3, D5=4, D6=5, D7=6
 *   - Speaker: Pin 12
 *   - Mode Button: Pin 2 (external interrupt)
 *
 * Protocol:
 *   PC -> Arduino: "LEVEL:0\n" (SAFE), "LEVEL:1\n" (CAUTION), "LEVEL:2\n" (DANGER)
 *   Arduino -> PC: "ACK:LEVEL:n", "MODE:xxx", "LOG:xxx"
 *
 * Serial: 115200 baud
 */

#include <LiquidCrystal.h>

// ============== Pin Definitions ==============
// RGB LED (PWM pins)
const int PIN_LED_RED = 9;
const int PIN_LED_GREEN = 10;
const int PIN_LED_BLUE = 11;

// LCD (Parallel 4-bit mode)
const int PIN_LCD_RS = 7;
const int PIN_LCD_E = 8;
const int PIN_LCD_D4 = 3;
const int PIN_LCD_D5 = 4;
const int PIN_LCD_D6 = 5;
const int PIN_LCD_D7 = 6;

// Speaker
const int PIN_SPEAKER = 12;

// Mode Button
const int PIN_MODE_BUTTON = 2;

// ============== Constants ==============
const int BLINK_INTERVAL_MS = 200;
const unsigned long DEBOUNCE_DELAY_MS = 50;
const int LCD_COLS = 16;
const int LCD_ROWS = 2;

// Speaker tones (Hz)
const int TONE_CAUTION = 1000;   // 1kHz for caution
const int TONE_DANGER = 2000;   // 2kHz for danger
const int TONE_DURATION = 100;  // beep duration in ms

// ============== Danger Levels ==============
enum DangerLevel {
  LEVEL_SAFE = 0,
  LEVEL_CAUTION = 1,
  LEVEL_DANGER = 2
};

// ============== Operating Modes ==============
enum OperatingMode {
  MODE_NORMAL = 0,
  MODE_SILENT = 1,
  MODE_TEST = 2
};

const char* MODE_NAMES[] = {"NORMAL", "SILENT", "TEST"};

// ============== RGB Colors ==============
struct RGBColor {
  byte r, g, b;
};

const RGBColor COLOR_SAFE = {0, 255, 0};      // Green
const RGBColor COLOR_CAUTION = {255, 255, 0}; // Yellow
const RGBColor COLOR_DANGER = {255, 0, 0};    // Red
const RGBColor COLOR_OFF = {0, 0, 0};         // Off

// ============== LCD Messages ==============
const char* LCD_LINE1[] = {"Level: SAFE    ", "Level: CAUTION ", "Level: DANGER! "};
const char* LCD_LINE2[] = {"Safe distance  ", "Getting close! ", "Too close to PC"};

// ============== Global State ==============
LiquidCrystal lcd(PIN_LCD_RS, PIN_LCD_E, PIN_LCD_D4, PIN_LCD_D5, PIN_LCD_D6, PIN_LCD_D7);

String inputBuffer = "";
DangerLevel currentLevel = LEVEL_SAFE;
DangerLevel previousLevel = LEVEL_SAFE;
OperatingMode currentMode = MODE_NORMAL;

// Blink state
unsigned long lastBlinkTime = 0;
bool ledBlinkState = false;

// Speaker state
unsigned long lastBeepTime = 0;
const unsigned long BEEP_INTERVAL_MS = 500;  // beep every 500ms in danger

// Button debounce
volatile bool buttonPressed = false;
unsigned long lastButtonTime = 0;

// ============== Function Declarations ==============
void setRGBColor(const RGBColor& color);
void updateLED();
void updateLCD();
void updateSpeaker();
void processCommand(const String& cmd);
void handleModeChange();
void buttonISR();
void playTone(int frequency, int duration);

// ============== Setup ==============
void setup() {
  // Initialize serial
  Serial.begin(115200);

  // Initialize RGB LED pins
  pinMode(PIN_LED_RED, OUTPUT);
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_BLUE, OUTPUT);

  // Set initial LED state (SAFE = green)
  setRGBColor(COLOR_SAFE);

  // Initialize speaker pin
  pinMode(PIN_SPEAKER, OUTPUT);

  // Initialize mode button with internal pull-up
  pinMode(PIN_MODE_BUTTON, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_MODE_BUTTON), buttonISR, FALLING);

  // Initialize LCD
  lcd.begin(LCD_COLS, LCD_ROWS);
  lcd.clear();

  // Display initial state
  updateLCD();

  Serial.println("LOG:LiquidEnemy v2 Ready");
  Serial.print("MODE:");
  Serial.println(MODE_NAMES[currentMode]);
}

// ============== Main Loop ==============
void loop() {
  // Handle serial commands
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      processCommand(inputBuffer);
      inputBuffer = "";
    } else if (c != '\r') {
      inputBuffer += c;
    }
  }

  // Handle button press (with debounce)
  if (buttonPressed) {
    unsigned long now = millis();
    if (now - lastButtonTime > DEBOUNCE_DELAY_MS) {
      handleModeChange();
      lastButtonTime = now;
    }
    buttonPressed = false;
  }

  // Update outputs
  updateLED();
  updateSpeaker();
}

// ============== Button Interrupt ==============
void buttonISR() {
  buttonPressed = true;
}

// ============== Mode Change ==============
void handleModeChange() {
  // Cycle through modes: NORMAL -> SILENT -> TEST -> NORMAL
  currentMode = static_cast<OperatingMode>((currentMode + 1) % 3);

  Serial.print("MODE:");
  Serial.println(MODE_NAMES[currentMode]);
  Serial.print("LOG:Mode changed to ");
  Serial.println(MODE_NAMES[currentMode]);

  // Beep to confirm mode change
  playTone(500, 50);

  // Update LCD to show mode
  updateLCD();
}

// ============== Command Processing ==============
void processCommand(const String& cmd) {
  String trimmed = cmd;
  trimmed.trim();

  // Parse LEVEL:n command
  if (trimmed.startsWith("LEVEL:")) {
    int level = trimmed.substring(6).toInt();

    if (level >= 0 && level <= 2) {
      DangerLevel newLevel = static_cast<DangerLevel>(level);

      if (newLevel != currentLevel) {
        previousLevel = currentLevel;
        currentLevel = newLevel;
        Serial.print("LOG:Level changed to ");
        Serial.println(level);

        // Play alert sound on level change (if not silent)
        if (currentMode != MODE_SILENT) {
          if (newLevel == LEVEL_CAUTION) {
            playTone(TONE_CAUTION, TONE_DURATION);
          } else if (newLevel == LEVEL_DANGER) {
            playTone(TONE_DANGER, TONE_DURATION * 2);
          }
        }
      }

      // Send ACK
      Serial.print("ACK:LEVEL:");
      Serial.println(level);

      // Update display
      updateLCD();
    }
  }
  // Legacy v1 commands (backward compatibility)
  else if (trimmed == "DANGER") {
    previousLevel = currentLevel;
    currentLevel = LEVEL_DANGER;
    Serial.println("ACK:DANGER");
    if (currentMode != MODE_SILENT) {
      playTone(TONE_DANGER, TONE_DURATION * 2);
    }
    updateLCD();
  }
  else if (trimmed == "SAFE") {
    previousLevel = currentLevel;
    currentLevel = LEVEL_SAFE;
    Serial.println("ACK:SAFE");
    updateLCD();
  }
}

// ============== RGB LED Control ==============
void setRGBColor(const RGBColor& color) {
  // Common cathode RGB LED: 255 = full brightness, 0 = off
  // For common anode, use (255 - color.x) instead
  analogWrite(PIN_LED_RED, color.r);
  analogWrite(PIN_LED_GREEN, color.g);
  analogWrite(PIN_LED_BLUE, color.b);
}

void updateLED() {
  // In SILENT mode, LED is always off
  if (currentMode == MODE_SILENT) {
    setRGBColor(COLOR_OFF);
    return;
  }

  // Get effective level (TEST mode forces DANGER)
  DangerLevel effectiveLevel = currentLevel;
  if (currentMode == MODE_TEST) {
    effectiveLevel = LEVEL_DANGER;
  }

  switch (effectiveLevel) {
    case LEVEL_SAFE:
      setRGBColor(COLOR_SAFE);
      break;

    case LEVEL_CAUTION:
      setRGBColor(COLOR_CAUTION);
      break;

    case LEVEL_DANGER:
      // Blink red at 200ms interval
      unsigned long now = millis();
      if (now - lastBlinkTime >= BLINK_INTERVAL_MS) {
        ledBlinkState = !ledBlinkState;
        lastBlinkTime = now;
      }
      if (ledBlinkState) {
        setRGBColor(COLOR_DANGER);
      } else {
        setRGBColor(COLOR_OFF);
      }
      break;
  }
}

// ============== Speaker Control ==============
void playTone(int frequency, int duration) {
  tone(PIN_SPEAKER, frequency, duration);
}

void updateSpeaker() {
  // In SILENT mode, no sound
  if (currentMode == MODE_SILENT) {
    return;
  }

  // Get effective level (TEST mode forces DANGER)
  DangerLevel effectiveLevel = currentLevel;
  if (currentMode == MODE_TEST) {
    effectiveLevel = LEVEL_DANGER;
  }

  // Continuous beeping in DANGER mode
  if (effectiveLevel == LEVEL_DANGER) {
    unsigned long now = millis();
    if (now - lastBeepTime >= BEEP_INTERVAL_MS) {
      playTone(TONE_DANGER, TONE_DURATION);
      lastBeepTime = now;
    }
  }
}

// ============== LCD Display ==============
void updateLCD() {
  // Get effective level for display
  DangerLevel displayLevel = currentLevel;
  if (currentMode == MODE_TEST) {
    displayLevel = LEVEL_DANGER;
  }

  lcd.setCursor(0, 0);

  if (currentMode == MODE_SILENT) {
    lcd.print("Mode: SILENT   ");
    lcd.setCursor(0, 1);
    lcd.print("Display off    ");
  } else {
    lcd.print(LCD_LINE1[displayLevel]);
    lcd.setCursor(0, 1);
    lcd.print(LCD_LINE2[displayLevel]);
  }
}
