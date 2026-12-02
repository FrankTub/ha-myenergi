"""Fast charge the car toward the minimum battery level."""

import asyncio
import math

from homeassistant.core import HomeAssistant

from .const import (
    CHARGE_MODE_ECO_PLUS,
    CHARGE_MODE_FAST,
    MIN_CHARGE_LEVEL_DEFAULT,
    PHASE_SETTING_AUTO,
)

EV_DISCONNECTED = "EV Disconnected"


class MinimumChargeController:
    """Decides when the Zappi fast charges toward the minimum battery level."""

    def __init__(self, hass: HomeAssistant, zappi, battery_sensor: str) -> None:
        self.hass = hass
        self.zappi = zappi
        self.battery_sensor = battery_sensor
        self.enabled = False
        self.minimum = MIN_CHARGE_LEVEL_DEFAULT
        self.active = False
        self.overridden_by_user = False
        self._polls_since_start = 0
        self._last_plug_status = None
        self._listeners = []
        self._lock = asyncio.Lock()

    def add_listener(self, listener):
        """Call listener whenever active changes; return a function that removes it."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    async def async_set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        await self.async_evaluate()

    async def async_set_minimum(self, minimum: int) -> None:
        self.minimum = minimum
        await self.async_evaluate()

    def _battery_level(self):
        state = self.hass.states.get(self.battery_sensor)
        try:
            level = float(state.state)
        except (AttributeError, ValueError):
            return None
        return level if math.isfinite(level) else None

    def _needs_charge(self) -> bool:
        battery = self._battery_level()
        return self.enabled and battery is not None and battery < self.minimum

    def _set_active(self, active: bool) -> None:
        self.active = active
        for listener in self._listeners:
            listener()

    async def async_evaluate(self, polled: bool = False) -> None:
        """Start or end the fast charge; polled is True right after fresh Zappi data."""
        async with self._lock:
            plug_status = self.zappi.plug_status
            connected = plug_status != EV_DISCONNECTED
            if self._last_plug_status == EV_DISCONNECTED and connected:
                self.overridden_by_user = False
            self._last_plug_status = plug_status

            if self.active:
                await self._evaluate_active(connected, polled)
            elif connected and not self.overridden_by_user and self._needs_charge():
                await self.zappi.set_charge_mode(CHARGE_MODE_FAST)
                await self.zappi.set_phase_setting(PHASE_SETTING_AUTO)
                self._polls_since_start = 0
                self._set_active(True)

    async def _evaluate_active(self, connected: bool, polled: bool) -> None:
        if not connected:
            self._set_active(False)
            return
        if polled:
            self._polls_since_start += 1
            # The first poll after the command may still report the earlier mode.
            if (
                self._polls_since_start > 1
                and self.zappi.charge_mode != CHARGE_MODE_FAST
            ):
                self.overridden_by_user = True
                self._set_active(False)
                return
        if not self._needs_charge():
            self._set_active(False)
            await self.zappi.set_charge_mode(CHARGE_MODE_ECO_PLUS)
