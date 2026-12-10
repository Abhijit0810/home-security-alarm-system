# Home Security Alarm System (Hardware & Logic Implementation)

An embedded multi-sensor security alarm system combining **Arduino/ATmega328P firmware**, a **Wokwi circuit schematic**, and a **Python hardware-logic & sensor calibration simulator**.

## Architecture & Pin Mapping
| Component | Pin | Function |
|---|---|---|
| PIR Motion Sensor | `D2` | Passive infrared motion detection (with streak debounce) |
| Door Magnetic Reed Switch | `D3` | `INPUT_PULLUP` perimeter contact switch |
| HC-SR04 Ultrasonic TRIG / ECHO | `D4` / `D5` | Distance baseline calibration & proximity breach detection |
| Arm / Disarm Pushbutton | `D6` | Debounced arm/disarm state toggle |
| Status LEDs (Green / Yellow / Red) | `D7` / `D8` / `D9` | Disarmed, Calibrating/Entry Delay, and Alarm state indicators |
| Piezo Buzzer | `D10` | 2.2 kHz audible alert output |

## State Machine
`CALIBRATING` → `DISARMED` ↔ `ARMED` → `ENTRY_DELAY` → `ALARM_TRIGGERED`

## Verification
```bash
pip install -r requirements.txt
pytest -v tests/
```
