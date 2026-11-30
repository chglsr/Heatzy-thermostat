"""Interrupteur Boost du Heatzy Dual Thermostat."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import HeatzyChildEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Configurer l'interrupteur Boost."""
    thermostat = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HeatzyBoostSwitch(thermostat)])


class HeatzyBoostSwitch(HeatzyChildEntity, SwitchEntity):
    """Active / désactive le Boost (Confort forcé temporaire)."""

    _attr_translation_key = "boost"
    _attr_icon = "mdi:rocket-launch"

    def __init__(self, thermostat) -> None:
        super().__init__(thermostat)
        self._attr_unique_id = f"{thermostat.entry_id}_boost"

    @property
    def is_on(self) -> bool:
        return self._thermostat.boost_active

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._thermostat.async_start_boost()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._thermostat.async_stop_boost()
