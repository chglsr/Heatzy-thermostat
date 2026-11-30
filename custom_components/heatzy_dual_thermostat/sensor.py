"""Capteurs de diagnostic du Heatzy Dual Thermostat."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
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
    """Configurer les capteurs de diagnostic."""
    thermostat = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            HeatzyOrderSensor(thermostat),
            HeatzyActualPresetSensor(thermostat),
        ]
    )


class HeatzyOrderSensor(HeatzyChildEntity, SensorEntity):
    """Dernier ordre fil pilote envoyé au Heatzy."""

    _attr_translation_key = "heatzy_order"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:radiator"

    def __init__(self, thermostat) -> None:
        super().__init__(thermostat)
        self._attr_unique_id = f"{thermostat.entry_id}_order"

    @property
    def native_value(self) -> str | None:
        return self._thermostat.last_order


class HeatzyActualPresetSensor(HeatzyChildEntity, SensorEntity):
    """Préréglage réellement affiché par le Heatzy."""

    _attr_translation_key = "heatzy_actual_preset"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:thermostat"

    def __init__(self, thermostat) -> None:
        super().__init__(thermostat)
        self._attr_unique_id = f"{thermostat.entry_id}_actual_preset"

    @property
    def native_value(self) -> str | None:
        return self._thermostat.heatzy_actual_preset
