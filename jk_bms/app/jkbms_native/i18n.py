"""English and French texts, and numbers written the way each expects.

The English text is the key. ``tests/test_ui.py`` checks nothing is missing.
"""

from __future__ import annotations

import datetime
import locale
import os

FRENCH = {
    # window
    "JK BMS monitor": "Moniteur JK BMS",
    "Port": "Port",
    "Refresh the list of ports": "Actualiser la liste des ports",
    "No adapter found": "Aucun adaptateur trouvé",
    "Network converter": "Convertisseur réseau",
    "Network converter…": "Convertisseur réseau…",
    "Network converter ({a})": "Convertisseur réseau ({a})",
    "Network converter ({n} channels)": "Convertisseur réseau ({n} canaux)",
    "Connected to": "Branché sur",
    "The bus between the BMS": "Le bus entre les BMS",
    "One BMS, on its own port": "Un seul BMS, sur son port",
    "I do not know": "Je ne sais pas",
    "Add a channel": "Ajouter un canal",
    "Remove": "Retirer",
    "Two channels have the same address and port.": "Deux canaux ont la même adresse et le même port.",
    "Only listens. Never sends anything.": "Écoute seulement. N'émet jamais rien.",
    "Asks for everything, including the identity and the settings.":
        "Demande tout, y compris l'identité et les réglages.",
    "Channels: {a} asked, {l} listened to": "Canaux : {a} interrogé(s), {l} en écoute",
    "Address": "Adresse",
    "Cancel": "Annuler",
    "TCP port": "Port TCP",
    "Each channel must be a TCP server that passes the data through unchanged, "
    "at 115200 baud, 8N1. Turn off its Modbus functions.":
        "Chaque canal doit être un serveur TCP qui transmet les données telles quelles, "
        "à 115200 bauds, 8N1. Désactive ses fonctions Modbus.",
    "Demonstration (invented data)": "Démonstration (données inventées)",
    "Demonstration: these batteries are invented": "Démonstration : ces batteries sont inventées",
    "Automatic": "Automatique",
    "Listen only": "Écoute seule",
    "Ask the BMS": "Interroger les BMS",
    "Listens first, and asks the BMS only if no master is using the bus.":
        "Écoute d'abord, et n'interroge les BMS que si aucun maître n'utilise le bus.",
    "Never sends anything. Shows what a master BMS exchanges with the others.":
        "N'émet jamais rien. Affiche ce qu'un BMS maître échange avec les autres.",
    "Asks straight away. For the UART1 port, or a bus with no master.":
        "Interroge tout de suite. Pour le port UART1, ou un bus sans maître.",
    "Connect": "Connecter",
    "Disconnect": "Déconnecter",
    "Nothing is ever changed through a bus between BMS.":
        "Rien n'est jamais modifié par un bus entre BMS.",
    "Overview": "Vue d'ensemble",
    "Battery {n}": "Batterie {n}",
    "Battery {n} (master)": "Batterie {n} (maître)",
    # states
    "Not connected": "Non connecté",
    "Listening before asking, up to {s} seconds…": "Écoute avant d'interroger, {s} secondes au plus…",
    "Listening: a master is using the bus, nothing is sent":
        "Écoute : un maître utilise le bus, rien n'est émis",
    "Listening: nothing is sent": "Écoute : rien n'est émis",
    "Something is talking on the bus, but not like a JK BMS. Nothing is sent.":
        "Quelque chose parle sur le bus, mais pas comme un BMS JK. Rien n'est émis.",
    "Looking for BMS…": "Recherche des BMS…",
    "Connected, asking the BMS": "Connecté, interrogation des BMS",
    "No BMS answers. Check the cable and the RS485 port.":
        "Aucun BMS ne répond. Vérifie le câble et le port RS485.",
    "Port unavailable, trying again: {e}": "Port indisponible, nouvel essai : {e}",
    "Permission denied on {p}. Add your user to the group that owns it, then log in again.":
        "Accès refusé à {p}. Ajoute ton utilisateur au groupe propriétaire du port, puis reconnecte-toi.",
    "Cannot reach {p}, trying again: {e}": "{p} injoignable, nouvel essai : {e}",
    "Plug in the RS485 adapter or choose a network converter, then connect.":
        "Branche l'adaptateur RS485 ou choisis un convertisseur réseau, puis connecte-toi.",
    "Waiting for the first readings…": "En attente des premières mesures…",
    # figures
    "Total, batteries in parallel": "Total, batteries en parallèle",
    "Total unavailable: a battery is no longer up to date.":
        "Total indisponible : une batterie n'est plus à jour.",
    "State of charge": "État de charge",
    "Remaining": "Restant",
    "Left to charge": "Reste à charger",
    "Voltage": "Tension",
    "Current": "Courant",
    "Power": "Puissance",
    "Charging": "En charge",
    "Discharging": "En décharge",
    "Idle": "Au repos",
    "Cell spread": "Écart cellules",
    "MOS temperature": "Température MOS",
    "Whole percentage published by the BMS: {v}": "Pourcentage entier publié par le BMS : {v}",
    "Updated {s} s ago": "Mis à jour il y a {s} s",
    "Out of date: nothing received for {s} s": "Plus à jour : rien reçu depuis {s} s",
    "No alarm": "Aucune alarme",
    "{n} alarm(s)": "{n} alarme(s)",
    "Fully charged": "Charge complète",
    "Details": "Détails",
    # details
    "Cells": "Cellules",
    "Difference from the average cell ({v})": "Écart à la cellule moyenne ({v})",
    "Cell {n}": "Cellule {n}",
    "highest": "la plus haute",
    "lowest": "la plus basse",
    "Temperatures": "Températures",
    "MOS": "MOS",
    "Probe {n}": "Sonde {n}",
    "Status": "État",
    "Charge allowed": "Charge autorisée",
    "Discharge allowed": "Décharge autorisée",
    "Balancing": "Équilibrage",
    "Heating": "Chauffage",
    "Charge phase": "Phase de charge",
    "Precharge": "Précharge",
    "Charger plugged in": "Chargeur branché",
    "Parallel current limiter": "Limiteur de courant parallèle",
    "Buzzer": "Buzzer",
    "Dry contact {n}": "Contact sec {n}",
    "Battery type": "Type de batterie",
    "Bluetooth name": "Nom Bluetooth",
    "Made on": "Fabriqué le",
    "Bluetooth password": "Mot de passe Bluetooth",
    "Settings password": "Mot de passe des réglages",
    "Show the passwords": "Afficher les mots de passe",
    "Cycled amp-hours": "Ah cumulés",
    "UART1 protocol": "Protocole UART1",
    "UART2 protocol": "Protocole UART2",
    "CAN protocol": "Protocole CAN",
    "{a} to {b}": "{a} à {b}",
    "Cycles": "Cycles",
    "State of health": "État de santé",
    "Running for": "Allumé depuis",
    "On": "Oui",
    "Off": "Non",
    "Alarms": "Alarmes",
    "Identity": "Identité",
    "Model": "Modèle",
    "Firmware": "Firmware",
    "Hardware": "Matériel",
    "Serial number": "Numéro de série",
    "RS485 address": "Adresse RS485",
    "Power-ons": "Mises sous tension",
    "Total running time": "Durée totale de marche",
    "A listened bus does not carry this information.":
        "Un bus en écoute ne transporte pas ces informations.",
    "Settings": "Réglages",
    "Double-click a setting marked ✎ to change it.": "Double-clique sur un réglage marqué ✎ pour le modifier.",
    "Locked: this connection is not set to a single BMS. Disconnect, choose “{m}”, then connect again.":
        "Verrouillé : cette connexion n'est pas déclarée sur un seul BMS. Déconnecte, choisis « {m} », "
        "puis reconnecte.",
    "Locked: another master is asking on this connection. Unplug the link to the other BMS, then "
    "connect again.":
        "Verrouillé : un autre maître interroge sur cette connexion. Débranche la liaison avec l'autre BMS, "
        "puis reconnecte.",
    "Locked: several BMS answer on this connection. Connect to a single one, on its own port.":
        "Verrouillé : plusieurs BMS répondent sur cette connexion. Branche-toi sur un seul, sur son "
        "propre port.",
    "Locked for {s} more seconds, to make sure that no other master is on this connection.":
        "Verrouillé encore {s} secondes, pour s'assurer qu'aucun autre maître n'est sur cette connexion.",
    "Preferences": "Préférences",
    "Preferences…": "Préférences…",
    "Theme": "Thème",
    "version {v}": "version {v}",
    "Web page": "Page web",
    "Like the desktop": "Comme le bureau",
    "Light": "Clair",
    "Dark": "Sombre",
    "Language": "Langue",
    "Like the system": "Comme le système",
    "English": "English",
    "Français": "Français",
    "Ask the BMS every": "Interroger les BMS toutes les",
    "On a bus that is only listened to, the master BMS sets the pace, about every 15 seconds.":
        "Sur un bus seulement écouté, c'est le BMS maître qui donne le rythme, environ toutes les 15 secondes.",
    "With this version, the BMS will lose ALL its settings: it does not accept its present heating "
    "temperatures, and replaces everything by JK's own settings for LTO cells: 40 Ah, 2.7 V per cell. Write "
    "yours down first, also unplug the CAN cable of the inverter, and put them all back before using the "
    "battery again.":
        "Avec cette version, le BMS va perdre TOUS ses réglages : il n'accepte pas ses températures de "
        "chauffage actuelles et remplace tout par les réglages de JK pour des cellules LTO : 40 Ah, 2,7 V par "
        "cellule. Note d'abord les tiens, débranche aussi le câble CAN de l'onduleur, et remets-les tous "
        "avant de réutiliser la batterie.",
    "Check all its settings before using the battery again.":
        "Vérifie tous ses réglages avant de réutiliser la batterie.",
    "Nothing can be changed through the bus between the BMS, only on a BMS's own port.":
        "Rien ne peut être modifié par le bus entre les BMS, seulement sur le port propre d'un BMS.",
    "Changing the setting…": "Modification en cours…",
    "Current value": "Valeur actuelle",
    "New value": "Nouvelle valeur",
    "Accepted: {a} to {b}": "Accepté : de {a} à {b}",
    "Continue…": "Continuer…",
    "Must stay below “{n}” ({v}).": "Doit rester en dessous de « {n} » ({v}).",
    "Must stay above “{n}” ({v}).": "Doit rester au-dessus de « {n} » ({v}).",
    "The battery will stop charging or supplying. If nothing else feeds your installation, it goes off.":
        "La batterie ne chargera plus ou ne fournira plus. Si rien d'autre n'alimente ton installation, "
        "elle s'éteint.",
    "The cells will slowly drift apart.": "Les cellules vont peu à peu se déséquilibrer.",
    "The battery will no longer be protected against heat and cold.":
        "La batterie ne sera plus protégée contre le chaud et le froid.",
    "The state of charge is worked out from this capacity.":
        "L'état de charge est calculé à partir de cette capacité.",
    "This model is made for {a}.": "Ce modèle est prévu pour {a}.",
    "Change this setting on the BMS?": "Modifier ce réglage sur le BMS ?",
    "Change it": "Modifier",
    "Changed, and read back from the BMS.": "Modifié, et relu sur le BMS.",
    "Nothing was sent: the BMS is not alone on this connection, or was lost.":
        "Rien n'a été envoyé : le BMS n'est pas seul sur cette connexion, ou elle est perdue.",
    "With a number other than that of the wired cells, the BMS stops the battery.":
        "Avec un nombre différent de celui des cellules câblées, le BMS arrête la batterie.",
    "The other BMS and this application find it by its address. On PB models, the switches on the BMS set it.":
        "Les autres BMS et cette application le trouvent par son adresse. Sur les modèles PB, ce sont les "
        "interrupteurs du BMS qui la fixent.",
    "With another protocol, this application may no longer reach the BMS through that port.":
        "Avec un autre protocole, cette application risque de ne plus joindre le BMS par ce port.",
    "The inverter reads the battery through this port: a wrong choice cuts it off.":
        "L'onduleur lit la batterie par ce port : un mauvais choix coupe la liaison.",
    "Write it down first: it is asked for in the smartphone application.":
        "Note-le d'abord : l'application smartphone le demande.",
    "The BMS corrects the voltage of this cell with it: a wrong value misleads its protections.":
        "Le BMS corrige la tension de cette cellule avec : une valeur fausse trompe ses protections.",
    "Year, month and day, two digits each. A BMS that already has a date refuses it.":
        "Année, mois et jour, deux chiffres chacun. Un BMS qui a déjà une date la refuse.",
    "Up to {n} characters, without accents.": "{n} caractères au plus, sans accents.",
    "Value measured with a meter, in {u}": "Valeur mesurée à l'appareil de mesure, en {u}",
    "Send the command": "Envoyer la commande",
    "Firmware update": "Mise à jour du firmware",
    "Done: version {v} is running.": "Terminé : la version {v} fonctionne.",
    "Read.": "Lu.",
    "The BMS accepted the command.": "Le BMS a accepté la commande.",
    "Nothing was sent: this firmware does not suit this BMS.":
        "Rien n'a été envoyé : ce firmware ne convient pas à ce BMS.",
    "The BMS accepted it, but does not let this value be read back.":
        "Le BMS l'a accepté, mais ne permet pas de relire cette valeur.",
    "not given by the BMS": "non donnée par le BMS",
    "The BMS refused.": "Le BMS a refusé.",
    "This BMS does not allow it: its firmware has no such command.":
        "Ce BMS ne le permet pas : son firmware n'a pas cette commande.",
    "The BMS did not start it. Its former firmware is still running.":
        "Le BMS ne l'a pas démarrée. Son ancien firmware fonctionne toujours.",
    "Sent. The BMS did not answer, which is expected when it restarts or switches off.":
        "Envoyé. Le BMS n'a pas répondu, ce qui est normal quand il redémarre ou s'éteint.",
    "Sent, but the BMS does not answer. Check it.": "Envoyé, mais le BMS ne répond pas. Vérifie-le.",
    "Interrupted: the BMS may have no working firmware. Do not use this battery before it has been checked.":
        "Interrompu : le BMS n'a peut-être plus de firmware valable. N'utilise pas cette batterie avant de "
        "l'avoir vérifiée.",
    "The new version is running, but the BMS did not confirm the whole file. Do not use this battery before you have "
    "installed the same file again.":
        "La nouvelle version fonctionne, mais le BMS n'a pas confirmé tout le fichier. N'utilise pas cette batterie "
        "avant d'avoir réinstallé le même fichier.",
    # firmware window
    "This file is for another model than this BMS.": "Ce fichier est prévu pour un autre modèle que ce BMS.",
    "This file is for another hardware series than this BMS.":
        "Ce fichier est prévu pour une autre série de matériel que ce BMS.",
    "This version is not newer than the one in the BMS.":
        "Cette version n'est pas plus récente que celle du BMS.",
    "JK gave this file an expiry date, now past.": "JK a donné à ce fichier une date limite, dépassée.",
    "Choose a file…": "Choisir un fichier…",
    "No file chosen": "Aucun fichier choisi",
    "JK firmware": "Firmware JK",
    "Install it all the same": "L'installer quand même",
    "Install": "Installer",
    "If it is interrupted, the BMS can be left without a program. It then has to be opened to be repaired. "
    "During the update the battery is not protected.":
        "Si elle est interrompue, le BMS peut rester sans programme. Il faut alors l'ouvrir pour le réparer. "
        "Pendant la mise à jour, la batterie n'est pas protégée.",
    "Through a network converter this has never been tried on a real BMS: a USB adapter is safer.":
        "Par un convertisseur réseau, cela n'a jamais été essayé sur un vrai BMS : un adaptateur USB est plus sûr.",
    "The battery is isolated from the installation, and this computer and the wiring will not be touched":
        "La batterie est isolée de l'installation, et personne ne touchera à cet ordinateur ni au câblage",
    "In the BMS: {m}, version {v}": "Dans le BMS : {m}, version {v}",
    "In the file: {m}, version {v}, {d}": "Dans le fichier : {m}, version {v}, {d}",
    "This is not a JK firmware file, or it is damaged.":
        "Ce n'est pas un fichier de firmware JK, ou il est abîmé.",
    "Update in progress. Switch nothing off and unplug nothing.":
        "Mise à jour en cours. N'éteins rien et ne débranche rien.",
    "Close": "Fermer",
    # commands
    "Commands": "Commandes",
    "Update the firmware…": "Mettre à jour le firmware…",
    "Sending the command…": "Envoi de la commande…",
    "Set the clock": "Mettre à l'heure",
    "The clock of the BMS takes the time of this computer.": "L'horloge du BMS prend l'heure de cet ordinateur.",
    "Calibrate the voltage": "Étalonner la tension",
    "Calibrate the current": "Étalonner le courant",
    "The BMS corrects its voltage measurement. Measure at the battery terminals.":
        "Le BMS corrige sa mesure de tension. Mesure aux bornes de la batterie.",
    "The BMS corrects its current measurement. A steady current must be flowing: only the direction it flows "
    "in, charge or discharge, is corrected. Give it without a sign.":
        "Le BMS corrige sa mesure de courant. Un courant stable doit circuler : seul son sens actuel, charge ou "
        "décharge, est corrigé. Donne-le sans signe.",
    "Emergency discharge": "Décharge d'urgence",
    "The battery supplies for a while in spite of its low voltage protection. If it is already doing so, "
    "this stops it.":
        "La batterie fournit un moment malgré sa protection de tension basse. Si c'est déjà le cas, cela l'arrête.",
    "Restart the BMS": "Redémarrer le BMS",
    "The battery may be cut off while the BMS restarts.":
        "La batterie peut être coupée pendant que le BMS redémarre.",
    "Switch the BMS off": "Éteindre le BMS",
    "The battery no longer supplies nor charges, and the BMS no longer answers here. Someone has to go and "
    "wake it up.":
        "La batterie ne fournit plus et ne charge plus, et le BMS ne répond plus ici. Il faut aller le "
        "réveiller sur place.",
    "Settings for LFP": "Réglages pour LFP",
    "Settings for Li-ion": "Réglages pour Li-ion",
    "Settings for LTO": "Réglages pour LTO",
    "Every setting is replaced by JK's own for LFP, including the capacity, the number of cells and the "
    "currents. Yours are lost.":
        "Tous les réglages sont remplacés par ceux de JK pour LFP, y compris la capacité, le nombre de cellules "
        "et les courants. Les tiens sont perdus.",
    "Every setting is replaced by JK's own for Li-ion, including the capacity, the number of cells and the "
    "currents. Yours are lost. Dangerous on LFP cells, whose limits are lower.":
        "Tous les réglages sont remplacés par ceux de JK pour Li-ion, y compris la capacité, le nombre de "
        "cellules et les courants. Les tiens sont perdus. Dangereux sur des cellules LFP, dont les limites sont "
        "plus basses.",
    "Every setting is replaced by JK's own for LTO, including the capacity, the number of cells and the "
    "currents. Yours are lost.":
        "Tous les réglages sont remplacés par ceux de JK pour LTO, y compris la capacité, le nombre de cellules "
        "et les courants. Les tiens sont perdus.",
    "Back to factory state": "Retour à l'état d'usine",
    "Every setting goes back to its factory value, and the BMS restarts. Yours are lost.":
        "Tous les réglages reviennent à leur valeur d'usine, et le BMS redémarre. Les tiens sont perdus.",
    "Erase everything": "Tout effacer",
    "Settings, counters, log and calibrations are erased, and the BMS restarts. The voltage and the current "
    "then have to be calibrated again.":
        "Réglages, compteurs, journal et étalonnages sont effacés, et le BMS redémarre. Il faut ensuite "
        "réétalonner la tension et le courant.",
    # log
    "Log of the BMS": "Journal du BMS",
    "Read the log": "Lire le journal",
    "Reading the log…": "Lecture du journal…",
    "When": "Quand",
    "Event": "Événement",
    "Lowest cell": "Cellule basse",
    "Highest cell": "Cellule haute",
    "{d} ago": "il y a {d}",
    "Last events": "Derniers événements",
    "Charge": "Charge",
    "Discharge": "Décharge",
    "The log is empty.": "Le journal est vide.",
    "Event {n}": "Événement {n}",
    # names and protocols
    "Names, passwords and protocols": "Noms, mots de passe et protocoles",
    "User data 1": "Données utilisateur 1",
    "User data 2": "Données utilisateur 2",
    "Agency number": "Numéro d'agence",
    "Balancing wire resistances": "Résistances des fils d'équilibrage",
    "Connection resistances between cells": "Résistances des connexions entre cellules",
    "in alarm": "en alarme",
    "Nothing was sent: this setting has changed meanwhile.":
        "Rien n'a été envoyé : ce réglage a changé entre-temps.",
    "Nothing was sent: this value conflicts with another setting of the BMS.":
        "Rien n'a été envoyé : cette valeur est incompatible avec un autre réglage du BMS.",
    "The BMS refused. The old value is still there.": "Le BMS a refusé. L'ancienne valeur est toujours là.",
    "The BMS did not take it. The old value is still there.":
        "Le BMS ne l'a pas prise en compte. L'ancienne valeur est toujours là.",
    "The BMS now has another value than the one asked for. Check it.":
        "Le BMS a maintenant une autre valeur que celle demandée. Vérifie-la.",
    "Sent, but the BMS does not answer any more. Check the value.":
        "Envoyé, mais le BMS ne répond plus. Vérifie la valeur.",
    "Setting": "Réglage",
    "Value": "Valeur",
    "{d} d {h} h": "{d} j {h} h",
    "{h} h {m} min": "{h} h {m} min",
    # settings
    "Cell count": "Nombre de cellules",
    "Nominal capacity": "Capacité nominale",
    "Charge switch": "Interrupteur de charge",
    "Discharge switch": "Interrupteur de décharge",
    "Balancing switch": "Interrupteur d'équilibrage",
    "100 % voltage": "Tension de 100 %",
    "0 % voltage": "Tension de 0 %",
    "Requested charge voltage (RCV)": "Tension de charge demandée (RCV)",
    "Requested float voltage (RFV)": "Tension de floating demandée (RFV)",
    "Cell over-voltage": "Surtension cellule",
    "Cell over-voltage recovery": "Fin de surtension cellule",
    "Cell under-voltage": "Sous-tension cellule",
    "Cell under-voltage recovery": "Fin de sous-tension cellule",
    "Power-off voltage": "Tension d'extinction",
    "Smart sleep voltage": "Tension de veille",
    "Balancing start voltage": "Tension de début d'équilibrage",
    "Balancing trigger difference": "Écart déclenchant l'équilibrage",
    "Maximum balancing current": "Courant d'équilibrage maximal",
    "Charge over-current": "Surintensité de charge",
    "Charge over-current delay": "Délai de surintensité de charge",
    "Discharge over-current": "Surintensité de décharge",
    "Discharge over-current delay": "Délai de surintensité de décharge",
    "Charge over-temperature": "Température haute en charge",
    "Charge over-temperature recovery": "Reprise après température haute en charge",
    "Discharge over-temperature": "Température haute en décharge",
    "Discharge over-temperature recovery": "Reprise après température haute en décharge",
    "Charge under-temperature": "Température basse en charge",
    "Charge under-temperature recovery": "Reprise après température basse en charge",
    "MOS over-temperature": "Température haute des MOS",
    "MOS over-temperature recovery": "Reprise après température haute des MOS",
    "Charge over-current release": "Fin de surintensité de charge",
    "Discharge over-current release": "Fin de surintensité de décharge",
    "Short circuit delay": "Délai de court-circuit",
    "Short circuit release": "Fin de court-circuit",
    "Requested charge duration (RCV)": "Durée de charge demandée (RCV)",
    "Requested float duration (RFV)": "Durée de floating demandée (RFV)",
    "Cell connection resistance": "Résistance des connexions entre cellules",
    "Precharge duration": "Durée de précharge",
    "Smart sleep delay": "Délai avant la veille",
    "Device address": "Adresse de l'appareil",
    "Heating switch": "Interrupteur de chauffage",
    "Temperature probes ignored": "Sondes de température ignorées",
    "GPS heartbeat": "Surveillance du GPS",
    "Shared port used for RS485, not CAN": "Port partagé utilisé en RS485, pas en CAN",
    "Screen always on": "Écran toujours allumé",
    "Dedicated charger detection": "Détection du chargeur dédié",
    "Smart sleep": "Veille intelligente",
    "Parallel current limiter disabled": "Limiteur de courant parallèle désactivé",
    "Periodic data recording": "Enregistrement périodique des données",
    "Float charge mode": "Mode de charge avec floating",
    "Emergency start by button": "Démarrage d'urgence par le bouton",
    "Dry contacts blink on alarm": "Contacts secs intermittents en alarme",
    "Discharge over-current, level 2": "Surintensité de décharge, niveau 2",
    "Discharge over-current, level 3": "Surintensité de décharge, niveau 3",
    "Charge locked by GPS": "Charge verrouillée par GPS",
    "Discharge locked by GPS": "Décharge verrouillée par GPS",
    "Heating starts at (battery alarm on older firmware)":
        "Début du chauffage (alarme batterie sur ancien firmware)",
    "Heating stops at (end of alarm on older firmware)":
        "Fin du chauffage (fin d'alarme sur ancien firmware)",
    "Current range": "Plage de courant",
    "Emergency discharge duration": "Durée de la décharge d'urgence",
    "Buzzer: triggered by": "Buzzer : déclenché par",
    "Buzzer: triggers at": "Buzzer : valeur de déclenchement",
    "Buzzer: stops at": "Buzzer : valeur d'arrêt",
    "Dry contact 1: triggered by": "Contact sec 1 : déclenché par",
    "Dry contact 1: triggers at": "Contact sec 1 : valeur de déclenchement",
    "Dry contact 1: stops at": "Contact sec 1 : valeur d'arrêt",
    "Dry contact 2: triggered by": "Contact sec 2 : déclenché par",
    "Dry contact 2: triggers at": "Contact sec 2 : valeur de déclenchement",
    "Dry contact 2: stops at": "Contact sec 2 : valeur d'arrêt",
    "Data recording interval": "Intervalle d'enregistrement des données",
    # what sets off the buzzer and the dry contacts
    "Nothing": "Rien",
    "Low state of charge": "État de charge bas",
    "High state of charge": "État de charge haut",
    "Cell voltage too high": "Tension d'une cellule trop haute",
    "Any alarm": "Toute alarme",
    "Battery too cold": "Batterie trop froide",
    "Remote control": "Commande à distance",
    "MOS fault": "Défaut des MOS",
    # other readings
    "Other readings": "Autres mesures",
    "Relay": "Relais",
    "Ignition input (ACC)": "Entrée de contact (ACC)",
    "Dedicated charger": "Chargeur dédié",
    "Startup code": "Code de démarrage",
    "Voltage at C−": "Tension en C−",
    "Processor code": "Code du processeur",
    "Commands the BMS says it has": "Commandes annoncées par le BMS",
    "Hardware option": "Option matérielle",
    "Reading": "Mesure",
    "None": "Aucun",
    "Average cell, according to the BMS": "Cellule moyenne, selon le BMS",
    "Cell spread, according to the BMS": "Écart cellules, selon le BMS",
    "Highest cell, according to the BMS": "Cellule la plus haute, selon le BMS",
    "Lowest cell, according to the BMS": "Cellule la plus basse, selon le BMS",
    "Voltage, second measurement": "Tension, seconde mesure",
    "Power, according to the BMS (no sign)": "Puissance, selon le BMS (sans signe)",
    "Balancing wires in alarm": "Fils d'équilibrage en alarme",
    "User alarm code": "Code d'alarme utilisateur",
    "Emergency discharge, time left": "Décharge d'urgence, temps restant",
    "Discharge over-current, release in": "Surintensité de décharge, libération dans",
    "Discharge short circuit, release in": "Court-circuit en décharge, libération dans",
    "Charge over-current, release in": "Surintensité de charge, libération dans",
    "Charge short circuit, release in": "Court-circuit en charge, libération dans",
    "Cell under-voltage, release in": "Sous-tension cellule, libération dans",
    "Cell over-voltage, release in": "Surtension cellule, libération dans",
    "Time in this charge phase": "Temps dans cette phase de charge",
    "Heating current": "Courant de chauffage",
    "Time before sleep": "Temps avant la veille",
    "Clock of the BMS": "Horloge du BMS",
    "Entries in the BMS log": "Entrées dans le journal du BMS",
    "Time since start, fine counter": "Temps depuis l'allumage, compteur fin",
    "Last supply dip, on that counter": "Dernière chute d'alimentation, sur ce compteur",
    "Current correction factor": "Facteur de correction du courant",
    "Voltage correction factor": "Facteur de correction de la tension",
    "Charge current sensor": "Capteur de courant de charge",
    "Discharge current sensor": "Capteur de courant de décharge",
    "Balancer charge duty": "Équilibreur, taux de charge",
    "Balancer discharge duty": "Équilibreur, taux de décharge",
    "UART1 protocols offered": "Protocoles UART1 proposés",
    "UART2 protocols offered": "Protocoles UART2 proposés",
    "CAN protocols offered": "Protocoles CAN proposés",
    "UART protocol library": "Bibliothèque de protocoles UART",
    "CAN protocol library": "Bibliothèque de protocoles CAN",
    # alarms
    "Unknown alarm (bit {n})": "Alarme inconnue (bit {n})",
    "Balancing wire resistance too high": "Résistance d'un fil d'équilibrage trop élevée",
    "MOS too hot": "MOS trop chauds",
    "Cell count differs from the setting": "Nombre de cellules différent du réglage",
    "Current sensor fault": "Défaut du capteur de courant",
    "Battery voltage too high": "Tension de la batterie trop haute",
    "Charge current too high": "Courant de charge trop élevé",
    "Short circuit while charging": "Court-circuit en charge",
    "Too hot to charge": "Trop chaud pour charger",
    "Too cold to charge": "Trop froid pour charger",
    "Internal communication fault": "Défaut de communication interne",
    "Cell voltage too low": "Tension d'une cellule trop basse",
    "Battery voltage too low": "Tension de la batterie trop basse",
    "Discharge current too high": "Courant de décharge trop élevé",
    "Short circuit while discharging": "Court-circuit en décharge",
    "Too hot to discharge": "Trop chaud pour décharger",
    "Charge MOS fault": "Défaut du MOS de charge",
    "Discharge MOS fault": "Défaut du MOS de décharge",
    "GPS disconnected": "GPS déconnecté",
    "Default password still in use": "Mot de passe à changer",
    "Discharge could not start": "La décharge n'a pas pu démarrer",
    "Battery too hot": "Batterie trop chaude",
    "Temperature probe fault": "Défaut d'une sonde de température",
    "Parallel module fault": "Défaut du module parallèle",
    "Short circuit protection did not release": "La protection court-circuit ne se libère pas",
    "Discharge current too high (level 2)": "Courant de décharge trop élevé (niveau 2)",
    "Discharge current too high (level 3)": "Courant de décharge trop élevé (niveau 3)",
    "Too cold to discharge": "Trop froid pour décharger",
    "Locked remotely by GPS": "Verrouillé à distance par GPS",
    "Warning: temperature high": "Alerte : température haute",
    "Warning: temperature low": "Alerte : température basse",
    "Warning: temperatures too far apart": "Alerte : écart de température trop grand",
    "Warning: cell voltage high": "Alerte : tension de cellule haute",
    "Warning: cell voltage low": "Alerte : tension de cellule basse",
    "Warning: discharge current high": "Alerte : courant de décharge élevé",
    "Warning: charge current high": "Alerte : courant de charge élevé",
    "Warning: temperature probe fault": "Alerte : défaut d'une sonde de température",
    "Warning: charger communication lost": "Alerte : communication perdue avec le chargeur",
    "Warning: heating relay fault": "Alerte : défaut du relais de chauffage",
    "Warning: charger fault": "Alerte : défaut du chargeur",
    "Warning: heating at low temperature failed": "Alerte : échec du chauffage par temps froid",
    "Warning: heater fault": "Alerte : défaut du chauffage",
}

ALARMS = {
    0: "Balancing wire resistance too high", 1: "MOS too hot",
    2: "Cell count differs from the setting", 3: "Current sensor fault",
    5: "Battery voltage too high", 6: "Charge current too high",
    7: "Short circuit while charging", 8: "Too hot to charge", 9: "Too cold to charge",
    10: "Internal communication fault", 11: "Cell voltage too low",
    12: "Battery voltage too low", 13: "Discharge current too high",
    14: "Short circuit while discharging", 15: "Too hot to discharge", 16: "Charge MOS fault",
    17: "Discharge MOS fault", 18: "GPS disconnected", 19: "Default password still in use",
    20: "Discharge could not start", 21: "Battery too hot", 22: "Temperature probe fault",
    23: "Parallel module fault", 24: "Short circuit protection did not release",
    25: "Discharge current too high (level 2)", 26: "Discharge current too high (level 3)",
    27: "Too cold to discharge", 28: "Locked remotely by GPS",
}
WARNINGS = {
    0: "Warning: temperature high", 1: "Warning: temperature low",
    2: "Warning: temperatures too far apart", 3: "Warning: cell voltage high",
    4: "Warning: cell voltage low", 5: "Warning: discharge current high",
    6: "Warning: charge current high", 7: "Warning: temperature probe fault",
    8: "Warning: charger communication lost", 10: "Warning: heating relay fault",
    11: "Warning: charger fault", 12: "Warning: heating at low temperature failed",
    13: "Warning: heater fault",
}
TRIGGERS = [
    "Nothing", "Low state of charge", "Battery voltage too high", "Battery voltage too low",
    "Cell voltage too high", "Cell voltage too low", "Charge current too high",
    "Discharge current too high", "Battery too hot", "MOS too hot", "Any alarm", "Battery too cold",
    "Remote control", "High state of charge", "MOS fault",
]
BATTERY_TYPES = {0: "LFP", 1: "Li-ion", 2: "LTO"}
# key, name, unit, decimals ("" and None: a switch). Units that are not units:
# see KINDS in ui/pages.py.
READINGS = [
    ("published_voltage", "Voltage, second measurement", "V", 2),
    ("published_power", "Power, according to the BMS (no sign)", "W", 1),
    ("published_average", "Average cell, according to the BMS", "V", 3),
    ("published_spread", "Cell spread, according to the BMS", "V", 3),
    ("highest_cell", "Highest cell, according to the BMS", "cell", 0),
    ("lowest_cell", "Lowest cell, according to the BMS", "cell", 0),
    ("wire_alarms", "Balancing wires in alarm", "wires", 0),
    ("user_alarm", "User alarm code", "", 0),
    ("discharge_ocp_left", "Discharge over-current, release in", "s", 0),
    ("discharge_scp_left", "Discharge short circuit, release in", "s", 0),
    ("charge_ocp_left", "Charge over-current, release in", "s", 0),
    ("charge_scp_left", "Charge short circuit, release in", "s", 0),
    ("cell_uvp_left", "Cell under-voltage, release in", "s", 0),
    ("cell_ovp_left", "Cell over-voltage, release in", "s", 0),
    ("emergency_left", "Emergency discharge, time left", "s", 0),
    ("charge_phase_time", "Time in this charge phase", "s", 0),
    ("heating_current", "Heating current", "A", 2),
    ("sleep_left", "Time before sleep", "duration", 0),
    ("clock", "Clock of the BMS", "clock", 0),
    ("log_entries", "Entries in the BMS log", "", 0),
    ("uptime", "Time since start, fine counter", "s", 1),
    ("power_dip", "Last supply dip, on that counter", "s", 1),
    ("current_factor", "Current correction factor", "", 0),
    ("voltage_factor", "Voltage correction factor", "", 4),
    ("relay", "Relay", "", None),
    ("acc", "Ignition input (ACC)", "", None),
    ("special_charger", "Dedicated charger", "", None),
    ("startup_code", "Startup code", "", 0),
    ("c_minus", "Voltage at C−", "V", 0),
    ("processor_id", "Processor code", "", 0),
    ("hardware_option", "Hardware option", "text", 0),
    ("commands_offered", "Commands the BMS says it has", "protocols", 0),
    ("charge_sensor", "Charge current sensor", "mV", 0),
    ("discharge_sensor", "Discharge current sensor", "mV", 0),
    ("charge_pwm", "Balancer charge duty", "%", 0),
    ("discharge_pwm", "Balancer discharge duty", "%", 0),
    ("uart1_offered", "UART1 protocols offered", "protocols", 0),
    ("uart2_offered", "UART2 protocols offered", "protocols", 0),
    ("can_offered", "CAN protocols offered", "protocols", 0),
    ("uart_library", "UART protocol library", "", 0),
    ("can_library", "CAN protocol library", "", 0),
]
SETTINGS = [
    ("cell_count", "Cell count", "", 0),
    ("nominal_capacity", "Nominal capacity", "Ah", 0),
    ("charge_enabled", "Charge switch", "", None),
    ("discharge_enabled", "Discharge switch", "", None),
    ("balance_enabled", "Balancing switch", "", None),
    ("soc_100_v", "100 % voltage", "V", 3),
    ("soc_0_v", "0 % voltage", "V", 3),
    ("cell_rcv", "Requested charge voltage (RCV)", "V", 3),
    ("cell_rfv", "Requested float voltage (RFV)", "V", 3),
    ("rcv_time", "Requested charge duration (RCV)", "h", 1),
    ("rfv_time", "Requested float duration (RFV)", "h", 1),
    ("cell_ovp", "Cell over-voltage", "V", 3),
    ("cell_ovpr", "Cell over-voltage recovery", "V", 3),
    ("cell_uvp", "Cell under-voltage", "V", 3),
    ("cell_uvpr", "Cell under-voltage recovery", "V", 3),
    ("power_off_v", "Power-off voltage", "V", 3),
    ("smart_sleep_v", "Smart sleep voltage", "V", 3),
    ("balance_start", "Balancing start voltage", "V", 3),
    ("balance_trigger", "Balancing trigger difference", "V", 3),
    ("balance_max", "Maximum balancing current", "A", 1),
    ("charge_ocp", "Charge over-current", "A", 0),
    ("charge_ocp_delay", "Charge over-current delay", "s", 0),
    ("charge_ocp_release", "Charge over-current release", "s", 0),
    ("discharge_ocp", "Discharge over-current", "A", 0),
    ("discharge_ocp_delay", "Discharge over-current delay", "s", 0),
    ("discharge_ocp_release", "Discharge over-current release", "s", 0),
    ("short_circuit_delay", "Short circuit delay", "µs", 0),
    ("short_circuit_release", "Short circuit release", "s", 0),
    ("charge_otp", "Charge over-temperature", "°C", 0),
    ("charge_otpr", "Charge over-temperature recovery", "°C", 0),
    ("discharge_otp", "Discharge over-temperature", "°C", 0),
    ("discharge_otpr", "Discharge over-temperature recovery", "°C", 0),
    ("charge_utp", "Charge under-temperature", "°C", 0),
    ("charge_utpr", "Charge under-temperature recovery", "°C", 0),
    ("mos_otp", "MOS over-temperature", "°C", 0),
    ("mos_otpr", "MOS over-temperature recovery", "°C", 0),
    ("current_range", "Current range", "A", 0),
    ("heat_start", "Heating starts at (battery alarm on older firmware)", "°C", 0),
    ("heat_stop", "Heating stops at (end of alarm on older firmware)", "°C", 0),
    ("precharge_time", "Precharge duration", "s", 0),
    ("emergency_minutes", "Emergency discharge duration", "min", 0),
    ("smart_sleep_hours", "Smart sleep delay", "h", 0),
    ("device_address", "Device address", "", 0),
    ("switch_0", "Heating switch", "", None),
    ("switch_1", "Temperature probes ignored", "", None),
    ("switch_2", "GPS heartbeat", "", None),
    ("switch_3", "Shared port used for RS485, not CAN", "", None),
    ("switch_4", "Screen always on", "", None),
    ("switch_5", "Dedicated charger detection", "", None),
    ("switch_6", "Smart sleep", "", None),
    ("switch_7", "Parallel current limiter disabled", "", None),
    ("switch_8", "Periodic data recording", "", None),
    ("switch_9", "Float charge mode", "", None),
    ("switch_10", "Emergency start by button", "", None),
    ("switch_11", "Dry contacts blink on alarm", "", None),
    ("switch_12", "Discharge over-current, level 2", "", None),
    ("switch_13", "Discharge over-current, level 3", "", None),
    ("switch_14", "Charge locked by GPS", "", None),
    ("switch_15", "Discharge locked by GPS", "", None),
    ("record_every", "Data recording interval", "s", 0),
    ("buzzer_trigger", "Buzzer: triggered by", "trigger", 0),
    ("buzzer_from", "Buzzer: triggers at", "", 0),
    ("buzzer_until", "Buzzer: stops at", "", 0),
    ("dry1_trigger", "Dry contact 1: triggered by", "trigger", 0),
    ("dry1_from", "Dry contact 1: triggers at", "", 0),
    ("dry1_until", "Dry contact 1: stops at", "", 0),
    ("dry2_trigger", "Dry contact 2: triggered by", "trigger", 0),
    ("dry2_from", "Dry contact 2: triggers at", "", 0),
    ("dry2_until", "Dry contact 2: stops at", "", 0),
]
NAMING = [
    ("bluetooth_name", "Bluetooth name", "text", 0),
    ("bluetooth_password", "Bluetooth password", "text", 0),
    ("settings_password", "Settings password", "text", 0),
    ("user_data", "User data 1", "text", 0),
    ("user_data_2", "User data 2", "text", 0),
    ("made_on", "Made on", "day", 0),
    ("agency", "Agency number", "", 0),
    ("uart1_protocol", "UART1 protocol", "uart", 0),
    ("uart2_protocol", "UART2 protocol", "uart", 0),
    ("can_protocol", "CAN protocol", "can", 0),
]
OFFSETS = [(f"wire_offset_{n}", "Cell {n}", "mΩ", 3) for n in range(1, 33)]
# JK's names, without their translation mistakes; the number is what counts.
CHOICES = {
    "uart": [
        "4G/GPS", "JK BMS RS485 Modbus V1.0", "NIU U", "China Tower V1.1", "PACE RS485 Modbus V1.3",
        "Pylontech RS485 V3.5", "Growatt RS485 1xSxxP ESS 2.01", "Voltronic Power RS485 2020-03-25",
        "China Tower V2.0", "SRNE RS485 Modbus V1.3", "JK BMS display V2.0", "Custom 1", "Custom 2",
        "JK BMS RS485 Modbus V1.0 (9600)", "Pylontech RS485 V3.5 (9600)", "JK storage display V1.0",
        "JK LIN V1.0", "RS485 17", "RS485 18", "RS485 19", "RS485 20",
    ],
    "can": [
        "JK BMS V2.0 (250k)", "Deye V1.0", "Pylontech V1.2", "Growatt REV05", "Victron 2017-07-17",
        "Megarevo", "JK BMS V2.0 (500k)", "INVT V1.02", "GoodWe EX/EM/S-BP/BP", "SMA V1.0",
        "MUST PV1800F V1.04.04", "Luxpowertek V01", "Custom 1", "Custom 2", "CAN 14", "CAN 15",
        "CAN 16", "CAN 17", "CAN 18", "CAN 19", "CAN 20",
    ],
    "trigger": TRIGGERS,
}
COMMANDS = {
    "set_clock": ("Set the clock", "The clock of the BMS takes the time of this computer."),
    "calibrate_voltage": (
        "Calibrate the voltage",
        "The BMS corrects its voltage measurement. Measure at the battery terminals."),
    "calibrate_current": (
        "Calibrate the current",
        ("The BMS corrects its current measurement. A steady current must be flowing: only the direction it "
        "flows in, charge or discharge, is corrected. Give it without a sign.")),
    "emergency": (
        "Emergency discharge",
        ("The battery supplies for a while in spite of its low voltage protection. If it is already doing so, "
        "this stops it.")),
    "restart": ("Restart the BMS", "The battery may be cut off while the BMS restarts."),
    "power_off": (
        "Switch the BMS off",
        ("The battery no longer supplies nor charges, and the BMS no longer answers here. Someone has to go "
        "and wake it up.")),
    "lfp": (
        "Settings for LFP",
        ("Every setting is replaced by JK's own for LFP, including the capacity, the number of cells and the "
        "currents. Yours are lost.")),
    "li_ion": (
        "Settings for Li-ion",
        ("Every setting is replaced by JK's own for Li-ion, including the capacity, the number of cells and "
        "the currents. Yours are lost. Dangerous on LFP cells, whose limits are lower.")),
    "lto": (
        "Settings for LTO",
        ("Every setting is replaced by JK's own for LTO, including the capacity, the number of cells and the "
        "currents. Yours are lost.")),
    "factory_reset": (
        "Back to factory state",
        "Every setting goes back to its factory value, and the BMS restarts. Yours are lost."),
    "erase_data": (
        "Erase everything",
        ("Settings, counters, log and calibrations are erased, and the BMS restarts. The voltage and the "
        "current then have to be calibrated again.")),
}
EVENTS = {
    1: ("Started", "Démarrage"), 2: ("Switched off", "Extinction"),
    3: ("Charge switched off (application)", "Charge coupée (application)"),
    4: ("Charge switched on (application)", "Charge activée (application)"),
    5: ("Discharge switched off (application)", "Décharge coupée (application)"),
    6: ("Discharge switched on (application)", "Décharge activée (application)"),
    7: ("Charge switched off (remote)", "Charge coupée (à distance)"),
    8: ("Charge switched on (remote)", "Charge activée (à distance)"),
    9: ("Discharge switched off (remote)", "Décharge coupée (à distance)"),
    10: ("Discharge switched on (remote)", "Décharge activée (à distance)"),
    11: ("MOS too hot", "MOS trop chauds"), 12: ("MOS too hot: over", "MOS trop chauds : fin"),
    13: ("Current sensor fault", "Défaut du capteur de courant"),
    14: ("Current sensor fault: over", "Défaut du capteur de courant : fin"),
    15: ("Internal communication fault", "Défaut de communication interne"),
    16: ("Internal communication fault: over", "Défaut de communication interne : fin"),
    17: ("Cell voltage too high", "Tension d'une cellule trop haute"),
    18: ("Cell voltage too high: over", "Tension d'une cellule trop haute : fin"),
    19: ("Battery voltage too high", "Tension de la batterie trop haute"),
    20: ("Battery voltage too high: over", "Tension de la batterie trop haute : fin"),
    21: ("Charge current too high", "Courant de charge trop élevé"),
    22: ("Charge current too high: over", "Courant de charge trop élevé : fin"),
    23: ("Short circuit while charging", "Court-circuit en charge"),
    24: ("Short circuit while charging: over", "Court-circuit en charge : fin"),
    25: ("Too hot to charge", "Trop chaud pour charger"),
    26: ("Too hot to charge: over", "Trop chaud pour charger : fin"),
    27: ("Too cold to charge", "Trop froid pour charger"),
    28: ("Too cold to charge: over", "Trop froid pour charger : fin"),
    29: ("Cell voltage too low", "Tension d'une cellule trop basse"),
    30: ("Cell voltage too low: over", "Tension d'une cellule trop basse : fin"),
    31: ("Battery voltage too low", "Tension de la batterie trop basse"),
    32: ("Battery voltage too low: over", "Tension de la batterie trop basse : fin"),
    33: ("Discharge current too high", "Courant de décharge trop élevé"),
    34: ("Discharge current too high: over", "Courant de décharge trop élevé : fin"),
    35: ("Short circuit while discharging", "Court-circuit en décharge"),
    36: ("Short circuit while discharging: over", "Court-circuit en décharge : fin"),
    37: ("Too hot to discharge", "Trop chaud pour décharger"),
    38: ("Too hot to discharge: over", "Trop chaud pour décharger : fin"),
    39: ("Restarted by its watchdog", "Redémarré par son chien de garde"),
    40: ("Short circuit while discharging, level 2", "Court-circuit en décharge, niveau 2"),
    41: ("Emergency discharge started", "Décharge d'urgence démarrée"),
    42: ("Emergency discharge stopped", "Décharge d'urgence arrêtée"),
    43: ("Emergency discharge ended by itself", "Décharge d'urgence terminée d'elle-même"),
    44: ("Switched off (application)", "Éteint (application)"),
    45: ("Switched off (button)", "Éteint (bouton)"),
    46: ("Discharge could not start", "La décharge n'a pas pu démarrer"),
    47: ("Switched off (RS485)", "Éteint (RS485)"),
    48: ("Charge switched off (CAN)", "Charge coupée (CAN)"),
    49: ("Charge switched on (CAN)", "Charge activée (CAN)"),
    50: ("Discharge switched off (CAN)", "Décharge coupée (CAN)"),
    51: ("Discharge switched on (CAN)", "Décharge activée (CAN)"),
    52: ("Charge switched off (RS485)", "Charge coupée (RS485)"),
    53: ("Charge switched on (RS485)", "Charge activée (RS485)"),
    54: ("Discharge switched off (RS485)", "Décharge coupée (RS485)"),
    55: ("Discharge switched on (RS485)", "Décharge activée (RS485)"),
    56: ("Smart sleep", "Veille intelligente"),
    57: ("Charge MOS fault", "Défaut du MOS de charge"),
    58: ("Discharge MOS fault", "Défaut du MOS de décharge"),
    59: ("Clock set", "Mise à l'heure"),
    60: ("Cell count differs from the setting", "Nombre de cellules différent du réglage"),
    61: ("Emergency discharge started (button)", "Décharge d'urgence démarrée (bouton)"),
    62: ("Emergency discharge stopped (button)", "Décharge d'urgence arrêtée (bouton)"),
    63: ("Heating forced (button)", "Chauffage forcé (bouton)"),
    64: ("Discharge current too high (level 2)", "Courant de décharge trop élevé (niveau 2)"),
    65: ("Discharge current too high (level 3)", "Courant de décharge trop élevé (niveau 3)"),
    66: ("Short circuit protection did not release", "La protection court-circuit ne se libère pas"),
    67: ("JK settings for Li-ion", "Réglages JK pour Li-ion"),
    68: ("JK settings for LFP", "Réglages JK pour LFP"),
    69: ("JK settings for LTO", "Réglages JK pour LTO"),
    70: ("Emergency discharge started (remote)", "Décharge d'urgence démarrée (à distance)"),
    71: ("Emergency discharge stopped (remote)", "Décharge d'urgence arrêtée (à distance)"),
    72: ("Too cold to discharge", "Trop froid pour décharger"),
    73: ("Too cold to discharge: over", "Trop froid pour décharger : fin"),
}
LABELS = {key: name for key, name, *_ in SETTINGS + NAMING}


def system_language() -> str:
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(name):
            return "fr" if os.environ[name].startswith("fr") else "en"
    return "fr" if (locale.getlocale()[0] or "").startswith("fr") else "en"


LANGUAGES = [("system", "Like the system"), ("en", "English"), ("fr", "Français")]
language = system_language()


def use(wanted: str) -> None:
    """Speak this language from now on: "en", "fr", or the one of the system."""
    global language
    language = wanted if wanted in ("en", "fr") else system_language()


def t(text: str, **values) -> str:
    chosen = FRENCH.get(text, text) if language == "fr" else text
    return chosen.format(**values) if values else chosen


def setting_name(key: str) -> str:
    if key.startswith("wire_offset_"):
        return f"{t('Cell connection resistance')} {key.removeprefix('wire_offset_')}"
    return t(LABELS[key])


def choice(names: str, value: int) -> str:
    known = CHOICES[names]
    if value >= len(known):
        return str(value)
    return t(known[value]) if names == "trigger" else f"{value} – {known[value]}"


def event(code: int) -> str:
    """What JK calls the codes of its log."""
    if code in EVENTS:
        return EVENTS[code][language == "fr"]
    for first, text in ((100, "Cell voltage too high"), (200, "Cell voltage too low")):
        if first <= code < first + 32:
            return f"{t(text)} ({t('Cell {n}', n=code - first + 1)})"
    return t("Event {n}", n=code)


def number(value: float | None, unit: str = "", decimals: int = 0, signed: bool = False) -> str:
    """A figure with its unit, or a dash when it is not known."""
    if value is None:
        return "–"
    value = round(value, decimals) + 0.0  # + 0.0 turns -0.0 into 0.0
    text = f"{value:{'+' if signed and value else ''},.{decimals}f}"
    if language == "fr":
        text = text.replace(",", "\u202f").replace(".", ",")
    text = text.replace("-", "\u2212")
    return f"{text}\u00a0{unit}" if unit else text


def duration(seconds: float | None) -> str:
    if seconds is None:
        return "–"
    minutes = int(seconds) // 60
    if minutes >= 24 * 60:
        return t("{d} d {h} h", d=minutes // 1440, h=minutes % 1440 // 60)
    return t("{h} h {m} min", h=minutes // 60, m=minutes % 60)


def moment(seconds: int | None) -> str:
    """The clock of a board, which counts from 2020 in whatever time it was set to."""
    if not seconds:
        return "–"
    when = datetime.datetime(2020, 1, 1) + datetime.timedelta(seconds=seconds)
    return when.strftime("%d/%m/%Y %H:%M" if language == "fr" else "%Y-%m-%d %H:%M")


def day(yymmdd: str | None) -> str:
    try:
        when = datetime.datetime.strptime(yymmdd or "", "%y%m%d")
    except ValueError:
        return yymmdd or "–"
    return when.strftime("%d/%m/%Y" if language == "fr" else "%Y-%m-%d")


def ranges(mask: int, first: int) -> str:
    """The bits that are set, numbered from ``first``: 0–3, 8."""
    runs: list[list[int]] = []
    for n in (first + bit for bit in range(mask.bit_length()) if mask >> bit & 1):
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}–{b}" for a, b in runs) or t("None")
