"""Réglage de la durée du Boost du Heatzy Dual Thermostat."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MAX_BOOST_DURATION, MIN_BOOST_DURATION
from .entity import HeatzyChildEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Configurer le réglage de durée du Boost."""
    thermostat = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HeatzyBoostDurationNumber(thermostat)])


class HeatzyBoostDurationNumber(HeatzyChildEntity, NumberEntity):
    """Durée du Boost, réglable à la volée."""

    _attr_translation_key = "boost_duration"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:timer-outline"
    _attr_native_min_value = MIN_BOOST_DURATION
    _attr_native_max_value = MAX_BOOST_DURATION
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    def __init__(self, thermostat) -> None:
        super().__init__(thermostat)
        self._attr_unique_id = f"{thermostat.entry_id}_boost_duration"

    @property
    def native_value(self) -> float:
        return self._thermostat.boost_duration_minutes

    async def async_set_native_value(self, value: float) -> None:
        self._thermostat.set_boost_duration_minutes(value)
        self.async_write_ha_state()
