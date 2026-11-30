"""Base des entités liées au thermostat Heatzy Dual Thermostat."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import SIGNAL_THERMOSTAT_UPDATE


class HeatzyChildEntity(Entity):
    """Entité enfant (diagnostic / contrôle) rattachée au thermostat.

    Elle lit l'état directement depuis l'entité climate partagée et se
    rafraîchit via un signal émis par celle-ci.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, thermostat) -> None:
        """Mémoriser le thermostat partagé."""
        self._thermostat = thermostat
        self._attr_device_info: DeviceInfo = thermostat.device_info

    async def async_added_to_hass(self) -> None:
        """S'abonner aux mises à jour du thermostat."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{SIGNAL_THERMOSTAT_UPDATE}_{self._thermostat.entry_id}",
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        """Rafraîchir l'entité quand le thermostat change."""
        self.async_write_ha_state()
