"""Unit tests for Home Security Alarm System calibration, state transitions, and circuit artifacts."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from simulator.alarm_controller import AlarmState, HomeSecurityController, SensorReading

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_calibration_ignores_outliers_and_sets_disarmed() -> None:
    ctrl = HomeSecurityController()
    baseline = ctrl.calibrate_baseline([120.0, 121.0, 999.0, 0.5, 119.5, 120.5])
    assert baseline == pytest.approx(120.25)
    assert ctrl.state == AlarmState.DISARMED
    assert ctrl.outputs().green_led is True
    assert ctrl.outputs().buzzer_active is False


def test_calibration_rejects_all_invalid_readings() -> None:
    ctrl = HomeSecurityController()
    with pytest.raises(ValueError, match="No valid ultrasonic readings"):
        ctrl.calibrate_baseline([0.0, 500.0])


def test_pir_debounce_filters_single_spike_and_triggers_on_consecutive() -> None:
    ctrl = HomeSecurityController()
    ctrl.calibrate_baseline([120.0, 120.0, 120.0])
    assert ctrl.arm("4321") is True

    # Single spurious PIR pulse must NOT trigger entry delay
    assert ctrl.process_reading(SensorReading(timestamp_ms=1000, pir_motion=True)) == AlarmState.ARMED
    assert ctrl.process_reading(SensorReading(timestamp_ms=1100, pir_motion=False)) == AlarmState.ARMED

    # Two consecutive confirmed PIR pulses trigger ENTRY_DELAY
    assert ctrl.process_reading(SensorReading(timestamp_ms=1200, pir_motion=True)) == AlarmState.ARMED
    assert ctrl.process_reading(SensorReading(timestamp_ms=1300, pir_motion=True)) == AlarmState.ENTRY_DELAY
    assert ctrl.outputs().yellow_led is True


def test_door_breach_escalates_after_entry_delay_unless_disarmed() -> None:
    ctrl = HomeSecurityController(entry_delay_ms=5000)
    ctrl.calibrate_baseline([120.0, 120.0])
    ctrl.arm("4321")

    assert ctrl.process_reading(SensorReading(timestamp_ms=2000, door_open=True)) == AlarmState.ENTRY_DELAY
    assert ctrl.process_reading(SensorReading(timestamp_ms=6500)) == AlarmState.ENTRY_DELAY
    assert ctrl.process_reading(SensorReading(timestamp_ms=7000)) == AlarmState.ALARM_TRIGGERED
    assert ctrl.outputs().red_led is True
    assert ctrl.outputs().buzzer_active is True

    assert ctrl.disarm("4321") is True
    assert ctrl.state == AlarmState.DISARMED
    assert ctrl.outputs().buzzer_active is False


def test_ultrasonic_proximity_breach_and_pin_lockout() -> None:
    ctrl = HomeSecurityController(proximity_delta_cm=25.0, max_failed_pins=3)
    ctrl.calibrate_baseline([100.0, 100.0])
    ctrl.arm("4321")

    assert ctrl.process_reading(SensorReading(timestamp_ms=500, ultrasonic_cm=70.0)) == AlarmState.ENTRY_DELAY

    assert ctrl.disarm("0000") is False
    assert ctrl.disarm("1111") is False
    assert ctrl.disarm("2222") is False
    assert ctrl.state == AlarmState.LOCKED_OUT
    assert ctrl.outputs().buzzer_active is True


def test_firmware_and_circuit_files_exist() -> None:
    ino = ROOT_DIR / "firmware/home_security_alarm.ino"
    diagram = ROOT_DIR / "circuit/diagram.json"
    assert ino.is_file()
    assert diagram.is_file()

    ino_text = ino.read_text(encoding="utf-8")
    assert "calibrateBaseline" in ino_text
    assert "STATE_ALARM_TRIGGERED" in ino_text

    parsed = json.loads(diagram.read_text(encoding="utf-8"))
    assert len(parsed["parts"]) >= 8
    assert len(parsed["connections"]) >= 10
