# LiquidEnemy

Desk safety monitoring system that detects drinks getting too close to your PC using a USB webcam and YOLOv8.

## Features

- Real-time object detection (cups, bottles, laptops, monitors)
- 3-level danger assessment (SAFE / CAUTION / DANGER)
- On-screen visual warnings
- Arduino-based hardware alerts (RGB LED + LCD display)

## Requirements

### Software

- Python >= 3.11
- uv (dependency manager)

### Hardware (Optional)

- USB webcam (UVC compatible)
- Arduino Uno R4 MINIMA
- RGB LED (common cathode)
- I2C LCD 16x2 (address 0x27)
- Tactile switch (mode button)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd liquid-enemy

# Install dependencies with uv
uv sync

# Download YOLOv8 model (if not present)
# The model will be auto-downloaded on first run
```

## Usage

```bash
# Run the detector
uv run python apps/detector/main.py

# Press 'q' to quit
# Press 'n' for NORMAL mode
# Press 's' for SILENT mode
# Press 't' for TEST mode
```

## Danger Levels

| Level | Name | Criteria |
|-------|------|----------|
| 0 | SAFE | No drink detected OR distance > 150px |
| 1 | CAUTION | Distance 50-150px (drink getting close) |
| 2 | DANGER | BBox overlap OR distance < 50px |

## Operating Modes

| Mode | Key | Behavior |
|------|-----|----------|
| NORMAL | `n` | Full visual + Arduino alerts |
| SILENT | `s` | Arduino only (no screen warning) |
| TEST | `t` | Always sends DANGER level to Arduino |

---

## Arduino Setup

### Hardware Components

| Component | Specification |
|-----------|---------------|
| Microcontroller | Arduino Uno R4 MINIMA |
| RGB LED | Common cathode, 5mm |
| Resistors | 220Ω x 3 (for RGB LED) |
| LCD | I2C 16x2, address 0x27 |
| Button | Tactile switch |

### Wiring Diagram

```
Arduino Uno R4 MINIMA
┌──────────────────────────────────────────────────┐
│                                                  │
│  Digital Pins:                                   │
│    Pin 2  ──── Mode Button ──────────────── GND  │
│            (internal pull-up enabled)            │
│                                                  │
│    Pin 9  ────[220Ω]──── RGB LED (Red)           │
│    Pin 10 ────[220Ω]──── RGB LED (Green)         │
│    Pin 11 ────[220Ω]──── RGB LED (Blue)          │
│                          RGB LED (Common) ── GND │
│                                                  │
│  Analog/I2C Pins:                                │
│    A4 (SDA) ──── LCD SDA                         │
│    A5 (SCL) ──── LCD SCL                         │
│                                                  │
│  Power:                                          │
│    5V  ───────── LCD VCC                         │
│    GND ───────── LCD GND                         │
│                                                  │
└──────────────────────────────────────────────────┘
```

### Pin Assignment Table

| Component | Arduino Pin | Notes |
|-----------|-------------|-------|
| RGB LED Red | 9 (PWM) | Via 220Ω resistor |
| RGB LED Green | 10 (PWM) | Via 220Ω resistor |
| RGB LED Blue | 11 (PWM) | Via 220Ω resistor |
| RGB LED Common | GND | Common cathode to GND |
| LCD SDA | A4 | I2C Data |
| LCD SCL | A5 | I2C Clock |
| LCD VCC | 5V | Power |
| LCD GND | GND | Ground |
| Mode Button | 2 (INT0) | Internal pull-up used |
| Mode Button | GND | Other leg to ground |

### RGB LED Color Mapping

| Level | Color | RGB Value |
|-------|-------|-----------|
| SAFE | Green | (0, 255, 0) |
| CAUTION | Yellow | (255, 255, 0) |
| DANGER | Red (blinking) | (255, 0, 0) @ 200ms |

### LCD Display Messages

| Level | Line 1 | Line 2 |
|-------|--------|--------|
| SAFE | `Level: SAFE` | `Safe distance` |
| CAUTION | `Level: CAUTION` | `Getting close!` |
| DANGER | `Level: DANGER!` | `Too close to PC!` |

### Communication Protocol

**Serial Settings:** 115200 baud

**PC → Arduino:**

| Command | Description |
|---------|-------------|
| `LEVEL:0\n` | Safe state |
| `LEVEL:1\n` | Caution state |
| `LEVEL:2\n` | Danger state |
| `SAFE\n` | Legacy v1 command (= LEVEL:0) |
| `DANGER\n` | Legacy v1 command (= LEVEL:2) |

**Arduino → PC:**

| Message | Description |
|---------|-------------|
| `ACK:LEVEL:n` | Level received confirmation |
| `MODE:NORMAL` | Mode changed to normal |
| `MODE:SILENT` | Mode changed to silent |
| `MODE:TEST` | Mode changed to test |
| `LOG:...` | Debug log message |

### Uploading the Sketch

1. Open `arduino/liquid_enemy/liquid_enemy.ino` in Arduino IDE
2. Install the `LiquidCrystal_I2C` library via Library Manager
3. Select board: **Arduino Uno R4 Minima**
4. Select the correct port
5. Upload

---

## Troubleshooting

### LCD Not Displaying

1. **Check I2C address:** Some LCD modules use address `0x3F` instead of `0x27`
   - Modify `LCD_ADDRESS` in `liquid_enemy.ino`:
     ```cpp
     const byte LCD_ADDRESS = 0x3F;  // Change from 0x27
     ```
   - Use an I2C scanner sketch to detect the actual address

2. **Check wiring:** Ensure SDA→A4, SCL→A5, VCC→5V, GND→GND

3. **Adjust contrast:** Turn the potentiometer on the I2C backpack module

### LED Colors Inverted

If using a **common anode** RGB LED (common pin to VCC instead of GND):

1. Connect the common pin to **5V** instead of GND
2. Modify `setRGBColor()` in `liquid_enemy.ino`:
   ```cpp
   void setRGBColor(const RGBColor& color) {
     // Invert values for common anode
     analogWrite(PIN_LED_RED, 255 - color.r);
     analogWrite(PIN_LED_GREEN, 255 - color.g);
     analogWrite(PIN_LED_BLUE, 255 - color.b);
   }
   ```

### Button Not Working

1. Ensure one leg connects to Pin 2, the other to GND
2. The internal pull-up is enabled, so no external resistor needed
3. Check interrupt: Pin 2 = INT0 on Uno R4

### Serial Communication Issues

1. Verify baud rate is set to 115200 in both Python and Arduino
2. Check the correct COM port / device path
3. Ensure no other application is using the serial port

---

## Project Structure

```
liquid-enemy/
├── pyproject.toml
├── README.md
├── apps/
│   └── detector/
│       ├── main.py          # Entry point
│       ├── camera.py        # Webcam handling
│       ├── yolo.py          # YOLO wrapper
│       ├── risk_eval.py     # Danger logic
│       ├── notifier.py      # Screen/sound alert
│       └── arduino.py       # Serial control
├── arduino/
│   └── liquid_enemy/
│       └── liquid_enemy.ino # Arduino sketch
└── models/
    └── yolov8n.pt           # YOLOv8 nano model
```

## License

MIT
