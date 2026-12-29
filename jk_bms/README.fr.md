# JK BMS

Documentation : [English](README.md) | [Français](README.fr.md)

Cette app Home Assistant lit les batteries à BMS JK en RS485, à travers un
convertisseur réseau, et crée leurs entités dans Home Assistant. Si tu
l'autorises, elle modifie aussi leurs réglages et leur envoie des commandes.

C'est un projet indépendant, sans lien avec JK (Jikong).

> **Expérimentale.** Son code de lecture et d'écriture vient de
> [JK BMS Native Linux](https://github.com/tlamoureux24/jkbms-native-linux),
> dont le README dit ce qui a été essayé sur de vraies batteries. Avec cette
> app, seule la lecture a été essayée sur de vrais BMS : deux PB2A16S20P
> (firmware 15.39, maintenant 15.41) à travers un convertisseur Waveshare, en
> lecture seule, pendant 24 heures sans coupure visible. Les mesures et les
> réglages correspondaient à ceux lus en Bluetooth. Il n'y a eu pendant ce temps ni
> alarme, ni équilibrage, ni charge complète. Les modifications, les commandes
> et la mise à jour du firmware n'ont été essayées que sur des BMS simulés.

## Prérequis

- Des BMS JK qui parlent le protocole « JK BMS RS485 Modbus V1.0 »
  (protocole UART1 numéro 1), comme la série PB.
- Un convertisseur RS485 vers Ethernet, un canal par BMS. Chaque canal est un
  serveur TCP en mode transparent, à 115200 bauds, 8N1. Les adaptateurs USB ne
  sont pas pris en charge.
- L'app **Mosquitto broker** et l'intégration MQTT.

## Mode lecture seule

Le commutateur **Lecture seule** de l'onglet Configuration est activé par
défaut.

| | Lecture seule activée | Lecture seule désactivée |
| --- | --- | --- |
| Mesures, réglages, journal du BMS | lus | lus |
| Réglages dans Home Assistant | capteurs | nombres, interrupteurs, listes et textes modifiables |
| Commandes (heure, redémarrage, calibration…) | absentes | disponibles |
| Mise à jour du firmware | refusée | disponible dans la page |

Il s'applique là où les octets sortent de l'app, pas seulement à l'écran : en
lecture seule, les seules demandes qui peuvent partir sont des lectures.
Redémarre l'app après avoir changé le commutateur ; Home Assistant remplace
alors les entités de lui-même.

## Canaux

| Mode | Branché sur | Ce que fait l'app |
| --- | --- | --- |
| `direct` | le port RS485 d'un seul BMS | elle le lit et, si c'est autorisé, le modifie |
| `bus` | la ligne entre les BMS en parallèle | elle écoute seulement : rien n'est jamais émis |

Un canal `bus` est facultatif. Il ne donne pas tout, mais prend le relais quand
le canal direct d'une batterie est perdu, sur le même appareil Home Assistant.

Un seul programme à la fois peut interroger un BMS. N'en utilise pas un autre,
comme JK BMS Native Linux ou le logiciel JK, sur un canal dont cette app se
sert.

## Installation

1. Installe **JK BMS** depuis ce dépôt.
2. Dans l'onglet Configuration, ajoute une entrée par canal, par exemple :

   ```yaml
   read_only: true
   channels:
     - name: Batterie A
       host: 192.0.2.22
       port: 4196
       mode: direct
     - name: Batterie B
       host: 192.0.2.23
       port: 4196
       mode: direct
     - host: 192.0.2.21
       port: 4196
       mode: bus
   update_interval: 5
   entity_language: fr
   log_level: info
   ```

3. Démarre l'app, puis ouvre sa page. La recherche de chaque batterie prend une
   dizaine de secondes.

## Configuration

| Option | Défaut | Rôle |
| --- | --- | --- |
| `read_only` | `true` | Activé, rien ne peut être modifié dans les batteries. |
| `channels` | vide | Canaux du convertisseur : `name` (facultatif), `host`, `port`, `mode` (`direct` ou `bus`). |
| `update_interval` | `5` | Secondes entre deux mises à jour dans Home Assistant, de 1 à 60. Les alarmes sont envoyées aussitôt. |
| `entity_language` | `en` | Langue des noms d'entités : `en` ou `fr`. La page suit le navigateur. |
| `log_level` | `info` | Niveau de détail du journal. |

## Dans Home Assistant

Chaque batterie est un appareil ; un dernier donne le total des batteries,
branchées en parallèle.

Home Assistant ne demande aucune confirmation quand on appuie sur un bouton.
Les boutons qui peuvent couper le courant ou perdre des réglages (redémarrage,
extinction, réglages par type de cellule, retour à l'état d'usine, tout
effacer) et les calibrations sont donc créés **désactivés**. La page de l'app
les propose tous, avec une confirmation.

Chaque modification est comparée aux limites documentées par JK et aux autres
réglages, envoyée, puis relue sur le BMS. Une modification refusée laisse
l'entité à sa vraie valeur, et la raison est dans l'onglet Activité.

## Seulement dans la page

- **Les mots de passe du BMS** : tout client MQTT pourrait les lire, ils ne
  sont donc jamais publiés. La page les affiche à la demande, et le note dans
  l'activité.
- **Le journal du BMS**, lu à la demande.
- **La mise à jour du firmware.** Elle n'a **jamais été essayée sur un vrai
  BMS** à travers un convertisseur réseau. Si elle est interrompue, le BMS peut
  rester sans programme, et la batterie n'est pas protégée pendant ce temps.
  Isole d'abord la batterie, et n'arrête ni ne mets à jour l'app ou Home
  Assistant. Un adaptateur USB avec JK BMS Native Linux est plus sûr. Aucun
  firmware n'est fourni.

## Permissions et vie privée

- `services: mqtt` : l'adresse et les identifiants du broker, donnés par le
  Supervisor. L'app n'utilise ni le reste de l'API Supervisor, ni l'API Home
  Assistant.
- Aucun port ouvert : la page n'est accessible que par Ingress, aux
  administrateurs.
- Un seul processus, sans shell, capacité ni fichier temporaire. Son profil
  AppArmor autorise Python, l'app, `options.json` et son journal d'activité, et
  les connexions réseau. Il refuse tout le reste.
- Rien n'est envoyé sur Internet.
- `/data/jk_bms.db` garde l'activité : 30 jours, 10 000 entrées au plus. Il fait
  partie des sauvegardes Home Assistant.

## Licence

Le code de `app/jkbms_native` vient de JK BMS Native Linux, sous licence
[EUPL-1.2](app/jkbms_native/LICENSE). Le reste est sous la licence de ce dépôt.
