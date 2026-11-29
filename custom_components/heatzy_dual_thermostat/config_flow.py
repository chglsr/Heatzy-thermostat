"""Config & options flow pour Heatzy Dual Thermostat."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, selector

from .const import (
    ABSOLUTE_MAX_TEMP,
    ABSOLUTE_MIN_TEMP,
    CONF_ABSENCE_DELAY,
    CONF_BOOST_DURATION,
    CONF_COLD_TOLERANCE,
    CONF_COMFORT_HIGH,
    CONF_COMFORT_LOW,
    CONF_ECO_HIGH,
    CONF_ECO_LOW,
    CONF_HEATZY_ENTITY,
    CONF_HOT_TOLERANCE,
    CONF_HUMIDITY_SENSOR,
    CONF_MAP_BOOST,
    CONF_MAP_FROST,
    CONF_MAP_HEAT,
    CONF_MAP_IDLE,
    CONF_MAP_OFF,
    CONF_MAX_TEMP,
    CONF_MIN_CYCLE_DURATION,
    CONF_MIN_TEMP,
    CONF_NAME,
    CONF_PRESENCE_EXTERNAL,
    CONF_PRESENCE_HEATZY,
    CONF_SENSOR,
    CONF_SENSOR_OFFSET,
    CONF_SENSOR_TIMEOUT,
    CONF_WINDOW_ACTION,
    CONF_WINDOW_SENSOR,
    CONFIG_ENTRY_VERSION,
    DEFAULT_ABSENCE_DELAY,
    DEFAULT_BOOST_DURATION,
    DEFAULT_COLD_TOLERANCE,
    DEFAULT_COMFORT_HIGH,
    DEFAULT_COMFORT_LOW,
    DEFAULT_ECO_HIGH,
    DEFAULT_ECO_LOW,
    DEFAULT_HEATZY_PRESETS,
    DEFAULT_HOT_TOLERANCE,
    DEFAULT_MAP_BOOST,
    DEFAULT_MAP_FROST,
    DEFAULT_MAP_HEAT,
    DEFAULT_MAP_IDLE,
    DEFAULT_MAP_OFF,
    DEFAULT_MAX_TEMP,
    DEFAULT_MIN_CYCLE_DURATION,
    DEFAULT_MIN_TEMP,
    DEFAULT_NAME,
    DEFAULT_SENSOR_OFFSET,
    DEFAULT_SENSOR_TIMEOUT,
    DEFAULT_WINDOW_ACTION,
    DOMAIN,
    HEATZY_OFF_HVAC,
    MAX_TOLERANCE,
    MIN_TOLERANCE,
    TARGET_TEMP_STEP,
    WINDOW_ACTIONS,
)


# ---------------------------------------------------------------------------
# Constructeurs de sélecteurs
# ---------------------------------------------------------------------------
def _temp_number(
    min_value: float = ABSOLUTE_MIN_TEMP, max_value: float = ABSOLUTE_MAX_TEMP
) -> selector.NumberSelector:
    """Sélecteur de température en °C."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=min_value,
            max=max_value,
            step=TARGET_TEMP_STEP,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="°C",
        )
    )


def _tolerance_number() -> selector.NumberSelector:
    """Sélecteur de tolérance (hystérésis) de 0,1 à 2 °C."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=MIN_TOLERANCE,
            max=MAX_TOLERANCE,
            step=0.1,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="°C",
        )
    )


def _minutes_number(min_value: int = 0, max_value: int = 240) -> selector.NumberSelector:
    """Sélecteur de durée en minutes."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=min_value,
            max=max_value,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="min",
        )
    )


def _offset_number() -> selector.NumberSelector:
    """Sélecteur d'offset de calibration de la sonde."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=-5.0,
            max=5.0,
            step=0.1,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="°C",
        )
    )


def _entities_schema() -> vol.Schema:
    """Schéma de l'étape 1 : entités liées."""
    return vol.Schema(
        {
            vol.Required(CONF_NAME): selector.TextSelector(),
            vol.Required(CONF_HEATZY_ENTITY): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="climate")
            ),
            vol.Required(CONF_SENSOR): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="sensor", device_class="temperature"
                )
            ),
            vol.Optional(CONF_HUMIDITY_SENSOR): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="sensor", device_class="humidity"
                )
            ),
            vol.Optional(CONF_PRESENCE_HEATZY): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="binary_sensor")
            ),
            vol.Optional(CONF_PRESENCE_EXTERNAL): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="binary_sensor")
            ),
            vol.Optional(CONF_WINDOW_SENSOR): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="binary_sensor")
            ),
        }
    )


def _settings_schema() -> vol.Schema:
    """Schéma de l'étape 2 : réglages et plages de température (Confort/Éco)."""
    return vol.Schema(
        {
            vol.Required(CONF_COLD_TOLERANCE): _tolerance_number(),
            vol.Required(CONF_HOT_TOLERANCE): _tolerance_number(),
            vol.Required(CONF_MIN_CYCLE_DURATION): _minutes_number(0, 120),
            vol.Required(CONF_ABSENCE_DELAY): _minutes_number(0, 240),
            vol.Required(CONF_SENSOR_TIMEOUT): _minutes_number(1, 240),
            vol.Required(CONF_BOOST_DURATION): _minutes_number(1, 240),
            vol.Required(CONF_WINDOW_ACTION): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(WINDOW_ACTIONS),
                    translation_key="window_action",
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(CONF_MIN_TEMP): _temp_number(),
            vol.Required(CONF_MAX_TEMP): _temp_number(),
            vol.Required(CONF_SENSOR_OFFSET): _offset_number(),
            vol.Required(CONF_COMFORT_LOW): _temp_number(),
            vol.Required(CONF_COMFORT_HIGH): _temp_number(),
            vol.Required(CONF_ECO_LOW): _temp_number(),
            vol.Required(CONF_ECO_HIGH): _temp_number(),
        }
    )


def _heatzy_preset_options(
    hass: HomeAssistant, entity_id: str | None, *, include_off: bool = False
) -> list[selector.SelectOptionDict]:
    """Lit les preset_modes réels du Heatzy (sinon valeurs par défaut)."""
    presets: list[str] = []
    if entity_id and (state := hass.states.get(entity_id)) is not None:
        modes = state.attributes.get("preset_modes")
        if modes:
            presets = [str(mode) for mode in modes]
    if not presets:
        presets = list(DEFAULT_HEATZY_PRESETS)

    options = [
        selector.SelectOptionDict(value=preset, label=preset) for preset in presets
    ]
    if include_off:
        options.append(
            selector.SelectOptionDict(
                value=HEATZY_OFF_HVAC, label="Éteindre (hvac_mode: off)"
            )
        )
    return options


def _mapping_schema(hass: HomeAssistant, entity_id: str | None) -> vol.Schema:
    """Schéma de l'étape 3 : correspondance ordres fil pilote -> presets Heatzy."""
    preset_options = _heatzy_preset_options(hass, entity_id)
    off_options = _heatzy_preset_options(hass, entity_id, include_off=True)

    def _select(options: list[selector.SelectOptionDict]) -> selector.SelectSelector:
        return selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=options,
                mode=selector.SelectSelectorMode.DROPDOWN,
                custom_value=True,
            )
        )

    return vol.Schema(
        {
            vol.Required(CONF_MAP_HEAT): _select(preset_options),
            vol.Required(CONF_MAP_IDLE): _select(preset_options),
            vol.Required(CONF_MAP_FROST): _select(preset_options),
            vol.Required(CONF_MAP_BOOST): _select(preset_options),
            vol.Required(CONF_MAP_OFF): _select(off_options),
        }
    )


# ---------------------------------------------------------------------------
# Valeurs par défaut
# ---------------------------------------------------------------------------
def _settings_defaults() -> dict[str, Any]:
    return {
        CONF_COLD_TOLERANCE: DEFAULT_COLD_TOLERANCE,
        CONF_HOT_TOLERANCE: DEFAULT_HOT_TOLERANCE,
        CONF_MIN_CYCLE_DURATION: DEFAULT_MIN_CYCLE_DURATION,
        CONF_ABSENCE_DELAY: DEFAULT_ABSENCE_DELAY,
        CONF_SENSOR_TIMEOUT: DEFAULT_SENSOR_TIMEOUT,
        CONF_BOOST_DURATION: DEFAULT_BOOST_DURATION,
        CONF_WINDOW_ACTION: DEFAULT_WINDOW_ACTION,
        CONF_MIN_TEMP: DEFAULT_MIN_TEMP,
        CONF_MAX_TEMP: DEFAULT_MAX_TEMP,
        CONF_SENSOR_OFFSET: DEFAULT_SENSOR_OFFSET,
        CONF_COMFORT_LOW: DEFAULT_COMFORT_LOW,
        CONF_COMFORT_HIGH: DEFAULT_COMFORT_HIGH,
        CONF_ECO_LOW: DEFAULT_ECO_LOW,
        CONF_ECO_HIGH: DEFAULT_ECO_HIGH,
    }


def _mapping_defaults() -> dict[str, Any]:
    return {
        CONF_MAP_HEAT: DEFAULT_MAP_HEAT,
        CONF_MAP_IDLE: DEFAULT_MAP_IDLE,
        CONF_MAP_FROST: DEFAULT_MAP_FROST,
        CONF_MAP_BOOST: DEFAULT_MAP_BOOST,
        CONF_MAP_OFF: DEFAULT_MAP_OFF,
    }


def _validate_entities(
    hass: HomeAssistant, data: Mapping[str, Any]
) -> dict[str, str]:
    """Garde-fous sur les entités choisies."""
    errors: dict[str, str] = {}
    registry = er.async_get(hass)

    heatzy = data.get(CONF_HEATZY_ENTITY)
    # Empêcher de lier le thermostat à une entité de CETTE intégration (boucle).
    if heatzy and (entry := registry.async_get(heatzy)) is not None:
        if entry.platform == DOMAIN:
            errors[CONF_HEATZY_ENTITY] = "loop"

    # La sonde ne doit pas être le radiateur lui-même.
    if heatzy and data.get(CONF_SENSOR) == heatzy:
        errors[CONF_SENSOR] = "same_entity"

    return errors


def _validate_settings(data: Mapping[str, Any]) -> dict[str, str]:
    """Garde-fous sur les réglages numériques."""
    errors: dict[str, str] = {}
    if float(data[CONF_MIN_TEMP]) >= float(data[CONF_MAX_TEMP]):
        errors[CONF_MAX_TEMP] = "min_max"
    return errors


# ---------------------------------------------------------------------------
# Config flow
# ---------------------------------------------------------------------------
class HeatzyDualThermostatConfigFlow(ConfigFlow, domain=DOMAIN):
    """Gère le flux de configuration (création & reconfiguration)."""

    VERSION = CONFIG_ENTRY_VERSION

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Retourne le flux d'options."""
        return HeatzyDualThermostatOptionsFlow()

    # --- Étape 1 : entités -------------------------------------------------
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Première étape : choix des entités."""
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = _validate_entities(self.hass, user_input)
            if not errors:
                self._data.update(user_input)
                return await self.async_step_settings()

        suggested = {CONF_NAME: DEFAULT_NAME, **self._data}
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                _entities_schema(), suggested
            ),
            errors=errors,
        )

    # --- Étape 1 (reconfiguration) ----------------------------------------
    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reconfiguration : repart de l'entrée existante."""
        entry = self._get_reconfigure_entry()
        if not self._data:
            self._data = {**entry.data, **entry.options}
        return await self.async_step_user(user_input)

    # --- Étape 2 : réglages ------------------------------------------------
    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Deuxième étape : réglages et plages de température."""
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = _validate_settings(user_input)
            if not errors:
                self._data.update(user_input)
                return await self.async_step_mapping()

        suggested = {**_settings_defaults(), **self._data}
        if user_input is not None:
            suggested = {**suggested, **user_input}
        return self.async_show_form(
            step_id="settings",
            data_schema=self.add_suggested_values_to_schema(
                _settings_schema(), suggested
            ),
            errors=errors,
        )

    # --- Étape 3 : mapping Heatzy -----------------------------------------
    async def async_step_mapping(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Troisième étape : correspondance ordres -> presets Heatzy."""
        if user_input is not None:
            self._data.update(user_input)
            return self._finish()

        suggested = {**_mapping_defaults(), **self._data}
        return self.async_show_form(
            step_id="mapping",
            data_schema=self.add_suggested_values_to_schema(
                _mapping_schema(self.hass, self._data.get(CONF_HEATZY_ENTITY)),
                suggested,
            ),
        )

    def _finish(self) -> ConfigFlowResult:
        """Crée ou met à jour l'entrée de configuration."""
        if self.source == "reconfigure":
            entry = self._get_reconfigure_entry()
            return self.async_update_reload_and_abort(
                entry,
                title=self._data[CONF_NAME],
                data=self._data,
            )

        return self.async_create_entry(
            title=self._data[CONF_NAME], data=self._data
        )


# ---------------------------------------------------------------------------
# Options flow
# ---------------------------------------------------------------------------
class HeatzyDualThermostatOptionsFlow(OptionsFlow):
    """Permet de modifier les réglages et le mapping après création."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Étape 1 des options : réglages."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            errors = _validate_settings(user_input)
            if not errors:
                self._data.update(user_input)
                return await self.async_step_mapping()

        suggested = {**_settings_defaults(), **current, **self._data}
        if user_input is not None:
            suggested = {**suggested, **user_input}
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _settings_schema(), suggested
            ),
            errors=errors,
        )

    async def async_step_mapping(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Étape 2 des options : mapping Heatzy."""
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            self._data.update(user_input)
            return self.async_create_entry(title="", data=self._data)

        suggested = {**_mapping_defaults(), **current, **self._data}
        return self.async_show_form(
            step_id="mapping",
            data_schema=self.add_suggested_values_to_schema(
                _mapping_schema(self.hass, current.get(CONF_HEATZY_ENTITY)),
                suggested,
            ),
        )
