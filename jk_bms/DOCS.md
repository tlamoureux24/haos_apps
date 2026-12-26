# JK BMS

[Français](#francais) | [English](#english)

<a id="francais"></a>

## Français

JK BMS lit tes batteries en RS485, à travers un convertisseur réseau, et crée
leurs entités dans Home Assistant par MQTT.

- **Lecture seule** : activé par défaut. Désactive-le pour modifier les
  réglages et envoyer des commandes, puis redémarre l'app.
- **Canaux** : une entrée par canal du convertisseur (serveur TCP transparent,
  115200 bauds, 8N1). `direct` pour le port d'un seul BMS, `bus` pour la ligne
  entre les BMS, sur laquelle rien n'est jamais émis.
- Il faut l'app Mosquitto broker et l'intégration MQTT.
- N'utilise pas un autre programme en même temps sur un canal de l'app.
- Dans Home Assistant, les boutons dangereux et les calibrations sont
  désactivés, car aucune confirmation n'y est demandée. La page de l'app les
  propose, avec confirmation.
- Les mots de passe, le journal du BMS et la mise à jour du firmware ne sont
  que dans la page de l'app.

Documentation française complète :
[README.fr.md](https://github.com/tlamoureux24/haos_apps/blob/main/jk_bms/README.fr.md)

---

<a id="english"></a>

## English

JK BMS reads your batteries over RS485, through a network converter, and
creates their entities in Home Assistant through MQTT.

- **Read only**: on by default. Turn it off to change settings and send
  commands, then restart the app.
- **Channels**: one entry per channel of the converter (transparent TCP server,
  115200 baud, 8N1). `direct` for the port of one BMS, `bus` for the line
  between the BMS, on which nothing is ever sent.
- The Mosquitto broker app and the MQTT integration are needed.
- Do not use another program at the same time on a channel of the app.
- In Home Assistant, dangerous buttons and calibrations are disabled, since no
  confirmation is asked there. The page of the app offers them, with a
  confirmation.
- The passwords, the log of the BMS and the firmware update are only in the
  page of the app.

Complete English documentation:
[README.md](https://github.com/tlamoureux24/haos_apps/blob/main/jk_bms/README.md)
