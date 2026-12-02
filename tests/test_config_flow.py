"""Tests for Klipsch Flexus config flow."""

from __future__ import annotations

from contextlib import contextmanager
from ipaddress import ip_address
from unittest.mock import AsyncMock, patch

import pytest
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_MODEL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

try:
    from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
except ImportError:  # HA < 2026.2
    from homeassistant.components.zeroconf import ZeroconfServiceInfo

from custom_components.klipsch_flexus.const import (
    CONF_DEVICE_MAC,
    CONF_MONITOR_SPEAKERS,
    CONF_SCAN_INTERVAL,
    CONF_VOLUME_STEP,
    DOMAIN,
)

from .conftest import MOCK_HOST, MOCK_STATUS

# settings:/system/primaryMacAddress as the device returns it (roles=value)
MOCK_PRIMARY_MAC = [{"type": "string_", "string_": "34:3D:7F:00:2F:3D"}]
MOCK_MAC_ID = "343d7f002f3d"

MOCK_ZEROCONF_DISCOVERY = ZeroconfServiceInfo(
    ip_address=ip_address(MOCK_HOST),
    ip_addresses=[ip_address(MOCK_HOST)],
    hostname="3fb1d5cd-a039-be9c-934c-877174add9bf.local.",
    name="Flexus-Core-300-3fb1d5cda039be9c934c877174add9bf._googlecast._tcp.local.",
    port=8009,
    type="_googlecast._tcp.local.",
    properties={
        "id": "3fb1d5cda039be9c934c877174add9bf",
        "md": "Flexus Core 300",
        "fn": "Klipsch Flexus CORE 300",
        "ca": "199172",
        "st": "0",
    },
)

MOCK_AIRCAST_DISCOVERY = ZeroconfServiceInfo(
    ip_address=ip_address("192.168.1.100"),
    ip_addresses=[ip_address("192.168.1.100")],
    hostname="aircast-proxy.local.",
    name="Klipsch-Flexus-CORE-300._googlecast._tcp.local.",
    port=8009,
    type="_googlecast._tcp.local.",
    properties={
        "id": "aircast-proxy-id",
        "md": "Klipsch Flexus CORE 300",
        "fn": "Klipsch Flexus CORE 300",
        "am": "aircast",
    },
)


async def test_user_flow_success(hass: HomeAssistant) -> None:
    """Test successful user config flow."""
    with (
        patch("custom_components.klipsch_flexus.config_flow.KlipschAPI") as mock_cls,
        patch("custom_components.klipsch_flexus.async_setup_entry", return_value=True),
    ):
        api = mock_cls.return_value
        api.get_status = AsyncMock(return_value=MOCK_STATUS)
        # No eureka_info and no primary MAC → host-based unique_id and title.
        api.get_device_info = AsyncMock(return_value=None)
        api.get_data = AsyncMock(side_effect=ConnectionError)
        api.close = AsyncMock()

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "user"

        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: MOCK_HOST})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["title"] == f"Klipsch Flexus ({MOCK_HOST})"
        assert result["data"] == {CONF_HOST: MOCK_HOST}
        assert result["result"].unique_id == MOCK_HOST


async def test_user_flow_unique_id_is_primary_mac(hass: HomeAssistant) -> None:
    """The device-reported primary MAC is the unique_id (lowercase, no separators),
    ahead of the eureka MAC — the same id the zeroconf flow derives."""
    with (
        patch("custom_components.klipsch_flexus.config_flow.KlipschAPI") as mock_cls,
        patch("custom_components.klipsch_flexus.async_setup_entry", return_value=True),
    ):
        api = mock_cls.return_value
        api.get_status = AsyncMock(return_value=MOCK_STATUS)
        api.get_device_info = AsyncMock(return_value={"mac_address": "34:3D:7F:00:2F:3E", "name": "Living Room"})
        api.get_data = AsyncMock(return_value=MOCK_PRIMARY_MAC)
        api.close = AsyncMock()

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: MOCK_HOST})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == MOCK_MAC_ID
    assert result["title"] == "Living Room"
    api.get_data.assert_awaited_once_with("settings:/system/primaryMacAddress")


async def test_user_flow_aborts_when_host_already_configured(hass: HomeAssistant) -> None:
    """An entry for the same IP (any unique_id, e.g. an old host/UUID-keyed one)
    aborts before the device is even contacted."""
    MockConfigEntry(
        domain=DOMAIN, unique_id="3fb1d5cda039be9c934c877174add9bf", data={CONF_HOST: MOCK_HOST}
    ).add_to_hass(hass)
    with patch("custom_components.klipsch_flexus.config_flow.KlipschAPI") as mock_cls:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: MOCK_HOST})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    mock_cls.assert_not_called()


async def test_user_flow_cannot_connect(hass: HomeAssistant) -> None:
    """Test config flow when device is offline."""
    with patch("custom_components.klipsch_flexus.config_flow.KlipschAPI") as mock_cls:
        api = mock_cls.return_value
        api.get_status = AsyncMock(return_value={"online": False})
        api.close = AsyncMock()

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: MOCK_HOST})
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_exception(hass: HomeAssistant) -> None:
    """Test config flow when API raises exception."""
    with patch("custom_components.klipsch_flexus.config_flow.KlipschAPI") as mock_cls:
        api = mock_cls.return_value
        api.get_status = AsyncMock(side_effect=ConnectionError)
        api.close = AsyncMock()

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: MOCK_HOST})
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "cannot_connect"}


@contextmanager
def _patch_api(primary_mac=MOCK_PRIMARY_MAC):
    """Patch the flow's API client; ``primary_mac=None`` makes the MAC read fail."""
    with patch("custom_components.klipsch_flexus.config_flow.KlipschAPI") as mock_cls:
        api = mock_cls.return_value
        if primary_mac is None:
            api.get_data = AsyncMock(side_effect=ConnectionError)
        else:
            api.get_data = AsyncMock(return_value=primary_mac)
        api.close = AsyncMock()
        yield mock_cls


async def test_zeroconf_discovery(hass: HomeAssistant) -> None:
    """Zeroconf keys the entry by the primary MAC and stores the Cast model."""
    with _patch_api(), patch("custom_components.klipsch_flexus.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_ZEROCONF},
            data=MOCK_ZEROCONF_DISCOVERY,
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "zeroconf_confirm"

        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == f"Klipsch Flexus ({MOCK_HOST})"
    assert result["data"] == {CONF_HOST: MOCK_HOST, CONF_MODEL: "Flexus Core 300"}
    assert result["result"].unique_id == MOCK_MAC_ID


async def test_zeroconf_falls_back_to_cast_id(hass: HomeAssistant) -> None:
    """If the primary MAC can't be read, the Cast UUID is the unique_id (as before)."""
    with _patch_api(primary_mac=None):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=MOCK_ZEROCONF_DISCOVERY
        )
    assert result["type"] is FlowResultType.FORM
    flow = hass.config_entries.flow.async_get(result["flow_id"])
    assert flow["context"]["unique_id"] == "3fb1d5cda039be9c934c877174add9bf"


async def test_zeroconf_matches_user_entry_and_updates_host(hass: HomeAssistant) -> None:
    """A manually added (MAC-keyed) soundbar is recognised by discovery, which
    aborts and picks up its new IP instead of offering a duplicate."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MOCK_MAC_ID, data={CONF_HOST: "192.168.1.50"})
    entry.add_to_hass(hass)
    with _patch_api():
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=MOCK_ZEROCONF_DISCOVERY
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == MOCK_HOST


async def test_zeroconf_follows_cast_uuid_entry_to_new_ip(hass: HomeAssistant) -> None:
    """An entry discovered before the MAC unique_id is keyed by the Cast UUID:
    discovery at a new IP updates its host instead of offering a duplicate."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="3fb1d5cda039be9c934c877174add9bf", data={CONF_HOST: "192.168.1.50"}
    )
    entry.add_to_hass(hass)
    with _patch_api():
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=MOCK_ZEROCONF_DISCOVERY
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == MOCK_HOST


async def test_zeroconf_respects_ignored_cast_uuid(hass: HomeAssistant) -> None:
    """A discovery the user ignored before the MAC unique_id stays ignored."""
    MockConfigEntry(
        domain=DOMAIN, unique_id="3fb1d5cda039be9c934c877174add9bf", source=config_entries.SOURCE_IGNORE, data={}
    ).add_to_hass(hass)
    with _patch_api():
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=MOCK_ZEROCONF_DISCOVERY
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_zeroconf_aborts_when_host_already_configured(hass: HomeAssistant) -> None:
    """An entry with the same IP but another unique_id (old host-keyed entry) is
    the same soundbar: abort without contacting the device."""
    MockConfigEntry(domain=DOMAIN, unique_id=MOCK_HOST, data={CONF_HOST: MOCK_HOST}).add_to_hass(hass)
    with _patch_api() as mock_cls:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=MOCK_ZEROCONF_DISCOVERY
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    mock_cls.assert_not_called()


async def test_zeroconf_rejects_aircast_proxy(hass: HomeAssistant) -> None:
    """Test Zeroconf rejects AirCast proxy devices."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_ZEROCONF},
        data=MOCK_AIRCAST_DISCOVERY,
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_klipsch_device"


async def test_zeroconf_rejects_non_klipsch(hass: HomeAssistant) -> None:
    """Test Zeroconf rejects non-Klipsch Cast devices."""
    non_klipsch = ZeroconfServiceInfo(
        ip_address=ip_address("192.168.1.200"),
        ip_addresses=[ip_address("192.168.1.200")],
        hostname="chromecast.local.",
        name="Chromecast-Ultra._googlecast._tcp.local.",
        port=8009,
        type="_googlecast._tcp.local.",
        properties={"md": "Chromecast Ultra", "fn": "Living Room TV"},
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_ZEROCONF},
        data=non_klipsch,
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_klipsch_device"


async def test_user_flow_already_configured_aborts(hass: HomeAssistant) -> None:
    """A duplicate device aborts cleanly with 'already_configured' — the abort must
    not be swallowed by the broad connection-error handler and shown as cannot_connect."""
    MockConfigEntry(domain=DOMAIN, unique_id="aabbccddeeff", data={CONF_HOST: "192.168.1.50"}).add_to_hass(hass)

    with patch("custom_components.klipsch_flexus.config_flow.KlipschAPI") as mock_cls:
        api = mock_cls.return_value
        api.get_status = AsyncMock(return_value=MOCK_STATUS)
        api.get_device_info = AsyncMock(return_value={"mac_address": "AA:BB:CC:DD:EE:FF"})
        api.get_data = AsyncMock(side_effect=ConnectionError)  # no primary MAC → eureka MAC
        api.close = AsyncMock()

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: MOCK_HOST})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def _user_flow_zero_eureka_mac(hass: HomeAssistant, primary_mac):
    """Run the user flow against a device whose eureka_info reports the zero MAC."""
    with (
        _patch_api(primary_mac) as mock_cls,
        patch("custom_components.klipsch_flexus.async_setup_entry", return_value=True),
    ):
        api = mock_cls.return_value
        api.get_status = AsyncMock(return_value=MOCK_STATUS)
        api.get_device_info = AsyncMock(return_value={"mac_address": "00:00:00:00:00:00", "name": "My Bar"})

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        return await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: MOCK_HOST})


async def test_user_flow_ignores_zero_mac(hass: HomeAssistant) -> None:
    """The all-zero MAC 2026 firmware reports must not become the unique_id (else
    every device would collide on '000000000000'); without a readable primary
    MAC the host is the fallback."""
    result = await _user_flow_zero_eureka_mac(hass, primary_mac=None)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == MOCK_HOST  # host fallback, not 000000000000
    assert result["title"] == "My Bar"


async def test_user_flow_zero_eureka_mac_uses_primary_mac(hass: HomeAssistant) -> None:
    """On 2026 firmware (zero eureka MAC) the readable primary MAC is the unique_id."""
    result = await _user_flow_zero_eureka_mac(hass, primary_mac=MOCK_PRIMARY_MAC)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == MOCK_MAC_ID


async def test_reconfigure_updates_host(hass: HomeAssistant) -> None:
    """Reconfigure to a reachable IP updates the entry's host."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="aabbccddeeff", data={CONF_HOST: "192.168.1.50"})
    entry.add_to_hass(hass)

    with (
        patch("custom_components.klipsch_flexus.config_flow.KlipschAPI") as mock_cls,
        patch("custom_components.klipsch_flexus.async_setup_entry", return_value=True),
        patch("custom_components.klipsch_flexus.async_unload_entry", return_value=True),
    ):
        api = mock_cls.return_value
        api.get_status = AsyncMock(return_value=MOCK_STATUS)
        api.get_device_info = AsyncMock(return_value={"mac_address": "AA:BB:CC:DD:EE:FF"})
        api.get_data = AsyncMock(side_effect=ConnectionError)  # no primary MAC → eureka MAC
        api.close = AsyncMock()

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
        )
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: "192.168.1.77"})
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == "192.168.1.77"


async def test_reconfigure_rejects_different_device(hass: HomeAssistant) -> None:
    """Pointing reconfigure at a different unit (different MAC) is refused."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="aabbccddeeff", data={CONF_HOST: "192.168.1.50"})
    entry.add_to_hass(hass)

    with patch("custom_components.klipsch_flexus.config_flow.KlipschAPI") as mock_cls:
        api = mock_cls.return_value
        api.get_status = AsyncMock(return_value=MOCK_STATUS)
        api.get_device_info = AsyncMock(return_value={"mac_address": "11:22:33:44:55:66"})  # other unit
        api.get_data = AsyncMock(side_effect=ConnectionError)  # no primary MAC → eureka MAC
        api.close = AsyncMock()

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
        )
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: "192.168.1.77"})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"
    assert entry.data[CONF_HOST] == "192.168.1.50"  # unchanged


async def _reconfigure(hass: HomeAssistant, entry: MockConfigEntry, host: str, primary_mac=MOCK_PRIMARY_MAC):
    """Run a reconfigure flow to ``host`` against a device with a zero eureka MAC."""
    with (
        _patch_api(primary_mac) as mock_cls,
        patch("custom_components.klipsch_flexus.async_setup_entry", return_value=True),
        patch("custom_components.klipsch_flexus.async_unload_entry", return_value=True),
    ):
        api = mock_cls.return_value
        api.get_status = AsyncMock(return_value=MOCK_STATUS)
        api.get_device_info = AsyncMock(return_value={"mac_address": "00:00:00:00:00:00"})
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
        )
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: host})
        await hass.async_block_till_done()
    return result


async def test_reconfigure_keeps_friendly_title_and_data(hass: HomeAssistant) -> None:
    """A friendly / user-set title survives a host change, and so does the rest
    of the entry data (the discovered model)."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCK_MAC_ID,
        title="Living Room",
        data={CONF_HOST: "192.168.1.50", CONF_MODEL: "Flexus Core 300"},
    )
    entry.add_to_hass(hass)

    result = await _reconfigure(hass, entry, "192.168.1.77")

    assert result["reason"] == "reconfigure_successful"
    assert entry.title == "Living Room"
    assert entry.data == {CONF_HOST: "192.168.1.77", CONF_MODEL: "Flexus Core 300"}


async def test_reconfigure_updates_auto_generated_title(hass: HomeAssistant) -> None:
    """The auto-generated 'Klipsch Flexus (<ip>)' title follows the new address."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=MOCK_MAC_ID, title="Klipsch Flexus (192.168.1.50)", data={CONF_HOST: "192.168.1.50"}
    )
    entry.add_to_hass(hass)

    result = await _reconfigure(hass, entry, "192.168.1.77")

    assert result["reason"] == "reconfigure_successful"
    assert entry.title == "Klipsch Flexus (192.168.1.77)"


async def test_reconfigure_checks_primary_mac(hass: HomeAssistant) -> None:
    """With eureka reporting the zero MAC, the primary MAC still tells units apart."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="aabbccddeeff", data={CONF_HOST: "192.168.1.50"})
    entry.add_to_hass(hass)

    result = await _reconfigure(hass, entry, "192.168.1.77")  # primary MAC 34:3D:… ≠ entry

    assert result["reason"] == "wrong_device"
    assert entry.data[CONF_HOST] == "192.168.1.50"


async def test_options_flow_mac_can_be_cleared(hass: HomeAssistant) -> None:
    """The stored MAC is only a suggestion; submitting without it removes it."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="aabbccddeeff",
        data={CONF_HOST: MOCK_HOST},
        options={CONF_SCAN_INTERVAL: 20, CONF_DEVICE_MAC: "AA:BB:CC:DD:EE:FF"},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    # Pre-filled with the stored MAC as a suggested value, not a default.
    mac_key = next(k for k in result["data_schema"].schema if k == CONF_DEVICE_MAC)
    assert mac_key.description == {"suggested_value": "AA:BB:CC:DD:EE:FF"}
    assert mac_key.default is vol.UNDEFINED

    # The frontend omits an emptied optional field → the MAC is cleared.
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_SCAN_INTERVAL: 20})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_SCAN_INTERVAL: 20, CONF_MONITOR_SPEAKERS: False, CONF_VOLUME_STEP: 2}
    assert CONF_DEVICE_MAC not in entry.options


async def test_options_flow_validates_mac(hass: HomeAssistant) -> None:
    """The options flow rejects a malformed MAC and normalizes a valid one."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="aabbccddeeff", data={CONF_HOST: MOCK_HOST})
    entry.add_to_hass(hass)

    # Invalid MAC → form re-shown with an error.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 15, CONF_DEVICE_MAC: "nope"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_DEVICE_MAC: "invalid_mac"}

    # Valid MAC (any separator/case) → normalized to AA:BB:CC:DD:EE:FF.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 20, CONF_DEVICE_MAC: "aa-bb-cc-dd-ee-ff"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_SCAN_INTERVAL: 20,
        CONF_DEVICE_MAC: "AA:BB:CC:DD:EE:FF",
        CONF_MONITOR_SPEAKERS: False,
        CONF_VOLUME_STEP: 2,
    }


async def test_options_flow_monitor_speakers(hass: HomeAssistant) -> None:
    """Speaker monitoring is off by default and can be turned on (and off again)."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="aabbccddeeff", data={CONF_HOST: MOCK_HOST})
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    key = next(k for k in result["data_schema"].schema if k == CONF_MONITOR_SPEAKERS)
    assert key.default() is False
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 15, CONF_MONITOR_SPEAKERS: True}
    )
    assert result["data"] == {CONF_SCAN_INTERVAL: 15, CONF_MONITOR_SPEAKERS: True, CONF_VOLUME_STEP: 2}


async def test_options_flow_volume_step(hass: HomeAssistant) -> None:
    """The volume step defaults to 2 (previous behaviour) and accepts 1..5 only."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="aabbccddeeff", data={CONF_HOST: MOCK_HOST})
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    key = next(k for k in result["data_schema"].schema if k == CONF_VOLUME_STEP)
    assert key.default() == 2
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 15, CONF_VOLUME_STEP: 1}
    )
    assert result["data"][CONF_VOLUME_STEP] == 1

    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(vol.Invalid):
        await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_SCAN_INTERVAL: 15, CONF_VOLUME_STEP: 0}
        )
