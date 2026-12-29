"use strict";
// French for the page itself; the names of the readings and settings come from the app.
const PAGE_FRENCH = {
  "Overview": "Vue d'ensemble", "Activity": "Activité", "Channels": "Canaux", "Channel": "Canal", "State": "État",
  "Read only": "Lecture seule", "Changes allowed": "Modifications autorisées",
  "Read only mode: nothing can be changed. It is turned off in the Configuration tab of the app.":
    "Mode lecture seule : rien ne peut être modifié. Il se désactive dans l'onglet Configuration de l'app.",
  "No channel is configured. Add those of your converter in the Configuration tab of the app.":
    "Aucun canal n'est configuré. Ajoutez ceux de votre convertisseur dans l'onglet Configuration de l'app.",
  "No battery has answered yet.": "Aucune batterie n'a encore répondu.",
  "Not connected to MQTT: Home Assistant does not receive the values.":
    "Non connecté à MQTT : Home Assistant ne reçoit pas les valeurs.",
  "The app does not answer.": "L'app ne répond pas.",
  "One BMS": "Un BMS", "Bus, listened only": "Bus, écoute seule", "Change": "Modifier", "Language": "Langue",
  "Light theme": "Thème clair", "Dark theme": "Thème sombre", "Show": "Afficher", "Hide": "Masquer",
  "waiting": "en attente", "listening": "à l'écoute", "unknown_traffic": "trafic inconnu", "scanning": "recherche",
  "asking": "en lecture", "nobody": "aucun BMS ne répond", "lost": "connexion perdue",
  "Unknown battery.": "Batterie inconnue.",
  "Locked: another master is asking on this channel. Unplug the link to the other BMS, then restart this app.":
    "Verrouillé : un autre maître interroge sur ce canal. Débranchez la liaison avec l'autre BMS, puis redémarrez cette app.",
  "Locked: several BMS answer on this channel. It must lead to a single one, on its own port.":
    "Verrouillé : plusieurs BMS répondent sur ce canal. Il doit mener à un seul, sur son propre port.",
  "Locked: the BMS does not answer any more.": "Verrouillé : le BMS ne répond plus.",
  "With this version, the BMS will lose ALL its settings: it does not accept its present heating temperatures, and replaces everything by JK's own settings for LTO cells: 40 Ah, 2.7 V per cell. Write yours down first, also unplug the CAN cable of the inverter, and put them all back before using the battery again.":
    "Avec cette version, le BMS va perdre TOUS ses réglages : il n'accepte pas ses températures de chauffage actuelles et remplace tout par les réglages de JK pour des cellules LTO : 40 Ah, 2,7 V par cellule. Notez d'abord les vôtres, débranchez aussi le câble CAN de l'onduleur, et remettez-les tous avant de réutiliser la batterie.",
  "The new version is running, but the BMS did not confirm the whole file. Do not use this battery before you have installed the same file again.":
    "La nouvelle version fonctionne, mais le BMS n'a pas confirmé tout le fichier. N'utilisez pas cette batterie avant d'avoir réinstallé le même fichier.",
  "Check all its settings before using the battery again.": "Vérifiez tous ses réglages avant de réutiliser la batterie.",
  "Nothing was sent: this battery is only heard on the bus, where nothing may be sent.":
    "Rien n'a été envoyé : cette batterie n'est entendue que sur le bus, où rien ne doit être émis.",
  "Nothing was sent: the BMS is not ready for a change. Try again in a moment.":
    "Rien n'a été envoyé : le BMS n'est pas prêt pour une modification. Réessayez dans un instant.",
  "Nothing was sent: a firmware update is in progress.": "Rien n'a été envoyé : une mise à jour est en cours.",
  "Choose the file again.": "Choisissez à nouveau le fichier.",
  "Nothing was sent: this value is not valid.": "Rien n'a été envoyé : cette valeur n'est pas valide.",
  "Home Assistant must not stop, update or back up this app meanwhile, nor be restarted.":
    "Pendant ce temps, Home Assistant ne doit ni arrêter, ni mettre à jour cette app, ni être redémarré.",
  "The battery is isolated from the installation, and neither the converter nor the wiring will be touched":
    "La batterie est isolée de l'installation, et ni le convertisseur ni le câblage ne seront touchés",
  "Update in progress": "Mise à jour en cours", "All": "Tout", "Older": "Plus ancien", "Newest": "Plus récent",
  "Nothing yet.": "Rien pour l'instant.", "app": "App", "battery": "Batteries", "change": "Modifications",
  "security": "Sécurité", "Battery": "Batterie", "Type": "Catégorie", "By": "Par",
  "app_started": "App démarrée", "app_stopping": "Arrêt de l'app", "channel_lost": "Canal perdu",
  "channel_back": "Canal retrouvé", "mqtt_connected": "Connectée à MQTT", "mqtt_lost": "MQTT perdu",
  "read_only_on": "Mode lecture seule activé", "read_only_off": "Mode lecture seule désactivé",
  "refused_read_only": "Refusé : lecture seule", "passwords_shown": "Mots de passe affichés",
  "battery_found": "Batterie trouvée", "battery_lost": "Batterie muette", "battery_back": "Batterie retrouvée",
  "alarm_raised": "Alarme", "alarm_cleared": "Fin d'alarme", "warning_raised": "Avertissement",
  "warning_cleared": "Fin d'avertissement", "setting_changed": "Réglage", "command_sent": "Commande",
  "log_read": "Journal du BMS lu", "firmware_sent": "Firmware", "refused": "Refusé",
};
const PAGE_ENGLISH = {
  "waiting": "waiting", "listening": "listening", "unknown_traffic": "unknown traffic", "scanning": "searching",
  "asking": "reading", "nobody": "no BMS answers", "lost": "connection lost", "app": "App", "battery": "Batteries",
  "change": "Changes", "security": "Security", "app_started": "App started", "app_stopping": "App stopping",
  "channel_lost": "Channel lost", "channel_back": "Channel back", "mqtt_connected": "Connected to MQTT",
  "mqtt_lost": "MQTT lost", "read_only_on": "Read only mode on", "read_only_off": "Read only mode off",
  "refused_read_only": "Refused: read only", "passwords_shown": "Passwords shown", "battery_found": "Battery found",
  "battery_lost": "Battery silent", "battery_back": "Battery back", "alarm_raised": "Alarm",
  "alarm_cleared": "Alarm over", "warning_raised": "Warning", "warning_cleared": "Warning over",
  "setting_changed": "Setting", "command_sent": "Command", "log_read": "BMS log read", "firmware_sent": "Firmware",
  "refused": "Refused",
};
