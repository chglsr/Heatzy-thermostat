"""Constantes de l'intégration Heatzy Dual Thermostat."""

from __future__ import annotations

from typing import Final

from homeassistant.components.climate import HVACMode

# ---------------------------------------------------------------------------
# Identité de l'intégration
# ---------------------------------------------------------------------------
DOMAIN: Final = "heatzy_dual_thermostat"
PLATFORMS: Final = ["climate"]

DEFAULT_NAME: Final = "Heatzy Dual Thermostat"

# Version de l'entrée de configuration (pour les migrations futures).
CONFIG_ENTRY_VERSION: Final = 1

# ---------------------------------------------------------------------------
# Clés de configuration (config_flow / options_flow)
# ---------------------------------------------------------------------------
# Entités
CONF_NAME: Final = "name"
CONF_HEATZY_ENTITY: Final = "heatzy_entity_id"
CONF_SENSOR: Final = "temperature_sensor"
CONF_HUMIDITY_SENSOR: Final = "humidity_sensor"
CONF_PRESENCE_HEATZY: Final = "presence_heatzy"
CONF_PRESENCE_EXTERNAL: Final = "presence_external"
CONF_WINDOW_SENSOR: Final = "window_sensor"

# Tolérances (hystérésis) — réglables de 0,1 à 2 °C
CONF_COLD_TOLERANCE: Final = "cold_tolerance"
CONF_HOT_TOLERANCE: Final = "hot_tolerance"

# Temporisations (en minutes)
CONF_MIN_CYCLE_DURATION: Final = "min_cycle_duration"  # 0 = désactivé
CONF_ABSENCE_DELAY: Final = "absence_delay"
CONF_SENSOR_TIMEOUT: Final = "sensor_timeout"
CONF_BOOST_DURATION: Final = "boost_duration"

# Fenêtre ouverte
CONF_WINDOW_ACTION: Final = "window_action"

# Bornes des curseurs
CONF_MIN_TEMP: Final = "min_temp"
CONF_MAX_TEMP: Final = "max_temp"

# Calibration de la sonde
CONF_SENSOR_OFFSET: Final = "sensor_offset"

# Mapping des ordres fil pilote vers les preset_modes réels du Heatzy
CONF_MAP_HEAT: Final = "map_heat"  # chauffe -> Jour / Confort
CONF_MAP_IDLE: Final = "map_idle"  # maintien -> Nuit / Éco
CONF_MAP_FROST: Final = "map_frost"  # hors-gel
CONF_MAP_OFF: Final = "map_off"  # extinction
CONF_MAP_BOOST: Final = "map_boost"  # boost

# Suffixes des bornes basses/hautes des préréglages
CONF_LOW_SUFFIX: Final = "_low"
CONF_HIGH_SUFFIX: Final = "_high"

# ---------------------------------------------------------------------------
# Préréglages exposés par CETTE entité climate
# ---------------------------------------------------------------------------
PRESET_COMFORT: Final = "comfort"
PRESET_SLEEP: Final = "sleep"
PRESET_AWAY: Final = "away"
PRESET_ECO: Final = "eco"
PRESET_ANTI_FREEZE: Final = "anti_freeze"
PRESET_BOOST: Final = "boost"

# Préréglages disposant d'une plage de température configurable (low/high).
TEMP_PRESETS: Final = [
    PRESET_COMFORT,
    PRESET_SLEEP,
    PRESET_AWAY,
    PRESET_ECO,
    PRESET_ANTI_FREEZE,
]

# Préréglages exposés à Home Assistant / HomeKit (le Boost est temporaire).
PRESETS: Final = [*TEMP_PRESETS, PRESET_BOOST]

# ---------------------------------------------------------------------------
# Ordres internes (machine à états) -> clé de mapping Heatzy
# ---------------------------------------------------------------------------
ORDER_OFF: Final = "off"
ORDER_FROST: Final = "frost"
ORDER_HEAT: Final = "heat"
ORDER_IDLE: Final = "idle"
ORDER_BOOST: Final = "boost"

ORDER_TO_MAP_KEY: Final = {
    ORDER_OFF: CONF_MAP_OFF,
    ORDER_FROST: CONF_MAP_FROST,
    ORDER_HEAT: CONF_MAP_HEAT,
    ORDER_IDLE: CONF_MAP_IDLE,
    ORDER_BOOST: CONF_MAP_BOOST,
}

# Valeur spéciale de mapping : éteindre via hvac_mode OFF plutôt qu'un preset.
HEATZY_OFF_HVAC: Final = "__hvac_off__"

# Valeurs de preset Heatzy proposées par défaut (fallback si l'entité est
# indisponible au moment de la configuration).
DEFAULT_HEATZY_PRESETS: Final = [
    "comfort",
    "eco",
    "frost_protection",
    "boost",
    "none",
]

# ---------------------------------------------------------------------------
# Action en cas de fenêtre ouverte
# ---------------------------------------------------------------------------
WINDOW_ACTION_FROST: Final = "frost"
WINDOW_ACTION_OFF: Final = "off"
WINDOW_ACTION_ECO: Final = "eco"

WINDOW_ACTIONS: Final = [
    WINDOW_ACTION_FROST,
    WINDOW_ACTION_OFF,
    WINDOW_ACTION_ECO,
]

WINDOW_ACTION_TO_ORDER: Final = {
    WINDOW_ACTION_FROST: ORDER_FROST,
    WINDOW_ACTION_OFF: ORDER_OFF,
    WINDOW_ACTION_ECO: ORDER_IDLE,
}

# ---------------------------------------------------------------------------
# Valeurs par défaut
# ---------------------------------------------------------------------------
DEFAULT_COLD_TOLERANCE: Final = 0.3
DEFAULT_HOT_TOLERANCE: Final = 0.3

DEFAULT_MIN_CYCLE_DURATION: Final = 5  # minutes (0 = désactivé)
DEFAULT_ABSENCE_DELAY: Final = 10  # minutes
DEFAULT_SENSOR_TIMEOUT: Final = 30  # minutes
DEFAULT_BOOST_DURATION: Final = 30  # minutes

DEFAULT_WINDOW_ACTION: Final = WINDOW_ACTION_FROST

DEFAULT_SENSOR_OFFSET: Final = 0.0

DEFAULT_MAP_HEAT: Final = "comfort"
DEFAULT_MAP_IDLE: Final = "eco"
DEFAULT_MAP_FROST: Final = "frost_protection"
DEFAULT_MAP_OFF: Final = HEATZY_OFF_HVAC
DEFAULT_MAP_BOOST: Final = "boost"

# Seuil (°C) de la borne basse en dessous ou égal auquel on bascule le Heatzy
# en protection hors-gel.
ANTI_FREEZE_THRESHOLD: Final = 7.5

# Bornes globales (limites dures) de la plage de consigne.
ABSOLUTE_MIN_TEMP: Final = 4.0
ABSOLUTE_MAX_TEMP: Final = 35.0
DEFAULT_MIN_TEMP: Final = 5.0
DEFAULT_MAX_TEMP: Final = 28.0
TARGET_TEMP_STEP: Final = 0.5

# Bornes de réglage des tolérances.
MIN_TOLERANCE: Final = 0.1
MAX_TOLERANCE: Final = 2.0

# Températures par défaut (basse / haute) de chaque préréglage.
DEFAULT_PRESET_TEMPS: Final[dict[str, dict[str, float]]] = {
    PRESET_COMFORT: {"low": 19.0, "high": 21.0},
    PRESET_SLEEP: {"low": 17.0, "high": 19.0},
    PRESET_AWAY: {"low": 15.0, "high": 17.0},
    PRESET_ECO: {"low": 17.0, "high": 19.0},
    PRESET_ANTI_FREEZE: {"low": 7.0, "high": 8.0},
}

# Modes CVC supportés par l'entité.
HVAC_MODES: Final = [HVACMode.OFF, HVACMode.HEAT_COOL]


def preset_low_key(preset: str) -> str:
    """Retourne la clé de configuration de la borne basse d'un préréglage."""
    return f"{preset}{CONF_LOW_SUFFIX}"


def preset_high_key(preset: str) -> str:
    """Retourne la clé de configuration de la borne haute d'un préréglage."""
    return f"{preset}{CONF_HIGH_SUFFIX}"
