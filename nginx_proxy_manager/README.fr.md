# Nginx Proxy Manager pour Home Assistant

Documentation : [Français](README.fr.md) | [English](README.md)

Cette App Home Assistant est volontairement une enveloppe très fine autour de
l'image Docker officielle
[Nginx Proxy Manager](https://github.com/NginxProxyManager/nginx-proxy-manager).
Elle ne crée aucun fork, ne modifie, n'ajoute et ne retire aucune fonctionnalité
de NPM.

Elle ajoute uniquement les éléments nécessaires au Supervisor :

- les métadonnées Home Assistant et les ports standards 80, 81 et 443 ;
- la persistance des données NPM dans `/data` ;
- la persistance de Let's Encrypt dans `/data/letsencrypt` ;
- une sauvegarde à froid pour garantir la cohérence de SQLite ;
- le suivi automatisé des versions stables officielles de NPM ;
- un petit fichier d'informations pour l'App [Veille sécurité](../security_watch/README.fr.md).

La version de l'App suit le format `<version NPM>-<révision du paquet>`. Par
exemple, `2.15.1-1` contient NPM officiel `2.15.1`, révision d'emballage `1`.

## Installation

Ajoutez ce dépôt d'Apps Home Assistant :

```text
https://github.com/tlamoureux24/haos_apps
```

Installez ensuite **Nginx Proxy Manager** depuis la boutique. La première
construction télécharge l'image officielle NPM épinglée et ne crée qu'une
minuscule couche d'adaptation Home Assistant.

L'App prend en charge `amd64` et `aarch64`, comme les images NPM actuelles.

## Réseau

| Port du conteneur | Port hôte par défaut | Usage |
| --- | ---: | --- |
| `80/tcp` | `80` | HTTP public et challenge Let's Encrypt HTTP-01 |
| `81/tcp` | `81` | Interface d'administration NPM |
| `443/tcp` | `443` | HTTPS public |

Home Assistant publie les ports configurés sur l'hôte. L'App ne peut pas lier
elle-même le port 81 à une interface LAN particulière. La restriction LAN/VPN
doit donc être appliquée par le routeur et le pare-feu :

- ne rediriger depuis Internet que les ports 80 et 443 ;
- ne jamais rediriger le port 81 depuis Internet ;
- limiter le port 81 aux réseaux LAN/VPN de confiance ;
- conserver la double authentification du compte administrateur NPM.

Cette App n'utilise volontairement pas l'Ingress Home Assistant : le frontend
officiel NPM n'est pas conçu pour fonctionner sous un préfixe d'URL Ingress.

Le raccourci Home Assistant **Ouvrir l'interface utilisateur web** est
volontairement désactivé. Le Supervisor remplace `[HOST]` par l'URL Home
Assistant actuellement utilisée, ce qui peut produire un lien dangereux ou
inutilisable vers le domaine externe sur le port 81. Ouvrez explicitement NPM
avec son adresse LAN, par exemple `http://IP_LAN_HOME_ASSISTANT:81`, ou passez
par un VPN de confiance.

## Données persistantes et sauvegardes

NPM utilise normalement deux volumes Docker : `/data` et `/etc/letsencrypt`.
Home Assistant persiste déjà `/data`. L'enveloppe relie donc
`/etc/letsencrypt` à `/data/letsencrypt`. La base SQLite, la configuration des
proxys, les certificats, les clés privées, les renouvellements et les identifiants
DNS sont ainsi inclus dans les sauvegardes Home Assistant.

L'App demande une **sauvegarde à froid** : le Supervisor l'arrête brièvement
pendant la copie puis la redémarre. Cela garantit la cohérence de SQLite.

Les sauvegardes Home Assistant sont sensibles : elles contiennent les secrets
NPM et les clés privées des certificats.

## Informations pour Veille sécurité

Toutes les 5 minutes, l'App écrit `/share/security_watch/npm_info.json`. L'App
[Veille sécurité](../security_watch/README.fr.md) le lit pour savoir si une
faille nginx publiée touche vraiment ce NPM :

- les versions de NPM, d'OpenResty et du nginx embarqué, et les modules nginx
  compilés ;
- les fonctions nginx utilisées par la configuration en service : noms des
  directives, leurs interrupteurs `on`/`off` (par exemple `http2 on`),
  paramètres `listen` et noms de variables.

Les valeurs des directives ne sont jamais écrites : aucun chemin de
certificat, adresse de destination, en-tête ou bloc personnalisé ne sort de
NPM. Le fichier est lisible par tous dans le `/share` de Home Assistant, c'est
pourquoi il ne contient que des noms.

Le script tourne à côté de NPM et ne peut jamais l'arrêter : un échec est
seulement journalisé sous `[NPM info]`, et Veille sécurité considère alors
toutes les fonctions comme utilisées.

## Première configuration NPM

Ouvrez `http://IP_HOME_ASSISTANT:81`. Depuis NPM `2.13.0`, un assistant de
première configuration remplace l'ancien compte partagé par défaut. Créez le
compte administrateur puis activez sa double authentification.

Pour un nom d'hôte inconnu, le site par défaut recommandé est
**No Response (444)**.

## Publier Home Assistant

Créez un Proxy Host avec :

- schéma : `http` ;
- nom d'hôte de destination : `homeassistant` ;
- port de destination : `8123`, sauf configuration HA personnalisée ;
- prise en charge WebSocket activée ;
- le certificat SSL voulu et **Force SSL** activé.

Home Assistant doit faire confiance au reverse proxy immédiat. Configurez
`use_x_forwarded_for` et la valeur `trusted_proxies` la plus restrictive correcte
dans `configuration.yaml`. L'exemple officiel Home Assistant utilise le réseau
d'Apps `172.30.33.0/24`, mais l'adresse exacte de l'App NPM est préférable si
elle reste stable dans votre installation.

```yaml
http:
  use_x_forwarded_for: true
  trusted_proxies:
    - 172.30.33.0/24
```

N'ajoutez pas de plage LAN complète si elle ne contient pas réellement des
reverse proxys de confiance.

## Certificats

Avec une IP publique fixe, un nom d'hôte classique et sans certificat wildcard,
HTTP-01 est le choix le plus simple et évite de stocker un token API DNS. Le port
public 80 doit rester redirigé vers NPM pour l'émission et les renouvellements.

Utilisez DNS-01 pour un certificat wildcard, si le port 80 ne peut pas être
exposé ou pour une émission destinée à des noms internes. Les identifiants DNS
enregistrés par NPM sont persistés et inclus dans les sauvegardes Home Assistant.

## Migrer une installation NPM existante

Ne démarrez jamais simultanément l'ancien conteneur NPM et cette App s'ils
utilisent les mêmes ports hôte.

Avant la migration, sauvegardez intégralement les anciens volumes `data` et
`letsencrypt`. L'App n'importe pas automatiquement les volumes Docker externes.
Pour une petite installation, recréer les Proxy Hosts est généralement plus sûr
et plus simple. Conservez l'ancien conteneur arrêté mais intact jusqu'à validation
du nouveau proxy et des renouvellements de certificats.

## Mises à jour automatiques

Le dépôt interroge chaque jour la dernière version officielle GitHub et permet
aussi un déclenchement manuel depuis GitHub Actions. Lorsqu'une nouvelle version
stable au format sémantique existe, le workflow :

1. relève le digest multi-architecture de l'image Docker officielle et vérifie
   que cette image précise existe pour `amd64` et `arm64` ;
2. actualise la version et le digest épinglés, puis remet la révision du paquet
   à `1` ;
3. valide les versions, les métadonnées, les scripts et les visuels officiels ;
4. construit l'enveloppe puis démarre NPM pour un test HTTP ;
5. publie les images `amd64` et `aarch64` de l'App sur GHCR, puis commit la
   mise à jour validée dans le dépôt.

Home Assistant affiche ensuite la nouvelle version de l'App comme mise à jour
disponible. Son installation reste une action volontaire dans Home Assistant.

L'image officielle est référencée par son étiquette et son digest : une
étiquette republiée en amont ne peut donc pas modifier l'App publiée. L'amont
republie parfois l'étiquette d'une version déjà sortie après avoir reconstruit
son image de base `nginx-full`. Quand l'étiquette de la version épinglée pointe
vers un autre digest, `scripts/verify_npm_rebuild.py` ne l'accepte que si le
contenu du registre montre une reconstruction de la même version, pour `amd64`
comme pour `arm64` :

- la provenance de build des deux images désigne le commit de l'étiquette
  GitHub amont et le même Dockerfile (contrôle de cohérence, non signé) ;
- la nouvelle image commence exactement par les couches d'une image publiée
  dans `nginxproxymanager/nginx-full` ;
- chaque couche ajoutée par NPM au-dessus de cette base contient les mêmes
  fichiers, avec le même contenu, les mêmes droits et le même propriétaire que
  l'image épinglée ; seuls les caches de build, les journaux et l'état des
  gestionnaires de paquets peuvent différer ;
- la configuration de l'image est inchangée, hormis la date de build et les
  valeurs héritées de la nouvelle image de base.

Le workflow épingle alors le nouveau digest avec la révision de paquet
suivante et une entrée de changelog qui en garde la preuve, puis poursuit avec
la validation, le test HTTP et la publication habituels. Dans tous les autres
cas, il échoue avec une erreur explicite ; le nouveau digest doit alors être
examiné puis épinglé manuellement.

Le workflow de mise à jour demande uniquement les droits `contents: write` et
`packages: write` pour
son token GitHub temporaire. Aucun secret externe, token d'accès personnel ou
changement global des permissions du dépôt n'est normalement nécessaire.

## Périmètre et support

Les fonctionnalités, les proxys, les certificats et les correctifs de sécurité
sont fournis par l'image officielle NPM. Ce dépôt maintient uniquement
l'emballage Home Assistant et son automatisation de mise à jour.

- NPM officiel : <https://github.com/NginxProxyManager/nginx-proxy-manager>
- Enveloppe Home Assistant : <https://github.com/tlamoureux24/haos_apps/tree/main/nginx_proxy_manager>

L'icône et le logo officiels NPM sont repris sans modification. Les sources et
sommes de contrôle figurent dans [UPSTREAM_ASSETS.md](UPSTREAM_ASSETS.md).
