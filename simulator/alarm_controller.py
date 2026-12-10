"""Python hardware-logic simulator for the Home Security Alarm System."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from statistics import median
from typing import Iterable


class AlarmState(str, Enum):
    CALIBRATING = "CALIBRATING"
    DISARMED = "DISARMED"
    ARMED = "ARMED"
    ENTRY_DELAY = "ENTRY_DELAY"
    ALARM_TRIGGERED = "ALARM_TRIGGERED"
    LOCKED_OUT = "LOCKED_OUT"


@dataclass(frozen=True)
class SensorReading:
    timestamp_ms: int
    pir_motion: bool = False
    door_open: bool = False
    ultrasonic_cm: float = 120.0


@dataclass(frozen=True)
class OutputSignals:
    green_led: bool
    yellow_led: bool
    red_led: bool
    buzzer_active: bool


@dataclass
class HomeSecurityController:
    """Simulates sensor calibration, debounce filtering, PIN verification, and alerting."""

    correct_pin: str = "4321"
    entry_delay_ms: int = 10_000
    proximity_delta_cm: float = 25.0
    pir_confirm_samples: int = 2
    max_failed_pins: int = 3
    state: AlarmState = AlarmState.CALIBRATING
    baseline_cm: float = 120.0
    _pir_streak: int = 0
    _entry_started_ms: int | None = None
    _failed_attempts: int = 0
    event_log: list[str] = field(default_factory=list)

    def calibrate_baseline(self, readings_cm: Iterable[float]) -> float:
        """Compute robust baseline distance using median filtering to ignore sensor spikes."""
        valid = [r for r in readings_cm if 2.0 <= r <= 400.0]
        if not valid:
            raise ValueError("No valid ultrasonic readings within [2, 400] cm.")
        self.baseline_cm = float(median(valid))
        self.state = AlarmState.DISARMED
        self._pir_streak = 0
        self._entry_started_ms = None
        self.event_log.append(f"CALIBRATED baseline={self.baseline_cm:.1f}cm -> DISARMED")
        return self.baseline_cm

    def arm(self, pin: str) -> bool:
        if self.state == AlarmState.LOCKED_OUT:
            return False
        if pin != self.correct_pin:
            self._record_failed_pin()
            return False
        self._failed_attempts = 0
        self.state = AlarmState.ARMED
        self._pir_streak = 0
        self._entry_started_ms = None
        self.event_log.append("ARMED")
        return True

    def disarm(self, pin: str) -> bool:
        if self.state == AlarmState.LOCKED_OUT:
            return False
        if pin != self.correct_pin:
            self._record_failed_pin()
            return False
        self._failed_attempts = 0
        self.state = AlarmState.DISARMED
        self._pir_streak = 0
        self._entry_started_ms = None
        self.event_log.append("DISARMED")
        return True

    def _record_failed_pin(self) -> None:
        self._failed_attempts += 1
        self.event_log.append(f"FAILED_PIN attempt={self._failed_attempts}")
        if self._failed_attempts >= self.max_failed_pins:
            self.state = AlarmState.LOCKED_OUT
            self.event_log.append("LOCKED_OUT -> ALARM_ACTIVE")

    def process_reading(self, reading: SensorReading) -> AlarmState:
        """Evaluate a sensor reading and advance the security state machine."""
        if self.state in (AlarmState.CALIBRATING, AlarmState.DISARMED, AlarmState.LOCKED_OUT, AlarmState.ALARM_TRIGGERED):
            return self.state

        if self.state == AlarmState.ARMED:
            self._pir_streak = self._pir_streak + 1 if reading.pir_motion else 0
            proximity_breach = (self.baseline_cm - reading.ultrasonic_cm) >= self.proximity_delta_cm

            if reading.door_open or self._pir_streak >= self.pir_confirm_samples or proximity_breach:
                self.state = AlarmState.ENTRY_DELAY
                self._entry_started_ms = reading.timestamp_ms
                self.event_log.append(f"ENTRY_DELAY at {reading.timestamp_ms}ms")
            return self.state

        if self.state == AlarmState.ENTRY_DELAY:
            assert self._entry_started_ms is not None
            if (reading.timestamp_ms - self._entry_started_ms) >= self.entry_delay_ms:
                self.state = AlarmState.ALARM_TRIGGERED
                self.event_log.append(f"ALARM_TRIGGERED at {reading.timestamp_ms}ms")
            return self.state

        return self.state

    def outputs(self) -> OutputSignals:
        """Return LED and buzzer output states corresponding to current system state."""
        mapping = {
            AlarmState.CALIBRATING: OutputSignals(False, True, False, False),
            AlarmState.DISARMED: OutputSignals(True, False, False, False),
            AlarmState.ARMED: OutputSignals(False, False, False, False),
            AlarmState.ENTRY_DELAY: OutputSignals(False, True, False, False),
            AlarmState.ALARM_TRIGGERED: OutputSignals(False, False, True, True),
            AlarmState.LOCKED_OUT: OutputSignals(False, False, True, True),
        }
        return mapping[self.state]
