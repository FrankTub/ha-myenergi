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

    async def async_evaluate(self) -> None:
        if self.active or not self.enabled:
            return
        if self.zappi.plug_status == EV_DISCONNECTED:
            return
        battery = self._battery_level()
        if battery is None or battery >= self.minimum:
            return
        self.active = True
        await self.zappi.set_charge_mode("Fast")
        await self.zappi.set_phase_setting("auto")
        for listener in self._listeners:
            listener()
