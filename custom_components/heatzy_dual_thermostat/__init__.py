"""Intégration Heatzy Dual Thermostat.

Thermostat intelligent à double consigne (plage basse / haute) compatible
Apple HomeKit, qui pilote un radiateur fil pilote Heatzy via ses preset_modes
en comparant une sonde de température externe à la plage de consigne.
"""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONFIG_ENTRY_VERSION, DOMAIN, PLATFORMS

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Configurer une entrée Heatzy Dual Thermostat."""
    hass.data.setdefault(DOMAIN, {})

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Recharger l'intégration lorsque les options changent.
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Décharger une entrée."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Recharger l'entrée après modification des options."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrer une ancienne entrée de configuration vers la version courante."""
    _LOGGER.debug(
        "Migration de l'entrée %s depuis la version %s", entry.entry_id, entry.version
    )

    if entry.version > CONFIG_ENTRY_VERSION:
        # Entrée créée par une version plus récente : on ne sait pas la gérer.
        return False

    # Aucune migration réelle à effectuer pour l'instant (version 1).
    # Les futures montées de version viendront s'ajouter ici.
    return True
