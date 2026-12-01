<img src="brand/logo.svg" alt="Heatzy Dual Thermostat" width="120" align="right">

# Heatzy Dual Thermostat

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
![version](https://img.shields.io/badge/version-1.0.1-blue.svg)

Intégration personnalisée **Home Assistant** qui crée une entité `climate`
**à double consigne** (plage basse / plage haute) pilotant un radiateur
**fil pilote Heatzy** à partir d'une sonde de température externe.

Elle est pensée pour **Apple HomeKit** : mode *Automatique* à **deux curseurs**
(min / max) et affichage de l'**humidité**. En coulisses, elle traduit la plage
de consigne en **ordres fil pilote** du Heatzy (Jour/Confort, Nuit/Éco,
Hors-gel, Arrêt) via ses `preset_mode`.

---

## ✨ Fonctionnalités

- **Entité `climate` double consigne** : modes `OFF` et `Auto` → double
  curseur min/max dans Home Assistant et HomeKit (pas de climatisation : le
  curseur haut sert de seuil d'arrêt de chauffe).
- **Température + humidité** issues de capteurs externes.
- **Préréglages copiés automatiquement de votre Heatzy** : la liste affichée
  reprend exactement les `preset_mode` de votre radiateur (Confort, Éco,
  Absent, Vacances, Confort 1/2, Boost…). Chaque préréglage applique une plage
  de température et la régulation reste **intelligente** (voir ci-dessous).
- **Pilotage automatique du Heatzy** selon la plage de consigne :
  - température < consigne min − tolérance froide → **Jour / Confort** (chauffe)
  - température ≥ consigne max + tolérance chaude → **Nuit / Éco** (maintien)
  - entre les deux → **maintien de l'état** (anti-battement)
  - consigne min au plancher (≤ 7,5 °C) ou préréglage Absence/Hors-gel →
    **Hors-gel**
  - thermostat éteint → **Arrêt**
- **Tolérances froide/chaude** réglables indépendamment (0,1 → 2 °C) pour
  éviter que le Heatzy ne « s'affole ».
- **Capteurs de présence** (celui du Heatzy et/ou un externe), tous
  optionnels : en **absence** on bascule en **Éco/Nuit**. Combinaison en **OU**,
  fonctionne avec un seul capteur ou aucun.
- **Détection fenêtre ouverte** (capteur optionnel) → Hors-gel / Arrêt / Éco
  au choix.
- **Boost** temporaire relié au **Boost du Heatzy** (durée réglable).
- **Repli de sécurité** : si la sonde de température devient indisponible, le
  radiateur passe en **Éco/Nuit** après un délai configurable.
- **Anti-cycle** : durée minimale entre deux commandes (protège l'API Heatzy),
  et **appels redondants évités** si le Heatzy est déjà dans le bon mode.
- **Retour d'information** : si le Heatzy est changé ailleurs, un attribut
  `desynchronized` et `heatzy_actual_preset` le signalent.
- **Restauration d'état** au redémarrage de Home Assistant (`RestoreEntity`).
- **Mapping configurable** des ordres vers les `preset_mode` réels de votre
  Heatzy (quelle que soit l'intégration Heatzy installée).
- **Reconfiguration** et **options** depuis l'interface, sans éditer de YAML.

---

## 📦 Installation via HACS (dépôt personnalisé)

1. Dans Home Assistant, ouvrez **HACS**.
2. Menu **⋮** (en haut à droite) → **Dépôts personnalisés**.
3. Ajoutez l'URL du dépôt :
   `https://github.com/chglsr/Heatzy-thermostat`
   et choisissez la catégorie **Intégration**.
4. Recherchez **Heatzy Dual Thermostat** dans HACS et cliquez sur
   **Télécharger**.
5. **Redémarrez** Home Assistant.

### Installation manuelle (alternative)

Copiez le dossier `custom_components/heatzy_dual_thermostat/` dans le dossier
`config/custom_components/` de votre installation, puis redémarrez Home
Assistant.

---

## ⚙️ Configuration

Tout se fait par l'interface graphique (aucun YAML).

1. **Paramètres → Appareils et services → Ajouter une intégration**.
2. Cherchez **Heatzy Dual Thermostat**.
3. **Étape 1 — Entités** :
   - *Nom du thermostat* (ex. `Thermostat Charles`)
   - *Radiateur Heatzy* (entité `climate`, ex. `climate.radiateur_charles`)
   - *Capteur de température* (`sensor`, classe `temperature`)
   - *Capteur d'humidité* (optionnel)
   - *Capteur de présence Heatzy* (optionnel)
   - *Capteur de présence externe* (optionnel)
   - *Capteur d'ouverture fenêtre* (optionnel)
4. **Étape 2 — Réglages** : tolérances froide/chaude, temporisations,
   action fenêtre ouverte, bornes des curseurs, offset de sonde et les
   plages de température **Confort (Jour)** et **Éco (Nuit)**.
5. **Étape 3 — Mapping Heatzy** : associez chaque ordre interne au
   `preset_mode` réel de votre Heatzy (les listes sont **pré-remplies** depuis
   l'entité choisie).

> 💡 Pour modifier ces réglages plus tard : **Configurer** (options) sur
> l'intégration. Pour changer les **entités liées** : **Reconfigurer**.

### Valeurs de mapping par défaut

| Ordre interne | Preset Heatzy par défaut |
|---|---|
| Chauffe (Jour) | `comfort` |
| Maintien (Nuit) | `eco` |
| Hors-gel | `frost_protection` |
| Boost | `boost` |
| Arrêt | *Éteindre via `hvac_mode: off`* |

Adaptez-les si votre intégration Heatzy utilise d'autres libellés
(`cft` / `eco` / `fro` / `stop`, etc.).

---

## 🧠 Logique de pilotage (priorité stricte)

```
1. Thermostat OFF                      → Heatzy : Arrêt
2. Boost actif                         → Heatzy : Boost
3. Fenêtre ouverte                     → Heatzy : Hors-gel / Arrêt / Éco (au choix)
4. Sonde perdue (> délai)              → Heatzy : Éco / Nuit
5. Préréglage Absence/Hors-gel
   OU consigne min ≤ 7,5 °C            → Heatzy : Hors-gel
6. Absence détectée                    → Heatzy : Éco / Nuit
7. temp < (consigne min − tol. froide) → Heatzy : Jour / Confort   (chauffe)
8. temp ≥ (consigne max + tol. chaude) → Heatzy : Éco / Nuit       (maintien)
9. entre les deux                      → maintien de l'état courant
```

---

## 🔎 Attributs exposés (diagnostic)

- `heatzy_order` : ordre interne courant
- `heatzy_target_preset` : preset envoyé au Heatzy
- `heatzy_actual_preset` : preset réellement affiché par le Heatzy
- `desynchronized` : `true` si le Heatzy a été changé ailleurs
- `presence`, `window_open`, `temperature_sensor_available`
- `boost_active`, `boost_until`

---

## 🛠️ Dépannage

- **Le Heatzy ne réagit pas** : vérifiez l'**étape 3 (mapping)** — les
  `preset_mode` saisis doivent correspondre exactement à ceux de votre entité
  Heatzy (Outils de développement → États).
- **Ça « clignote »** : augmentez les **tolérances** et/ou le **temps mini
  entre commandes**.
- **Double curseur absent dans HomeKit** : assurez-vous que le mode est bien
  **`Auto`**.

---

## 📄 Licence

Distribué sous licence **Apache 2.0** (voir le fichier [LICENSE](LICENSE)).
