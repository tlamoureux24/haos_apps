# Veille sécurité (Security Watch)

Documentation : [Français](README.fr.md) | [English](README.md)

Cette App Home Assistant surveille les avis de sécurité publiés et t'alerte
quand une faille **grave** touche **ton** installation, avec ce qu'il faut
faire. Elle ne fait qu'alerter : elle n'arrête, ne reconfigure et ne met à jour
rien.

## Ce qu'elle surveille

| Source | Couvre | Grave quand |
| --- | --- | --- |
| [Avis nginx.org](https://nginx.org/en/security_advisories.html) | le nginx embarqué dans Nginx Proxy Manager (OpenResty `X.Y.Z.N` embarque nginx `X.Y.Z`) | CVSS ≥ 7,0, lu dans la fiche CVE sur cve.org |
| [Avis Home Assistant](https://github.com/home-assistant/core/security/advisories) | Home Assistant Core, Supervisor et OS, et l'app compagnon Android | gravité haute ou critique |
| Fiches [NVD](https://nvd.nist.gov/) qui citent Nginx Proxy Manager | Nginx Proxy Manager lui-même (il ne publie pas d'avis GitHub) | CVSS ≥ 7,0 |

Toutes les heures par défaut, l'App lit les trois sources et les compare aux
versions installées, lues dans le Supervisor et dans l'App Nginx Proxy Manager.

### Seulement ce qui te touche vraiment

Un avis nginx n'alerte que si les trois conditions sont réunies :

1. la version de nginx embarquée dans NPM est dans la plage touchée ;
2. son score CVSS est d'au moins 7,0 (un avis sans score publié compte comme
   grave) ;
3. NPM utilise vraiment la fonction touchée, par exemple `http2 on` pour une
   faille HTTP/2, ou un Stream configuré pour une faille du module stream.

L'App Nginx Proxy Manager (`2.17.1-3` ou plus) écrit les informations du point
3 dans `/share/security_watch/npm_info.json` : versions, modules compilés et
noms des fonctions nginx utilisées, jamais leurs valeurs. Une faille du cœur de
nginx, ou d'une fonction que l'App ne sait pas lire, compte toujours comme
utilisée.

Un avis Home Assistant alerte quand la version installée est dans la plage
touchée. Les avis HA donnent souvent les plages en texte libre : quand elle est
illisible, l'App envoie un seul avis « à vérifier » pour un avis publié dans
les 30 derniers jours.

La version de l'app compagnon Android n'est pas visible par Home Assistant (le
`sw_version` de l'appareil est la version d'Android). Un avis Android grave
publié dans les 30 derniers jours envoie donc un seul message qui indique la
version corrigée. Les avis iOS sont ignorés.

## Messages

| Quand | Message |
| --- | --- |
| Tu deviens exposé | Alerte avec l'avis, ta version, la parade et la version corrigée |
| Toujours exposé après 24 h | Rappel quotidien |
| La parade est appliquée (par exemple HTTP/2 décoché) | « Plus exposé », et tu restes informé jusqu'au correctif |
| NPM est arrêté | « Plus exposé » : la faille n'est plus joignable depuis Internet |
| La version corrigée est installée | « Corrigé », avec « tu peux réactiver HTTP/2 » ou « tu peux relancer NPM » quand c'est le cas |
| Une source ne répond plus depuis 1 h | « Source muette » : ce qu'elle publie n'est plus surveillé |
| La source répond de nouveau | « Source rétablie » |

Quand une faille n'a pas de réglage à couper (cœur de nginx, Home Assistant
sans correctif), l'alerte conseille d'arrêter Nginx Proxy Manager jusqu'au
correctif ; un VPN vers la maison reste disponible en attendant.

Une faille grave de Home Assistant **Core** conseille de mettre à jour tout de
suite et, en attendant, d'arrêter Nginx Proxy Manager : Home Assistant est
joint depuis Internet par NPM, l'arrêter coupe cet accès le temps de la mise à
jour. NPM arrêté compte comme parade appliquée : les rappels s'arrêtent, et le
message « corrigé » te dit de relancer NPM. Les failles du Supervisor et de
l'OS conseillent seulement la mise à jour. L'App n'arrête jamais NPM
elle-même.

Un avis qui ne te touche pas est seulement journalisé. Chaque avis n'alerte
qu'une fois et son état est gardé dans `/data/state.json` : un redémarrage ne
répète pas les alertes. Un message qui n'a pu partir sur aucun canal est
renvoyé à la vérification suivante.

## Installation

1. Mets à jour l'App **Nginx Proxy Manager** en `2.17.1-3` ou plus, pour
   qu'elle écrive son fichier d'informations.
2. Installe **Security Watch** depuis ce dépôt.
3. Renseigne les services de notification, puis démarre l'App.

## Configuration

| Option | Défaut | Rôle |
| --- | --- | --- |
| `notify_services` | vide | Services `notify` sans le préfixe `notify.`, par exemple `mobile_app_galaxy_s25` et `gmail`. Les notifications `mobile_app_*` partent en priorité haute. |
| `persistent_notification` | `true` | Crée aussi une notification Home Assistant. |
| `language` | `fr` | Langue des alertes : `fr` ou `en`. |
| `check_interval_minutes` | `60` | Intervalle de vérification. |
| `source_alert_minutes` | `60` | Alerte quand une source est muette depuis ce délai. |
| `reminder_hours` | `24` | Intervalle de rappel tant que tu es exposé. |
| `min_cvss` | `7.0` | CVSS minimum pour nginx et NPM. |
| `min_github_severity` | `high` | Gravité minimum des avis Home Assistant. |
| `npm_app_slug` | vide | Slug de l'App Nginx Proxy Manager ; vide pour utiliser celle installée depuis le même dépôt que cette App. |
| `log_level` | `info` | Verbosité du journal. |

L'App n'a pas de page web : tout est dans son journal, avec une ligne de bilan
par vérification et une ligne par notification.

## Permissions et confidentialité

- `hassio_api` : lire les versions de Core, Supervisor et OS, son propre slug et
  l'état de l'App Nginx Proxy Manager, uniquement par des appels `.../info`.
  L'App ne fait aucun autre appel au Supervisor.
- `homeassistant_api` : appeler `notify` et `persistent_notification`.
- `/share` : en lecture seule, pour le fichier d'informations de NPM. Le profil
  AppArmor n'autorise que ce fichier.
- HTTPS sortant vers nginx.org, cveawg.mitre.org, api.github.com et
  services.nvd.nist.gov. Aucune donnée sur ton installation n'est envoyée :
  l'App ne fait que télécharger des avis publics.
- Aucun secret n'est nécessaire ni stocké.

## Limites

- L'App dépend de la publication des avis : elle ne voit pas une faille avant
  sa divulgation.
- La correspondance des versions et des fonctions est automatique ; lis l'avis
  avant d'agir sur une alerte.
- La limite de la NVD sans clé API (5 requêtes par 30 secondes) est bien
  au-dessus d'une requête par heure.
