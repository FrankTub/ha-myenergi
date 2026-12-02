"""Fast charge the car toward the minimum battery level."""

from homeassistant.core import HomeAssistant

from .const import MIN_CHARGE_LEVEL_DEFAULT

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
        self.overridden = False
        self._fast_seen = False
        self._last_plug_status = None
        self._listeners = []

    def add_listener(self, listener):
        """Call listener whenever active changes; return a function that removes it."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _battery_level(self):
        state = self.hass.states.get(self.battery_sensor)
        try:
            return float(state.state)
        except (AttributeError, ValueError):
            return None

    def _set_active(self, active: bool) -> None:
        self.active = active
        self._fast_seen = False
        for listener in self._listeners:
            listener()

    async def async_evaluate(self) -> None:
        plug_status = self.zappi.plug_status
        connected = plug_status != EV_DISCONNECTED
        if self._last_plug_status == EV_DISCONNECTED and connected:
            self.overridden = False
        self._last_plug_status = plug_status

        battery = self._battery_level()
        if self.active:
            if not connected:
                self._set_active(False)
            elif self.zappi.charge_mode == "Fast":
                self._fast_seen = True
            elif self._fast_seen:
                self._set_active(False)
                self.overridden = True
            if self.active and (
                battery is None or battery >= self.minimum or not self.enabled
            ):
                self._set_active(False)
                await self.zappi.set_charge_mode("Eco+")
            return

        if (
            self.enabled
            and connected
            and not self.overridden
            and battery is not None
            and battery < self.minimum
        ):
            self._set_active(True)
            await self.zappi.set_charge_mode("Fast")
            await self.zappi.set_phase_setting("auto")
