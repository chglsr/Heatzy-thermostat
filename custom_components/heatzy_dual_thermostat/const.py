"""Constantes de l'intégration Heatzy Dual Thermostat."""

from __future__ import annotations

from typing import Final

from homeassistant.components.climate import HVACMode

# ---------------------------------------------------------------------------
# Identité de l'intégration
# ---------------------------------------------------------------------------
DOMAIN: Final = "heatzy_dual_thermostat"
PLATFORMS: Final = ["climate", "binary_sensor", "sensor", "switch", "number"]

# Signal de mise à jour (le thermostat prévient ses entités de diagnostic).
SIGNAL_THERMOSTAT_UPDATE: Final = DOMAIN + "_update"

# Identifiant de problème (Repair) si le Heatzy devient indisponible.
ISSUE_HEATZY_UNAVAILABLE: Final = "heatzy_unavailable"

# Bornes de réglage de la durée du Boost (minutes).
MIN_BOOST_DURATION: Final = 1
MAX_BOOST_DURATION: Final = 240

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

# Plages de température par rôle (consigne basse / haute)
CONF_COMFORT_LOW: Final = "comfort_low"
CONF_COMFORT_HIGH: Final = "comfort_high"
CONF_ECO_LOW: Final = "eco_low"
CONF_ECO_HIGH: Final = "eco_high"

# Mapping des ordres fil pilote vers les preset_modes réels du Heatzy
CONF_MAP_HEAT: Final = "map_heat"  # chauffe -> Jour / Confort
CONF_MAP_IDLE: Final = "map_idle"  # maintien -> Nuit / Éco
CONF_MAP_FROST: Final = "map_frost"  # hors-gel
CONF_MAP_OFF: Final = "map_off"  # extinction
CONF_MAP_BOOST: Final = "map_boost"  # boost

# ---------------------------------------------------------------------------
# Rôles internes (déduits du nom de préréglage Heatzy)
# ---------------------------------------------------------------------------
ROLE_COMFORT: Final = "comfort"  # Jour / Confort
ROLE_ECO: Final = "eco"  # Nuit / Éco
ROLE_FROST: Final = "frost"  # Hors-gel / Absence / Vacances
ROLE_BOOST: Final = "boost"  # Boost temporaire

# Mots-clés de classification d'un preset Heatzy vers un rôle (ordre de test :
# boost, puis hors-gel, puis éco, sinon confort).
ROLE_KEYWORDS: Final[list[tuple[str, tuple[str, ...]]]] = [
    (ROLE_BOOST, ("boost",)),
    (
        ROLE_FROST,
        (
            "vacation",
            "vacances",
            "away",
            "absent",
            "absence",
            "frost",
            "fro",
            "hors",
            "gel",
            "anti",
        ),
    ),
    (ROLE_ECO, ("eco", "éco", "night", "nuit", "sleep")),
]


def classify_preset(name: str) -> str:
    """Déduit le rôle (Jour/Nuit/Hors-gel/Boost) d'un nom de preset Heatzy."""
    lowered = name.lower()
    for role, keywords in ROLE_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return role
    return ROLE_COMFORT


# ---------------------------------------------------------------------------
# Ordres internes (machine à états) -> clé de mapping Heatzy
# ---------------------------------------------------------------------------
ORDER_OFF: Final = "off"
ORDER_FROST: Final = "frost"
ORDER_HEAT: Final = "heat"
ORDER_IDLE: Final = "idle"
ORDER_BOOST: Final = "boost"

# Rôle Heatzy attendu pour chaque ordre (auto-correction du mapping).
ORDER_TO_ROLE: Final = {
    ORDER_HEAT: ROLE_COMFORT,
    ORDER_IDLE: ROLE_ECO,
    ORDER_FROST: ROLE_FROST,
    ORDER_BOOST: ROLE_BOOST,
}

# Valeur spéciale de mapping : éteindre via hvac_mode OFF plutôt qu'un preset.
HEATZY_OFF_HVAC: Final = "__hvac_off__"

# Valeurs de preset Heatzy proposées par défaut (fallback si l'entité est
# indisponible au moment de la configuration ou de l'exécution).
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

# Plages de température par défaut (basse / haute) par rôle.
DEFAULT_COMFORT_LOW: Final = 19.0
DEFAULT_COMFORT_HIGH: Final = 21.0
DEFAULT_ECO_LOW: Final = 17.0
DEFAULT_ECO_HIGH: Final = 19.0

# Plage (fixe) appliquée au rôle Hors-gel (déclenche aussi le seuil anti-gel).
FROST_LOW: Final = 7.0
FROST_HIGH: Final = 8.0

# Modes CVC supportés par l'entité : OFF, AUTO (double curseur) et HEAT
# (Chauffage simple à consigne unique). Aucun mode « clim ».
HVAC_MODES: Final = [HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT]
