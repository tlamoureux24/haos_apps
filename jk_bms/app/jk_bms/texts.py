"""French for the names this app adds to those of the RS485 core."""

from jkbms_native.i18n import FRENCH as CORE

FRENCH = CORE | {
    "Cell voltage {n}": "Tension cellule {n}",
    "Cell resistance {n}": "Résistance cellule {n}",
    "Temperature {n}": "Température {n}",
    "MOS temperature": "Température MOS",
    "Lowest cell voltage": "Tension cellule la plus basse",
    "Highest cell voltage": "Tension cellule la plus haute",
    "Average cell voltage": "Tension cellule moyenne",
    "Cell voltage spread": "Écart entre cellules",
    "Lowest cell": "Cellule la plus basse",
    "Highest cell": "Cellule la plus haute",
    "Charging power": "Puissance de charge",
    "Discharging power": "Puissance de décharge",
    "State of charge (exact)": "État de charge (exact)",
    "Capacity": "Capacité",
    "Balancing current": "Courant d'équilibrage",
    "Alarms (code)": "Alarmes (code)",
    "Warnings": "Avertissements",
    "No warning": "Aucun avertissement",
    "Problem": "Problème",
    "Connected": "Connectée",
    "Calibrate the voltage": "Calibrer la tension",
    "Calibrate the current": "Calibrer le courant",
    "Connection resistance of cell {n}": "Résistance de connexion de la cellule {n}",
    "All batteries": "Toutes les batteries",
}


def tr(language: str, text: str, **values) -> str:
    chosen = FRENCH.get(text, text) if language == "fr" else text
    return chosen.format(**values) if values else chosen
