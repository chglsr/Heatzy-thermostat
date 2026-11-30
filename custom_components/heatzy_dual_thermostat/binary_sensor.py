"""Capteurs binaires de diagnostic du Heatzy Dual Thermostat."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.components.climate import HVACAction
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import HeatzyChildEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Configurer les capteurs binaires de diagnostic."""
    thermostat = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            HeatzyHeatingBinarySensor(thermostat),
            HeatzyDesyncBinarySensor(thermostat),
        ]
    )


class HeatzyHeatingBinarySensor(HeatzyChildEntity, BinarySensorEntity):
    """Indique si le radiateur est en train de chauffer."""

    _attr_translation_key = "heating"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, thermostat) -> None:
        super().__init__(thermostat)
        self._attr_unique_id = f"{thermostat.entry_id}_heating"

    @property
    def is_on(self) -> bool:
        return self._thermostat.hvac_action == HVACAction.HEATING


class HeatzyDesyncBinarySensor(HeatzyChildEntity, BinarySensorEntity):
    """Indique si le Heatzy a été changé en dehors du thermostat."""

    _attr_translation_key = "desynchronized"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, thermostat) -> None:
        super().__init__(thermostat)
        self._attr_unique_id = f"{thermostat.entry_id}_desync"

    @property
    def is_on(self) -> bool:
        return self._thermostat.is_desynchronized
