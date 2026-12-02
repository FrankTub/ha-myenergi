"""Test the minimum charge level entities."""

import logging
from contextlib import contextmanager
from unittest.mock import patch

from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN
from homeassistant.components.number import SERVICE_SET_VALUE
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    mock_restore_cache_with_extra_data,
)

from custom_components.myenergi.const import CONF_CAR_BATTERY_SENSOR, DOMAIN

from . import (
    TEST_CONFIG_ENTRY_ID,
    create_mock_myenergi_config_entry,
    load_fixture_json,
    setup_mock_myenergi_config_entry,
)

SWITCH = "switch.test_zappi_1_minimum_charge_level"
NUMBER = "number.test_zappi_1_minimum_charge_level"
ACTIVE = "binary_sensor.test_zappi_1_minimum_charge_active"
ENTITIES = [SWITCH, NUMBER, ACTIVE]
BATTERY_OPTIONS = {CONF_CAR_BATTERY_SENSOR: "sensor.car_battery"}
SINGLE_ZAPPI = {"client_data": "client_single_zappi"}


async def setup_integration(hass: HomeAssistant, options=None, data=SINGLE_ZAPPI):
    entry = create_mock_myenergi_config_entry(hass, options=options)
    await setup_mock_myenergi_config_entry(hass, data, config_entry=entry)
    return entry


@contextmanager
def patched_api(client_data="client_single_zappi"):
    with (
        patch(
            "pymyenergi.client.MyenergiClient.fetch_data",
            return_value=load_fixture_json(client_data),
        ),
        patch(
            "pymyenergi.zappi.Zappi.fetch_history_data",
            return_value=load_fixture_json("history_zappi"),
        ),
        patch(
            "pymyenergi.eddi.Eddi.fetch_history_data",
            return_value=load_fixture_json("history_eddi"),
        ),
    ):
        yield


async def submit_options(hass: HomeAssistant, user_input) -> None:
    with patched_api():
        result = await hass.config_entries.options.async_init(TEST_CONFIG_ENTRY_ID)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], user_input=user_input
        )
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY


async def test_entities_exist_only_with_battery_sensor(hass: HomeAssistant) -> None:
    await setup_integration(hass)

    for entity_id in ENTITIES:
        assert hass.states.get(entity_id) is None


async def test_entities_exist_with_battery_sensor(hass: HomeAssistant) -> None:
    await setup_integration(hass, BATTERY_OPTIONS)

    for entity_id in ENTITIES:
        assert hass.states.get(entity_id) is not None


async def test_entities_are_on_the_zappi_device_with_translated_names(
    hass: HomeAssistant,
) -> None:
    entry = await setup_integration(hass, BATTERY_OPTIONS)

    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, 16042300), entry.entry_id
    )
    for entity_id, key in zip(
        ENTITIES,
        ["minimum_charge_level", "minimum_charge_level", "minimum_charge_active"],
    ):
        registered = entity_registry.async_get(entity_id)
        assert registered.device_id == device.id
        assert registered.unique_id == f"{entry.entry_id}-16042300-{key}"
    assert hass.states.get(SWITCH).name == "Test Zappi 1 Minimum charge level"
    assert hass.states.get(ACTIVE).name == "Test Zappi 1 Minimum charge active"


async def test_defaults(hass: HomeAssistant) -> None:
    await setup_integration(hass, BATTERY_OPTIONS)

    assert hass.states.get(SWITCH).state == STATE_OFF
    number = hass.states.get(NUMBER)
    assert number.state == "60"
    assert number.attributes["min"] == 20
    assert number.attributes["max"] == 100
    assert number.attributes["step"] == 5
    assert hass.states.get(ACTIVE).state == STATE_OFF


async def test_switch_and_number_hold_local_state(hass: HomeAssistant) -> None:
    await setup_integration(hass, BATTERY_OPTIONS)

    await hass.services.async_call(
        SWITCH_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: SWITCH}, blocking=True
    )
    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: NUMBER, "value": 75},
        blocking=True,
    )
    assert hass.states.get(SWITCH).state == STATE_ON
    assert hass.states.get(NUMBER).state == "75"

    await hass.services.async_call(
        SWITCH_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: SWITCH}, blocking=True
    )
    assert hass.states.get(SWITCH).state == STATE_OFF


async def test_switch_and_number_are_restored(hass: HomeAssistant) -> None:
    mock_restore_cache_with_extra_data(
        hass,
        [
            (State(SWITCH, STATE_ON), {}),
            (
                State(NUMBER, "85"),
                {
                    "native_value": 85.0,
                    "native_min_value": 20,
                    "native_max_value": 100,
                    "native_step": 5,
                    "native_unit_of_measurement": "%",
                },
            ),
        ],
    )

    await setup_integration(hass, BATTERY_OPTIONS)

    assert hass.states.get(SWITCH).state == STATE_ON
    assert hass.states.get(NUMBER).state == "85"


async def test_options_flow_sets_and_clears_battery_sensor(
    hass: HomeAssistant,
) -> None:
    entry = await setup_integration(hass)
    assert hass.states.get(SWITCH) is None

    await submit_options(
        hass, {"scan_interval": 60, CONF_CAR_BATTERY_SENSOR: "sensor.car_battery"}
    )
    assert entry.options[CONF_CAR_BATTERY_SENSOR] == "sensor.car_battery"
    for entity_id in ENTITIES:
        assert hass.states.get(entity_id) is not None

    await submit_options(hass, {"scan_interval": 60})
    assert CONF_CAR_BATTERY_SENSOR not in entry.options
    for entity_id in ENTITIES:
        assert hass.states.get(entity_id) is None


async def test_multiple_zappis_get_no_entities_and_a_warning(
    hass: HomeAssistant, caplog
) -> None:
    with caplog.at_level(logging.WARNING):
        await setup_integration(hass, BATTERY_OPTIONS, data=None)

    for entity_id in ENTITIES:
        assert hass.states.get(entity_id) is None
    assert "minimum charge level" in caplog.text.lower()
