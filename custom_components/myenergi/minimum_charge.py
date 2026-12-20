"""Fast charge the car toward the minimum battery level."""

import asyncio
import math

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import (
    CHARGE_MODE_ECO_PLUS,
    CHARGE_MODE_FAST,
    EV_DISCONNECTED,
    MIN_CHARGE_LEVEL_DEFAULT,
    MIN_CHARGE_STALE_AFTER,
    PHASE_SETTING_AUTO,
)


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
        self._active_since = None
        self._stale_reading = None
        self._next_poll_may_predate_fast = False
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

    def _battery_changed_at(self):
        state = self.hass.states.get(self.battery_sensor)
        return state.last_changed if state else None

    def _battery_stale(self) -> bool:
        since = max(self._battery_changed_at(), self._active_since)
        return dt_util.utcnow() - since > MIN_CHARGE_STALE_AFTER

    def _waiting_for_new_reading(self) -> bool:
        return (
            self._stale_reading is not None
            and self._battery_changed_at() == self._stale_reading
        )

    def _set_active(self, active: bool) -> None:
        self.active = active
        for listener in self._listeners:
            listener()

    async def async_evaluate(self, fresh_poll: bool = False) -> None:
        """Start or end the fast charge; fresh_poll is True right after new Zappi data."""
        async with self._lock:
            plug_status = self.zappi.plug_status
            connected = plug_status != EV_DISCONNECTED
            if self._last_plug_status == EV_DISCONNECTED and connected:
                self.overridden_by_user = False
                self._stale_reading = None
            self._last_plug_status = plug_status

            if self.active:
                await self._evaluate_active(connected, fresh_poll)
            elif (
                connected
                and not self.overridden_by_user
                and self._needs_charge()
                and not self._waiting_for_new_reading()
            ):
                await self.zappi.set_charge_mode(CHARGE_MODE_FAST)
                self._next_poll_may_predate_fast = True
                self._active_since = dt_util.utcnow()
                self._set_active(True)
                await self.zappi.set_phase_setting(PHASE_SETTING_AUTO)

    async def _evaluate_active(self, connected: bool, fresh_poll: bool) -> None:
        if not connected:
            self._set_active(False)
            return
        if fresh_poll:
            if self._next_poll_may_predate_fast:
                self._next_poll_may_predate_fast = False
            elif self.zappi.charge_mode != CHARGE_MODE_FAST:
                self.overridden_by_user = True
                self._set_active(False)
                return
        if not self._needs_charge():
            await self._hand_over()
        elif self._battery_stale():
            self._stale_reading = self._battery_changed_at()
            await self._hand_over()

    async def _hand_over(self) -> None:
        await self.zappi.set_charge_mode(CHARGE_MODE_ECO_PLUS)
        self._set_active(False)
