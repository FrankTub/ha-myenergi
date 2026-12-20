"""Test the minimum charge level entities."""

import logging
from contextlib import contextmanager
from datetime import timedelta
from unittest.mock import MagicMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN
from homeassistant.components.number import SERVICE_SET_VALUE
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    mock_restore_cache_with_extra_data,
)

from custom_components.myenergi.const import (
    CHARGE_MODE_ECO_PLUS,
    CHARGE_MODE_FAST,
    CONF_CAR_BATTERY_SENSOR,
    DOMAIN,
    MIN_CHARGE_STALE_AFTER,
    PHASE_SETTING_AUTO,
)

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
    if isinstance(client_data, str):
        client_data = load_fixture_json(client_data)
    with (
        patch(
            "pymyenergi.client.MyenergiClient.fetch_data",
            return_value=client_data,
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


async def test_restored_number_is_kept_in_range(hass: HomeAssistant) -> None:
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State(NUMBER, "10"),
                {
                    "native_value": 10.0,
                    "native_min_value": 20,
                    "native_max_value": 100,
                    "native_step": 5,
                    "native_unit_of_measurement": "%",
                },
            )
        ],
    )

    await setup_integration(hass, BATTERY_OPTIONS)

    assert hass.states.get(NUMBER).state == "20"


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


BATTERY = "sensor.car_battery"
STALE_AFTER_PLUS_A_MINUTE = MIN_CHARGE_STALE_AFTER + timedelta(minutes=1)
DISCONNECTED = "A"
CONNECTED = "B2"
FAST = 1
ECO_PLUS = 3
STOPPED = 4


PAUSED = 1
COMPLETED = 5


def zappi_data(pst=CONNECTED, zmo=FAST, sta=PAUSED):
    data = load_fixture_json("client_single_zappi")
    for group in data["devices"]:
        for zappi in group.get("zappi", []):
            zappi.update(pst=pst, zmo=zmo, sta=sta)
    return data


async def setup_minimum_charge(
    hass: HomeAssistant, battery, pst=CONNECTED, switch_on=True, zmo=FAST
) -> None:
    hass.states.async_set(BATTERY, battery)
    entry = create_mock_myenergi_config_entry(hass, options=BATTERY_OPTIONS)
    with patched_api(zappi_data(pst, zmo)):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    if switch_on:
        await turn_switch(hass, SERVICE_TURN_ON)


async def turn_switch(hass: HomeAssistant, service) -> None:
    await hass.services.async_call(
        SWITCH_DOMAIN, service, {ATTR_ENTITY_ID: SWITCH}, blocking=True
    )
    await hass.async_block_till_done()


async def refresh(hass: HomeAssistant, pst=CONNECTED, zmo=FAST, sta=PAUSED) -> None:
    coordinator = hass.data[DOMAIN][TEST_CONFIG_ENTRY_ID]
    with patched_api(zappi_data(pst, zmo, sta)):
        await coordinator.async_refresh()
        await hass.async_block_till_done()


async def set_battery(hass: HomeAssistant, value) -> None:
    hass.states.async_set(BATTERY, value)
    await hass.async_block_till_done()


def assert_started(charge_mode: MagicMock, phase_setting: MagicMock, hass) -> None:
    charge_mode.assert_called_once_with(CHARGE_MODE_FAST)
    phase_setting.assert_called_once_with(PHASE_SETTING_AUTO)
    assert hass.states.get(ACTIVE).state == STATE_ON


def assert_not_started(charge_mode: MagicMock, phase_setting: MagicMock, hass) -> None:
    charge_mode.assert_not_called()
    phase_setting.assert_not_called()
    assert hass.states.get(ACTIVE).state == STATE_OFF


async def test_start_on_plug_in_below_minimum(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "40", pst=DISCONNECTED)
    assert_not_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)

    await refresh(hass, pst=CONNECTED)

    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_start_when_switch_turned_on_while_connected_below_minimum(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "40", switch_on=False)
    assert_not_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)

    await turn_switch(hass, SERVICE_TURN_ON)

    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_start_when_battery_drops_below_minimum_without_a_poll(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "70")
    assert_not_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)

    await set_battery(hass, "55")

    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


@pytest.mark.parametrize(
    "battery", [STATE_UNAVAILABLE, STATE_UNKNOWN, "low", "nan", "inf", "-inf"]
)
async def test_no_start_without_a_numeric_battery_level(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    battery,
) -> None:
    await setup_minimum_charge(hass, battery, pst=DISCONNECTED)
    await refresh(hass, pst=CONNECTED)

    assert_not_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_no_start_without_a_battery_state(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "40", pst=DISCONNECTED)
    hass.states.async_remove(BATTERY)
    await refresh(hass, pst=CONNECTED)

    assert_not_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


@pytest.mark.parametrize("battery", ["60", "80"])
async def test_no_start_at_or_above_minimum(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    battery,
) -> None:
    await setup_minimum_charge(hass, battery, pst=DISCONNECTED)
    await refresh(hass, pst=CONNECTED)

    assert_not_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_no_start_with_switch_off(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "40", pst=DISCONNECTED, switch_on=False)
    await refresh(hass, pst=CONNECTED)
    await set_battery(hass, "35")

    assert_not_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_no_start_while_disconnected(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "40", pst=DISCONNECTED)
    await set_battery(hass, "35")

    assert_not_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_no_repeated_commands_while_active(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "40")
    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)

    await set_battery(hass, "45")
    await refresh(hass)
    await turn_switch(hass, SERVICE_TURN_ON)

    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_start_uses_the_minimum_charge_level_number(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "70", pst=DISCONNECTED)
    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: NUMBER, "value": 80},
        blocking=True,
    )

    await refresh(hass, pst=CONNECTED)

    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def setup_active(hass: HomeAssistant, battery="40", zmo=FAST) -> None:
    await setup_minimum_charge(hass, battery)
    await refresh(hass, zmo=zmo)


async def setup_stale_handover(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await setup_active(hass)
    freezer.tick(STALE_AFTER_PLUS_A_MINUTE)
    await refresh(hass)


def assert_handed_over(charge_mode: MagicMock, phase_setting: MagicMock, hass) -> None:
    assert charge_mode.call_args_list[-1].args == (CHARGE_MODE_ECO_PLUS,)
    assert charge_mode.call_count == 2
    phase_setting.assert_called_once_with(PHASE_SETTING_AUTO)
    assert hass.states.get(ACTIVE).state == STATE_OFF


def assert_no_further_commands(charge_mode: MagicMock, phase_setting, hass) -> None:
    charge_mode.assert_called_once_with(CHARGE_MODE_FAST)
    phase_setting.assert_called_once_with(PHASE_SETTING_AUTO)
    assert hass.states.get(ACTIVE).state == STATE_OFF


@pytest.mark.parametrize("battery", ["60", "75"])
async def test_handover_to_eco_plus_when_minimum_is_reached(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    battery,
) -> None:
    await setup_minimum_charge(hass, "40")

    await set_battery(hass, battery)

    assert_handed_over(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_handover_to_eco_plus_when_switch_turned_off(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "40")

    await turn_switch(hass, SERVICE_TURN_OFF)

    assert_handed_over(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


@pytest.mark.parametrize("battery", [STATE_UNAVAILABLE, STATE_UNKNOWN, "nan"])
async def test_handover_to_eco_plus_when_battery_becomes_unavailable(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    battery,
) -> None:
    await setup_minimum_charge(hass, "40")

    await set_battery(hass, battery)

    assert_handed_over(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_handover_to_eco_plus_when_battery_level_goes_stale(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    await setup_active(hass)

    freezer.tick(STALE_AFTER_PLUS_A_MINUTE)
    await refresh(hass)

    assert_handed_over(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_changing_battery_level_keeps_the_fast_charge_going(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    await setup_active(hass)

    freezer.tick(MIN_CHARGE_STALE_AFTER * 2 / 3)
    await set_battery(hass, "45")
    freezer.tick(MIN_CHARGE_STALE_AFTER * 2 / 3)
    await refresh(hass)

    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_stale_time_counts_from_the_start_of_the_fast_charge(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    await setup_minimum_charge(hass, "40", pst=DISCONNECTED)
    freezer.tick(timedelta(hours=2))

    await refresh(hass, pst=CONNECTED)
    await refresh(hass)
    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)

    freezer.tick(STALE_AFTER_PLUS_A_MINUTE)
    await refresh(hass)
    assert_handed_over(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_no_restart_on_the_same_stale_battery_reading(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    await setup_stale_handover(hass, freezer)

    await refresh(hass, zmo=ECO_PLUS)
    await turn_switch(hass, SERVICE_TURN_ON)

    assert_handed_over(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_restart_after_a_new_battery_reading(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    await setup_stale_handover(hass, freezer)

    await set_battery(hass, "42")

    assert mock_zappi_set_charge_mode.call_args_list[-1].args == (CHARGE_MODE_FAST,)
    assert mock_zappi_set_charge_mode.call_count == 3
    assert hass.states.get(ACTIVE).state == STATE_ON


async def test_no_restart_when_the_stale_level_returns_after_unavailable(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    await setup_stale_handover(hass, freezer)

    await set_battery(hass, STATE_UNAVAILABLE)
    await set_battery(hass, "40")
    await refresh(hass, zmo=ECO_PLUS)

    assert_handed_over(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_new_plug_in_clears_the_stale_battery_reading(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    await setup_stale_handover(hass, freezer)

    await refresh(hass, pst=DISCONNECTED, zmo=ECO_PLUS)
    await refresh(hass, pst=CONNECTED, zmo=ECO_PLUS)

    assert mock_zappi_set_charge_mode.call_count == 3
    assert hass.states.get(ACTIVE).state == STATE_ON


async def test_unplugging_ends_the_fast_charge_without_a_command(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "40")

    await refresh(hass, pst=DISCONNECTED)

    assert_no_further_commands(
        mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass
    )


@pytest.mark.parametrize("mode", [STOPPED, ECO_PLUS])
async def test_external_charge_mode_change_is_an_override(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    mode,
) -> None:
    await setup_active(hass)

    await refresh(hass, zmo=mode)

    assert_no_further_commands(
        mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass
    )
    await set_battery(hass, "30")
    await set_battery(hass, "80")
    assert_no_further_commands(
        mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass
    )


async def test_no_start_while_overridden_even_below_minimum(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_active(hass)
    await refresh(hass, zmo=STOPPED)

    await turn_switch(hass, SERVICE_TURN_OFF)
    await turn_switch(hass, SERVICE_TURN_ON)
    await set_battery(hass, "35")
    await refresh(hass, zmo=STOPPED)

    assert_no_further_commands(
        mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass
    )


async def test_new_plug_in_clears_the_override(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_active(hass)
    await refresh(hass, zmo=STOPPED)
    await refresh(hass, pst=DISCONNECTED, zmo=STOPPED)
    assert mock_zappi_set_charge_mode.call_count == 1

    await refresh(hass, pst=CONNECTED, zmo=STOPPED)

    assert mock_zappi_set_charge_mode.call_count == 2
    assert hass.states.get(ACTIVE).state == STATE_ON


async def test_own_fast_command_is_not_an_override(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "40", zmo=ECO_PLUS)
    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)

    await refresh(hass, zmo=ECO_PLUS)

    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)
    await refresh(hass, zmo=FAST)
    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_changing_the_minimum_starts_without_a_poll(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_minimum_charge(hass, "70")
    assert_not_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)

    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: NUMBER, "value": 80},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_failing_fast_command_leaves_active_off(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    mock_zappi_set_charge_mode.side_effect = TimeoutError("myenergi unreachable")
    await setup_minimum_charge(hass, "40", switch_on=False)

    with pytest.raises(TimeoutError):
        await turn_switch(hass, SERVICE_TURN_ON)

    assert hass.states.get(ACTIVE).state == STATE_OFF


async def test_failing_phase_command_still_hands_over_from_fast(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    mock_zappi_set_phase_setting.side_effect = TimeoutError("myenergi unreachable")
    await setup_minimum_charge(hass, "40", switch_on=False)

    with pytest.raises(TimeoutError):
        await turn_switch(hass, SERVICE_TURN_ON)
    assert hass.states.get(ACTIVE).state == STATE_ON

    await set_battery(hass, "60")

    assert_handed_over(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)


async def test_failing_handover_is_retried(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_active(hass)
    mock_zappi_set_charge_mode.side_effect = TimeoutError("myenergi unreachable")

    with pytest.raises(TimeoutError):
        await turn_switch(hass, SERVICE_TURN_OFF)
    assert hass.states.get(ACTIVE).state == STATE_ON

    mock_zappi_set_charge_mode.side_effect = None
    await refresh(hass)

    assert mock_zappi_set_charge_mode.call_args_list[-1].args == (CHARGE_MODE_ECO_PLUS,)
    assert hass.states.get(ACTIVE).state == STATE_OFF


@pytest.mark.parametrize("mode", [ECO_PLUS, STOPPED])
async def test_non_fast_mode_after_the_first_poll_is_an_override(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
    mode,
) -> None:
    await setup_minimum_charge(hass, "40", zmo=ECO_PLUS)
    assert_started(mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass)

    await refresh(hass, zmo=mode)
    await refresh(hass, zmo=mode)

    assert_no_further_commands(
        mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass
    )
    await set_battery(hass, "80")
    assert_no_further_commands(
        mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass
    )


async def test_late_poll_after_a_battery_change_is_not_an_override(
    hass: HomeAssistant,
) -> None:
    with patch("pymyenergi.connection.Connection.get"):
        await setup_minimum_charge(hass, "40", zmo=ECO_PLUS)
        assert hass.states.get(ACTIVE).state == STATE_ON

        await set_battery(hass, "45")
        await refresh(hass, zmo=ECO_PLUS)

        assert hass.states.get(ACTIVE).state == STATE_ON


async def test_stopping_after_completed_is_an_override(
    hass: HomeAssistant,
    mock_zappi_set_charge_mode: MagicMock,
    mock_zappi_set_phase_setting: MagicMock,
) -> None:
    await setup_active(hass)
    await refresh(hass, zmo=FAST, sta=COMPLETED)
    assert hass.states.get(ACTIVE).state == STATE_ON

    await refresh(hass, zmo=STOPPED, sta=COMPLETED)

    assert_no_further_commands(
        mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass
    )
    await set_battery(hass, "80")
    assert_no_further_commands(
        mock_zappi_set_charge_mode, mock_zappi_set_phase_setting, hass
    )
