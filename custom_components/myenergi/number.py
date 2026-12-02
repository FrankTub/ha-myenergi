"""Sensor platform for myenergi."""

from homeassistant.components.number import NumberEntity, RestoreNumber
from homeassistant.const import PERCENTAGE
from homeassistant.helpers.entity import EntityCategory

from .const import (
    DOMAIN,
    MIN_CHARGE_LEVEL_MAX,
    MIN_CHARGE_LEVEL_MIN,
    MIN_CHARGE_LEVEL_STEP,
)
from .entity import MinimumChargeEntity, MyenergiEntity

ENTITY_CATEGORY_CONFIG = EntityCategory.CONFIG


async def async_setup_entry(hass, entry, async_add_devices):
    """Setup number platform."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    devices = []
    # Don't cause a refresh when fetching devices
    all_devices = await coordinator.client.get_devices("all", False)
    for device in all_devices:
        # Zappi only numbers
        if device.kind == "zappi":
            devices.append(MinimumGreenLevelNumber(coordinator, device, entry))
            devices.append(DevicePriorityNumber(coordinator, device, entry))
        elif device.kind == "eddi":
            devices.append(HeaterPriorityNumber(coordinator, device, entry))
            devices.append(DevicePriorityNumber(coordinator, device, entry))
        elif device.kind == "libbi":
            devices.append(DevicePriorityNumber(coordinator, device, entry))
            devices.append(TargetChargePercentSlider(coordinator, device, entry))
    if coordinator.minimum_charge:
        devices.append(
            MinimumChargeLevelNumber(
                coordinator, coordinator.minimum_charge.zappi, entry
            )
        )
    async_add_devices(devices)


class MinimumChargeLevelNumber(MinimumChargeEntity, RestoreNumber):
    """Local number holding the minimum battery level of the car."""

    _attr_native_min_value = MIN_CHARGE_LEVEL_MIN
    _attr_native_max_value = MIN_CHARGE_LEVEL_MAX
    _attr_native_step = MIN_CHARGE_LEVEL_STEP
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, coordinator, device, config_entry):
        super().__init__(coordinator, device, config_entry, "minimum_charge_level")
        self.controller = coordinator.minimum_charge

    @property
    def native_value(self):
        return self.controller.minimum

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            self.controller.minimum = int(
                min(max(last.native_value, MIN_CHARGE_LEVEL_MIN), MIN_CHARGE_LEVEL_MAX)
            )

    async def async_set_native_value(self, value: float) -> None:
        await self.controller.async_set_minimum(int(value))
        self.async_write_ha_state()


class HeaterPriorityNumber(MyenergiEntity, NumberEntity):
    """myenergi Sensor class."""

    def __init__(self, coordinator, device, config_entry):
        super().__init__(
            coordinator,
            device,
            config_entry,
            {"attrs": {}, "category": ENTITY_CATEGORY_CONFIG},
        )

    @property
    def unique_id(self):
        """Return a unique ID to use for this entity."""
        return (
            f"{self.config_entry.entry_id}-{self.device.serial_number}-heater_priority"
        )

    @property
    def entity_category(self):
        return self.meta["category"]

    @property
    def name(self):
        """Return the name of the sensor."""
        return f"myenergi {self.device.name} Heater Priority"

    @property
    def native_value(self):
        """Return the state of the sensor."""
        return self.device.heater_priority

    async def async_set_native_value(self, value: float) -> None:
        """Change the selected option."""
        await self.device.set_heater_priority(f"heater{int(value)}")
        self.async_schedule_update_ha_state()

    @property
    def native_min_value(self):
        return 1

    @property
    def native_max_value(self):
        return 2

    @property
    def native_step(self):
        return 1


class DevicePriorityNumber(MyenergiEntity, NumberEntity):
    """myenergi number class."""

    def __init__(self, coordinator, device, config_entry):
        super().__init__(
            coordinator,
            device,
            config_entry,
            {"attrs": {}, "category": ENTITY_CATEGORY_CONFIG},
        )

    @property
    def unique_id(self):
        """Return a unique ID to use for this entity."""
        return (
            f"{self.config_entry.entry_id}-{self.device.serial_number}-device_priority"
        )

    @property
    def name(self):
        """Return the name of the sensor."""
        return f"myenergi {self.device.name} Device Priority"

    @property
    def native_value(self):
        """Return the state of the sensor."""
        return self.device.priority

    async def async_set_native_value(self, value: float) -> None:
        """Change the selected option."""
        await self.device.set_priority(int(value))
        self.async_schedule_update_ha_state()

    @property
    def icon(self):
        """Return the icon of the select."""
        return "mdi:sort-numeric-variant"

    @property
    def native_min_value(self):
        return 1

    @property
    def native_max_value(self):
        return 10

    @property
    def native_step(self):
        return 1


class MinimumGreenLevelNumber(MyenergiEntity, NumberEntity):
    """myenergi Sensor class."""

    def __init__(self, coordinator, device, config_entry):
        super().__init__(
            coordinator,
            device,
            config_entry,
            {"attrs": {}, "category": ENTITY_CATEGORY_CONFIG},
        )

    @property
    def unique_id(self):
        """Return a unique ID to use for this entity."""
        return f"{self.config_entry.entry_id}-{self.device.serial_number}-minimum_green_level"

    @property
    def name(self):
        """Return the name of the sensor."""
        return f"myenergi {self.device.name} Minimum Green Level"

    @property
    def icon(self):
        """Return the icon of the select."""
        return "mdi:leaf"

    @property
    def native_value(self):
        """Return the state of the sensor."""
        return self.device.minimum_green_level

    async def async_set_native_value(self, value: float) -> None:
        """Change the selected option."""
        await self.device.set_minimum_green_level(int(value))
        self.async_schedule_update_ha_state()

    @property
    def native_min_value(self):
        return 0

    @property
    def native_max_value(self):
        return 100

    @property
    def native_step(self):
        return 1


class TargetChargePercentSlider(MyenergiEntity, NumberEntity):
    """Charge Target"""

    def __init__(self, coordinator, device, config_entry):
        super().__init__(
            coordinator,
            device,
            config_entry,
            {"attrs": {}, "category": ENTITY_CATEGORY_CONFIG},
        )

    @property
    def unique_id(self):
        """Return a unique ID for this entity."""
        return f"{self.config_entry.entry_id}-{self.device.serial_number}-Charge-Target"

    @property
    def name(self):
        """Return the name of the slider."""
        return f"myenergi {self.device.name} Charge Target (%)"

    @property
    def native_value(self):
        """Return the current charge target as a percentage of battery capacity."""
        if self.device.battery_size:
            return round(self.device.charge_target / self.device.battery_size * 100)
        return 0

    async def async_set_native_value(self, value: float) -> None:
        """Set a new charge target percentage (converted to Wh)."""
        if self.device.battery_size:
            target_wh = int((value / 100) * (self.device.battery_size * 1000))
            await self.device.set_charge_target(target_wh)
            self.async_schedule_update_ha_state()

    @property
    def icon(self):
        """Return the icon representing the slider."""
        return "mdi:percent"

    @property
    def native_min_value(self):
        return 0

    @property
    def native_max_value(self):
        return 100

    @property
    def native_step(self):
        return 5
