"""Entité climate du Heatzy Dual Thermostat."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.climate import (
    ATTR_TARGET_TEMP_HIGH,
    ATTR_TARGET_TEMP_LOW,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_TEMPERATURE,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfTemperature,
)
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
)
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import (
    ANTI_FREEZE_THRESHOLD,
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
    DEFAULT_MIN_CYCLE_DURATION,
    DEFAULT_MIN_TEMP,
    DEFAULT_MAX_TEMP,
    DEFAULT_SENSOR_OFFSET,
    DEFAULT_SENSOR_TIMEOUT,
    DEFAULT_WINDOW_ACTION,
    DOMAIN,
    FROST_HIGH,
    FROST_LOW,
    HEATZY_OFF_HVAC,
    HVAC_MODES,
    ISSUE_HEATZY_UNAVAILABLE,
    ORDER_BOOST,
    ORDER_FROST,
    ORDER_HEAT,
    ORDER_IDLE,
    ORDER_OFF,
    ORDER_TO_ROLE,
    ROLE_BOOST,
    ROLE_COMFORT,
    ROLE_ECO,
    ROLE_FROST,
    SIGNAL_THERMOSTAT_UPDATE,
    TARGET_TEMP_STEP,
    WINDOW_ACTION_TO_ORDER,
    classify_preset,
)

_LOGGER = logging.getLogger(__name__)

CLIMATE_DOMAIN = "climate"
SERVICE_SET_PRESET_MODE = "set_preset_mode"
SERVICE_TURN_ON = "turn_on"
SERVICE_TURN_OFF = "turn_off"
ATTR_PRESET_MODE = "preset_mode"
ATTR_ENTITY_ID = "entity_id"

DEFAULT_MAP = {
    ORDER_HEAT: DEFAULT_MAP_HEAT,
    ORDER_IDLE: DEFAULT_MAP_IDLE,
    ORDER_FROST: DEFAULT_MAP_FROST,
    ORDER_OFF: DEFAULT_MAP_OFF,
    ORDER_BOOST: DEFAULT_MAP_BOOST,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Configurer l'entité climate à partir de l'entrée de configuration."""
    thermostat = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([thermostat])


class HeatzyDualThermostat(ClimateEntity, RestoreEntity):
    """Thermostat double consigne pilotant un radiateur fil pilote Heatzy."""

    _attr_should_poll = False
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = TARGET_TEMP_STEP
    _attr_hvac_modes = HVAC_MODES
    _attr_translation_key = "heatzy_dual_thermostat"
    # On gère explicitement TURN_ON / TURN_OFF : désactive l'ancien comportement.
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialiser le thermostat."""
        self.hass = hass
        self._entry = entry
        cfg = {**entry.data, **entry.options}
        self._cfg = cfg

        self._attr_name = cfg.get(CONF_NAME)
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=cfg.get(CONF_NAME),
            manufacturer="Heatzy Dual Thermostat",
            model="Fil pilote double consigne",
        )
        self._attr_supported_features = (
            ClimateEntityFeature.TARGET_TEMPERATURE
            | ClimateEntityFeature.TARGET_TEMPERATURE_RANGE
            | ClimateEntityFeature.PRESET_MODE
            | ClimateEntityFeature.TURN_ON
            | ClimateEntityFeature.TURN_OFF
        )

        # --- Entités liées ---
        self._heatzy_entity: str = cfg[CONF_HEATZY_ENTITY]
        self._sensor_entity: str = cfg[CONF_SENSOR]
        self._humidity_entity: str | None = cfg.get(CONF_HUMIDITY_SENSOR)
        self._window_entity: str | None = cfg.get(CONF_WINDOW_SENSOR)
        self._presence_entities: list[str] = [
            ent
            for ent in (
                cfg.get(CONF_PRESENCE_HEATZY),
                cfg.get(CONF_PRESENCE_EXTERNAL),
            )
            if ent
        ]

        # --- Réglages ---
        self._cold_tol: float = float(cfg.get(CONF_COLD_TOLERANCE, DEFAULT_COLD_TOLERANCE))
        self._hot_tol: float = float(cfg.get(CONF_HOT_TOLERANCE, DEFAULT_HOT_TOLERANCE))
        self._min_cycle_s: float = (
            float(cfg.get(CONF_MIN_CYCLE_DURATION, DEFAULT_MIN_CYCLE_DURATION)) * 60
        )
        self._absence_delay_s: float = (
            float(cfg.get(CONF_ABSENCE_DELAY, DEFAULT_ABSENCE_DELAY)) * 60
        )
        self._sensor_timeout_s: float = (
            float(cfg.get(CONF_SENSOR_TIMEOUT, DEFAULT_SENSOR_TIMEOUT)) * 60
        )
        self._boost_duration_s: float = (
            float(cfg.get(CONF_BOOST_DURATION, DEFAULT_BOOST_DURATION)) * 60
        )
        self._window_action: str = cfg.get(CONF_WINDOW_ACTION, DEFAULT_WINDOW_ACTION)
        self._min_temp_cfg: float = float(cfg.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP))
        self._max_temp_cfg: float = float(cfg.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
        self._offset: float = float(cfg.get(CONF_SENSOR_OFFSET, DEFAULT_SENSOR_OFFSET))

        # --- Plages de température par rôle ---
        self._comfort_range: tuple[float, float] = (
            float(cfg.get(CONF_COMFORT_LOW, DEFAULT_COMFORT_LOW)),
            float(cfg.get(CONF_COMFORT_HIGH, DEFAULT_COMFORT_HIGH)),
        )
        self._eco_range: tuple[float, float] = (
            float(cfg.get(CONF_ECO_LOW, DEFAULT_ECO_LOW)),
            float(cfg.get(CONF_ECO_HIGH, DEFAULT_ECO_HIGH)),
        )

        # --- Mapping ordres -> presets Heatzy ---
        self._map: dict[str, str] = {
            ORDER_HEAT: cfg.get(CONF_MAP_HEAT, DEFAULT_MAP_HEAT),
            ORDER_IDLE: cfg.get(CONF_MAP_IDLE, DEFAULT_MAP_IDLE),
            ORDER_FROST: cfg.get(CONF_MAP_FROST, DEFAULT_MAP_FROST),
            ORDER_OFF: cfg.get(CONF_MAP_OFF, DEFAULT_MAP_OFF),
            ORDER_BOOST: cfg.get(CONF_MAP_BOOST, DEFAULT_MAP_BOOST),
        }

        # --- État interne ---
        self._hvac_mode: HVACMode = HVACMode.OFF
        self._preset_mode: str = ""
        self._role: str = ROLE_COMFORT
        self._target_low: float = self._comfort_range[0]
        self._target_high: float = self._comfort_range[1]
        # Consigne unique du mode Chauffage (Heat).
        self._target_heat: float = self._comfort_range[0]

        self._cur_temp_raw: float | None = None
        self._cur_humidity: float | None = None
        self._presence_effective: bool | None = None
        self._window_open: bool = False
        self._sensor_available: bool = True

        self._last_order: str | None = None
        self._last_command_time: datetime | None = None
        self._heatzy_actual: str | None = None
        self._desync: bool = False

        self._boost_active: bool = False
        self._boost_until: datetime | None = None
        self._prev_preset_before_boost: str = ""
        self._prev_role_before_boost: str = ROLE_COMFORT

        # Timers
        self._sensor_loss_unsub = None
        self._absence_unsub = None
        self._boost_unsub = None
        self._recheck_unsub = None

    # ------------------------------------------------------------------ #
    # Préréglages (copiés dynamiquement du Heatzy lié)
    # ------------------------------------------------------------------ #
    @property
    def preset_modes(self) -> list[str]:
        """Liste des préréglages, reprise de l'entité Heatzy liée."""
        state = self.hass.states.get(self._heatzy_entity)
        if state is not None:
            modes = state.attributes.get("preset_modes")
            if modes:
                return [str(mode) for mode in modes]
        return list(DEFAULT_HEATZY_PRESETS)

    def _pick_default_preset(self) -> str:
        """Choisit un préréglage de confort par défaut dans la liste du Heatzy."""
        modes = self.preset_modes
        for mode in modes:
            if classify_preset(mode) == ROLE_COMFORT:
                return mode
        return modes[0] if modes else "comfort"

    # ------------------------------------------------------------------ #
    # Propriétés
    # ------------------------------------------------------------------ #
    @property
    def current_temperature(self) -> float | None:
        """Température actuelle (sonde externe + offset de calibration)."""
        if self._cur_temp_raw is None:
            return None
        return round(self._cur_temp_raw + self._offset, 1)

    @property
    def current_humidity(self) -> float | None:
        """Humidité actuelle si un capteur est configuré."""
        return self._cur_humidity

    @property
    def hvac_mode(self) -> HVACMode:
        """Mode CVC courant (OFF, AUTO ou HEAT)."""
        return self._hvac_mode

    @property
    def hvac_action(self) -> HVACAction:
        """Action CVC réelle, déduite de l'état RÉEL du Heatzy.

        Ainsi un changement fait depuis une autre app se reflète sur la carte.
        """
        if self._hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        actual = self._heatzy_actual
        if actual == HVACMode.OFF:
            return HVACAction.OFF
        if actual is None:
            # Heatzy indisponible : on se rabat sur le dernier ordre connu.
            if self._last_order in (ORDER_HEAT, ORDER_BOOST):
                return HVACAction.HEATING
            return HVACAction.IDLE
        # Le Heatzy est sur un preset : chauffe si c'est un ordre Jour/Boost.
        if classify_preset(str(actual)) in (ROLE_COMFORT, ROLE_BOOST):
            return HVACAction.HEATING
        return HVACAction.IDLE

    @property
    def preset_mode(self) -> str | None:
        """Préréglage courant (nom repris du Heatzy)."""
        return self._preset_mode or None

    @property
    def target_temperature(self) -> float | None:
        """Consigne unique (utilisée uniquement en mode Chauffage)."""
        if self._hvac_mode == HVACMode.HEAT:
            return self._target_heat
        return None

    @property
    def target_temperature_low(self) -> float | None:
        """Borne basse de consigne (mode Auto)."""
        if self._hvac_mode == HVACMode.HEAT:
            return None
        return self._target_low

    @property
    def target_temperature_high(self) -> float | None:
        """Borne haute de consigne (mode Auto)."""
        if self._hvac_mode == HVACMode.HEAT:
            return None
        return self._target_high

    @property
    def min_temp(self) -> float:
        """Borne minimale réglable des curseurs."""
        return self._min_temp_cfg

    @property
    def max_temp(self) -> float:
        """Borne maximale réglable des curseurs."""
        return self._max_temp_cfg

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Attributs supplémentaires (retour d'information / diagnostic)."""
        target = (
            self._resolve_target(self._last_order)
            if self._last_order is not None
            else None
        )
        return {
            "heatzy_entity_id": self._heatzy_entity,
            "role": self._role,
            "heatzy_order": self._last_order,
            "heatzy_target_preset": target,
            "heatzy_actual_preset": self._heatzy_actual,
            "desynchronized": self._desync,
            "presence": self._presence_effective,
            "window_open": self._window_open,
            "temperature_sensor_available": self._sensor_available,
            "boost_active": self._boost_active,
            "boost_until": (
                self._boost_until.isoformat() if self._boost_until else None
            ),
        }

    # ------------------------------------------------------------------ #
    # Accesseurs publics (pour les entités de diagnostic / Boost)
    # ------------------------------------------------------------------ #
    @property
    def entry_id(self) -> str:
        """Identifiant de l'entrée de configuration."""
        return self._entry.entry_id

    @property
    def device_info(self) -> DeviceInfo:
        """Appareil partagé par toutes les entités de l'intégration."""
        return self._attr_device_info

    @property
    def is_desynchronized(self) -> bool:
        """Vrai si le Heatzy a été changé en dehors du thermostat."""
        return self._desync

    @property
    def last_order(self) -> str | None:
        """Dernier ordre fil pilote envoyé (off/frost/heat/idle/boost)."""
        return self._last_order

    @property
    def heatzy_actual_preset(self) -> str | None:
        """Preset réellement affiché par le Heatzy."""
        return self._heatzy_actual

    @property
    def boost_active(self) -> bool:
        """Vrai si un Boost est en cours."""
        return self._boost_active

    @property
    def boost_duration_minutes(self) -> float:
        """Durée du Boost configurée, en minutes."""
        return round(self._boost_duration_s / 60)

    def set_boost_duration_minutes(self, minutes: float) -> None:
        """Modifier la durée du Boost (minutes)."""
        self._boost_duration_s = float(minutes) * 60

    async def async_start_boost(self) -> None:
        """Démarrer le Boost (depuis le switch dédié)."""
        preset = next(
            (p for p in self.preset_modes if classify_preset(p) == ROLE_BOOST),
            "boost",
        )
        self._start_boost(preset)
        await self._async_control(force=True)

    async def async_stop_boost(self) -> None:
        """Arrêter le Boost et revenir au préréglage précédent."""
        if not self._boost_active:
            return
        self._cancel_boost()
        self._preset_mode = self._prev_preset_before_boost or self._pick_default_preset()
        self._role = self._prev_role_before_boost or classify_preset(self._preset_mode)
        self._apply_role_range(self._role)
        await self._async_control(force=True)

    @callback
    def _async_write_state(self) -> None:
        """Écrire l'état et prévenir les entités de diagnostic."""
        self.async_write_ha_state()
        async_dispatcher_send(
            self.hass, f"{SIGNAL_THERMOSTAT_UPDATE}_{self._entry.entry_id}"
        )

    def _update_unavailable_issue(self, unavailable: bool) -> None:
        """Crée ou supprime l'alerte Repair « Heatzy indisponible »."""
        issue_id = f"{ISSUE_HEATZY_UNAVAILABLE}_{self._entry.entry_id}"
        if unavailable:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_HEATZY_UNAVAILABLE,
                translation_placeholders={
                    "name": str(self._attr_name),
                    "entity": self._heatzy_entity,
                },
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    # ------------------------------------------------------------------ #
    # Cycle de vie
    # ------------------------------------------------------------------ #
    async def async_added_to_hass(self) -> None:
        """Restaurer l'état et mettre en place les écoutes."""
        await super().async_added_to_hass()

        restored_temps = False
        if (last := await self.async_get_last_state()) is not None:
            state_str = last.state
            # Migration v1.0.x : l'ancien mode "heat_cool" devient "auto".
            if state_str == HVACMode.HEAT_COOL:
                state_str = HVACMode.AUTO
            try:
                if state_str in (HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT):
                    self._hvac_mode = HVACMode(state_str)
            except ValueError:
                pass
            preset = last.attributes.get("preset_mode")
            if preset:
                self._preset_mode = str(preset)
                self._role = classify_preset(self._preset_mode)
            low = last.attributes.get("target_temp_low")
            high = last.attributes.get("target_temp_high")
            if low is not None and high is not None:
                try:
                    self._target_low = float(low)
                    self._target_high = float(high)
                    restored_temps = True
                except (TypeError, ValueError):
                    restored_temps = False
            single = last.attributes.get("temperature")
            if single is not None:
                try:
                    self._target_heat = float(single)
                except (TypeError, ValueError):
                    pass

        # Préréglage valide ? (sinon on reprend un confort par défaut)
        if (
            not self._preset_mode
            or self._preset_mode not in self.preset_modes
            or self._role == ROLE_BOOST
        ):
            self._preset_mode = self._pick_default_preset()
            self._role = classify_preset(self._preset_mode)
            restored_temps = False

        if not restored_temps:
            self._apply_role_range(self._role)

        # Lecture des états initiaux.
        self._update_temp(self.hass.states.get(self._sensor_entity))
        if self._humidity_entity:
            self._update_humidity(self.hass.states.get(self._humidity_entity))
        self._presence_effective = self._compute_presence()
        self._update_window(
            self.hass.states.get(self._window_entity) if self._window_entity else None
        )
        self._update_heatzy(self.hass.states.get(self._heatzy_entity))

        # Écoutes des changements d'état.
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self._sensor_entity], self._async_sensor_changed
            )
        )
        if self._humidity_entity:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass,
                    [self._humidity_entity],
                    self._async_humidity_changed,
                )
            )
        if self._presence_entities:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass,
                    self._presence_entities,
                    self._async_presence_changed,
                )
            )
        if self._window_entity:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [self._window_entity], self._async_window_changed
                )
            )
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self._heatzy_entity], self._async_heatzy_changed
            )
        )
        self.async_on_remove(self._cancel_all_timers)

        # Application initiale.
        await self._async_control(force=True)

    # ------------------------------------------------------------------ #
    # Commandes utilisateur
    # ------------------------------------------------------------------ #
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Changer le mode CVC (OFF / AUTO / HEAT)."""
        if hvac_mode not in HVAC_MODES:
            _LOGGER.warning("Mode CVC non supporté : %s", hvac_mode)
            return
        self._hvac_mode = hvac_mode
        if hvac_mode == HVACMode.OFF:
            self._cancel_boost()
        await self._async_control(force=True)

    async def async_turn_on(self) -> None:
        """Allumer (passe en AUTO)."""
        await self.async_set_hvac_mode(HVACMode.AUTO)

    async def async_turn_off(self) -> None:
        """Éteindre."""
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Changer de préréglage (repris du Heatzy ; met à jour les consignes)."""
        if preset_mode not in self.preset_modes:
            _LOGGER.warning("Préréglage inconnu : %s", preset_mode)
            return

        # Choisir un préréglage rallume le thermostat s'il était éteint.
        if self._hvac_mode == HVACMode.OFF:
            self._hvac_mode = HVACMode.AUTO

        role = classify_preset(preset_mode)
        if role == ROLE_BOOST:
            self._start_boost(preset_mode)
        else:
            self._cancel_boost()
            self._preset_mode = preset_mode
            self._role = role
            self._apply_role_range(role)

        await self._async_control(force=True)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Modifier la consigne (plage en Auto, consigne unique en Chauffage)."""
        low = kwargs.get(ATTR_TARGET_TEMP_LOW)
        high = kwargs.get(ATTR_TARGET_TEMP_HIGH)
        single = kwargs.get(ATTR_TEMPERATURE)
        if low is not None:
            self._target_low = float(low)
        if high is not None:
            self._target_high = float(high)
        if single is not None:
            self._target_heat = float(single)
        # Un réglage manuel conserve le préréglage affiché.
        await self._async_control(force=True)

    # ------------------------------------------------------------------ #
    # Gestion du Boost
    # ------------------------------------------------------------------ #
    def _start_boost(self, preset_mode: str) -> None:
        """Démarrer le Boost (Confort forcé temporaire)."""
        self._cancel_boost()
        if self._role != ROLE_BOOST:
            self._prev_preset_before_boost = self._preset_mode
            self._prev_role_before_boost = self._role
        self._preset_mode = preset_mode
        self._role = ROLE_BOOST
        if self._hvac_mode == HVACMode.OFF:
            self._hvac_mode = HVACMode.AUTO
        self._apply_role_range(ROLE_COMFORT)
        self._boost_active = True
        self._boost_until = dt_util.utcnow() + timedelta(seconds=self._boost_duration_s)
        self._boost_unsub = async_call_later(
            self.hass, self._boost_duration_s, self._async_boost_finished
        )

    async def _async_boost_finished(self, _now: datetime) -> None:
        """Fin du Boost : retour au préréglage précédent."""
        self._boost_unsub = None
        self._boost_active = False
        self._boost_until = None
        self._preset_mode = self._prev_preset_before_boost or self._pick_default_preset()
        self._role = self._prev_role_before_boost or classify_preset(self._preset_mode)
        self._apply_role_range(self._role)
        await self._async_control(force=True)

    def _cancel_boost(self) -> None:
        """Annuler un Boost en cours."""
        if self._boost_unsub is not None:
            self._boost_unsub()
            self._boost_unsub = None
        self._boost_active = False
        self._boost_until = None

    # ------------------------------------------------------------------ #
    # Écoutes d'état
    # ------------------------------------------------------------------ #
    async def _async_sensor_changed(self, event: Event) -> None:
        """Changement de la sonde de température."""
        self._update_temp(event.data.get("new_state"))
        await self._async_control()

    async def _async_humidity_changed(self, event: Event) -> None:
        """Changement du capteur d'humidité."""
        self._update_humidity(event.data.get("new_state"))
        self._async_write_state()

    async def _async_presence_changed(self, event: Event) -> None:
        """Changement d'un capteur de présence."""
        raw = self._compute_presence()

        if raw is True or raw is None:
            # Présence (ou logique désactivée) : effet immédiat.
            self._cancel_absence_timer()
            self._presence_effective = raw
            await self._async_control()
            return

        # Absence détectée : on applique la temporisation avant de basculer.
        if self._presence_effective is False:
            await self._async_control()
            return
        if self._absence_delay_s <= 0:
            self._presence_effective = False
            await self._async_control()
            return
        if self._absence_unsub is None:
            self._absence_unsub = async_call_later(
                self.hass, self._absence_delay_s, self._async_absence_confirmed
            )

    async def _async_absence_confirmed(self, _now: datetime) -> None:
        """L'absence est confirmée après la temporisation."""
        self._absence_unsub = None
        if self._compute_presence() is False:
            self._presence_effective = False
            await self._async_control()

    async def _async_window_changed(self, event: Event) -> None:
        """Changement du capteur d'ouverture (fenêtre/porte)."""
        self._update_window(event.data.get("new_state"))
        await self._async_control()

    async def _async_heatzy_changed(self, event: Event) -> None:
        """Changement du radiateur Heatzy : on reflète son état sur la carte.

        On ne reprend PAS la main (pas de nouvelle commande) : on met juste à
        jour l'affichage (indicateur de chauffe, preset réel, désynchro).
        """
        self._update_heatzy(event.data.get("new_state"))
        self._async_write_state()

    # ------------------------------------------------------------------ #
    # Mises à jour internes
    # ------------------------------------------------------------------ #
    def _update_temp(self, state: State | None) -> None:
        """Met à jour la température et la disponibilité de la sonde."""
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            self._schedule_sensor_loss()
            return
        try:
            self._cur_temp_raw = float(state.state)
        except (TypeError, ValueError):
            self._schedule_sensor_loss()
            return
        self._sensor_available = True
        self._cancel_sensor_loss_timer()

    def _update_humidity(self, state: State | None) -> None:
        """Met à jour l'humidité."""
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            self._cur_humidity = None
            return
        try:
            self._cur_humidity = float(state.state)
        except (TypeError, ValueError):
            self._cur_humidity = None

    def _update_window(self, state: State | None) -> None:
        """Met à jour l'état d'ouverture de la fenêtre."""
        self._window_open = state is not None and state.state == STATE_ON

    def _update_heatzy(self, state: State | None) -> None:
        """Met à jour l'état réel du Heatzy, la désynchro et l'alerte Repair."""
        unavailable = state is None or state.state in (
            STATE_UNAVAILABLE,
            STATE_UNKNOWN,
        )
        if unavailable:
            self._heatzy_actual = None
        elif state.state == HVACMode.OFF:
            self._heatzy_actual = HVACMode.OFF
        else:
            self._heatzy_actual = state.attributes.get(ATTR_PRESET_MODE)

        self._update_unavailable_issue(unavailable)

        if self._last_order is not None:
            target = self._resolve_target(self._last_order)
            self._desync = not self._heatzy_matches(target)
        else:
            self._desync = False

    def _compute_presence(self) -> bool | None:
        """Présence effective (OU des capteurs). None = logique désactivée."""
        if not self._presence_entities:
            return None
        available = []
        for entity_id in self._presence_entities:
            state = self.hass.states.get(entity_id)
            if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                continue
            available.append(state.state == STATE_ON)
        if not available:
            return None
        return any(available)

    # ------------------------------------------------------------------ #
    # Logique de pilotage
    # ------------------------------------------------------------------ #
    def _apply_role_range(self, role: str) -> None:
        """Applique la plage basse/haute associée au rôle courant."""
        if role == ROLE_ECO:
            self._target_low, self._target_high = self._eco_range
        elif role == ROLE_FROST:
            self._target_low, self._target_high = (FROST_LOW, FROST_HIGH)
        else:  # confort et boost
            self._target_low, self._target_high = self._comfort_range
        # Consigne unique (mode Chauffage) = borne basse du rôle.
        self._target_heat = self._target_low

    def _compute_order(self) -> str | None:
        """Détermine l'ordre fil pilote à appliquer (None = maintien)."""
        # 1. Thermostat éteint.
        if self._hvac_mode == HVACMode.OFF:
            return ORDER_OFF

        # 2. Boost actif.
        if self._boost_active:
            return ORDER_BOOST

        # 3. Fenêtre ouverte.
        if self._window_open:
            return WINDOW_ACTION_TO_ORDER.get(self._window_action, ORDER_FROST)

        # 4. Perte de sonde -> repli Éco / Nuit.
        if not self._sensor_available:
            return ORDER_IDLE

        # Consignes effectives selon le mode (HEAT = consigne unique).
        if self._hvac_mode == HVACMode.HEAT:
            low = high = self._target_heat
        else:
            low, high = self._target_low, self._target_high

        # 5. Hors-gel : rôle hors-gel/absence ou consigne basse au plancher.
        if self._role == ROLE_FROST or low <= ANTI_FREEZE_THRESHOLD:
            return ORDER_FROST

        # 6. Absence confirmée -> Éco / Nuit.
        if self._presence_effective is False:
            return ORDER_IDLE

        temp = self.current_temperature
        if temp is None:
            return ORDER_IDLE

        # 7. Chauffe nécessaire -> Jour / Confort.
        if temp < low - self._cold_tol:
            return ORDER_HEAT

        # 8. Consigne haute atteinte -> Éco / Nuit (maintien).
        if temp >= high + self._hot_tol:
            return ORDER_IDLE

        # 9. Zone morte : on maintient l'ordre actif (anti-battement). Si aucun
        #    ordre de chauffe/maintien n'est encore établi (ex. sortie de OFF),
        #    on envoie Éco pour ne pas laisser le radiateur éteint.
        if self._last_order in (ORDER_HEAT, ORDER_IDLE):
            return None
        return ORDER_IDLE

    async def _async_control(self, *, force: bool = False) -> None:
        """Calcule l'ordre voulu et l'applique au Heatzy."""
        order = self._compute_order()
        if order is not None:
            await self._async_apply_order(order, force=force)
        self._async_write_state()

    def _resolve_target(self, order: str) -> str:
        """Résout l'ordre interne en preset Heatzy (ou extinction hvac).

        Si le preset configuré n'existe pas sur le Heatzy, on auto-corrige en
        cherchant un preset du bon rôle parmi ceux réellement exposés.
        """
        target = self._map.get(order, DEFAULT_MAP[order])
        if target == HEATZY_OFF_HVAC:
            return target
        presets = self.preset_modes
        if target in presets:
            return target
        wanted_role = ORDER_TO_ROLE.get(order)
        if wanted_role is not None:
            for preset in presets:
                if classify_preset(preset) == wanted_role:
                    return preset
        return target

    def _heatzy_matches(self, target: str) -> bool:
        """Indique si le Heatzy est déjà dans l'état cible."""
        state = self.hass.states.get(self._heatzy_entity)
        if state is None:
            return False
        if target == HEATZY_OFF_HVAC:
            return state.state == HVACMode.OFF
        return state.attributes.get(ATTR_PRESET_MODE) == target

    async def _async_apply_order(self, order: str, *, force: bool = False) -> None:
        """Applique un ordre au Heatzy en évitant les appels redondants."""
        target = self._resolve_target(order)
        now = dt_util.utcnow()

        # Déjà commandé et radiateur conforme : rien à faire.
        if not force and order == self._last_order and self._heatzy_matches(target):
            return

        # Anti-cycle : espace les changements d'ordre.
        if (
            not force
            and self._min_cycle_s > 0
            and self._last_command_time is not None
            and self._last_order is not None
            and order != self._last_order
        ):
            elapsed = (now - self._last_command_time).total_seconds()
            if elapsed < self._min_cycle_s:
                self._schedule_recheck(self._min_cycle_s - elapsed)
                return

        # Redondance : le Heatzy est déjà dans le bon preset.
        if self._heatzy_matches(target):
            self._last_order = order
            self._desync = False
            return

        await self._send_target(target)
        self._last_order = order
        self._last_command_time = now
        self._desync = False
        _LOGGER.info(
            "%s : ordre '%s' -> Heatzy '%s' (%s)",
            self._attr_name,
            order,
            target,
            self._heatzy_entity,
        )

    async def _send_target(self, target: str) -> None:
        """Envoie la commande réelle au radiateur Heatzy."""
        if target == HEATZY_OFF_HVAC:
            await self.hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_TURN_OFF,
                {ATTR_ENTITY_ID: self._heatzy_entity},
                blocking=False,
            )
            return

        # Réveiller le radiateur s'il est éteint avant d'appliquer un preset.
        state = self.hass.states.get(self._heatzy_entity)
        if state is not None and state.state == HVACMode.OFF:
            await self.hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_TURN_ON,
                {ATTR_ENTITY_ID: self._heatzy_entity},
                blocking=False,
            )

        await self.hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_PRESET_MODE,
            {ATTR_ENTITY_ID: self._heatzy_entity, ATTR_PRESET_MODE: target},
            blocking=False,
        )

    # ------------------------------------------------------------------ #
    # Timers
    # ------------------------------------------------------------------ #
    def _schedule_sensor_loss(self) -> None:
        """Programme la perte de sonde après le délai configuré."""
        if not self._sensor_available:
            return
        if self._sensor_timeout_s <= 0:
            self._sensor_available = False
            return
        if self._sensor_loss_unsub is None:
            self._sensor_loss_unsub = async_call_later(
                self.hass, self._sensor_timeout_s, self._async_sensor_lost
            )

    async def _async_sensor_lost(self, _now: datetime) -> None:
        """La sonde est considérée perdue : repli Éco / Nuit."""
        self._sensor_loss_unsub = None
        self._sensor_available = False
        _LOGGER.warning(
            "%s : sonde %s indisponible, repli en Éco/Nuit",
            self._attr_name,
            self._sensor_entity,
        )
        await self._async_control(force=True)

    def _cancel_sensor_loss_timer(self) -> None:
        if self._sensor_loss_unsub is not None:
            self._sensor_loss_unsub()
            self._sensor_loss_unsub = None

    def _cancel_absence_timer(self) -> None:
        if self._absence_unsub is not None:
            self._absence_unsub()
            self._absence_unsub = None

    def _schedule_recheck(self, delay: float) -> None:
        """Reprogramme une réévaluation (ex. fin de l'anti-cycle)."""
        if self._recheck_unsub is not None:
            self._recheck_unsub()
        self._recheck_unsub = async_call_later(
            self.hass, max(delay, 1.0), self._async_recheck
        )

    async def _async_recheck(self, _now: datetime) -> None:
        self._recheck_unsub = None
        await self._async_control()

    @callback
    def _cancel_all_timers(self) -> None:
        """Annule tous les timers à la suppression de l'entité."""
        for unsub in (
            self._sensor_loss_unsub,
            self._absence_unsub,
            self._boost_unsub,
            self._recheck_unsub,
        ):
            if unsub is not None:
                unsub()
        self._sensor_loss_unsub = None
        self._absence_unsub = None
        self._boost_unsub = None
        self._recheck_unsub = None
