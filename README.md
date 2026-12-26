# Thibs's Home Assistant Apps

[Français](#français) | [English](#english)

## Français

Dépôt d’Apps pour Home Assistant OS et les installations avec Supervisor. Chaque App dispose d’une documentation détaillée en français et en anglais.

### Installation du dépôt

#### Installation avec My Home Assistant

[![Ouvrir Home Assistant et afficher la boîte de dialogue d’ajout d’un dépôt d’Apps avec ce dépôt prérempli.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Ftlamoureux24%2Fhaos_apps)

#### Installation manuelle

1. Ouvrir Home Assistant.
2. Aller dans `Paramètres` > `Modules complémentaires` > `Boutique des modules complémentaires`.
3. Ouvrir le menu en haut à droite, puis sélectionner `Dépôts`.
4. Ajouter l’URL du dépôt :

```text
https://github.com/tlamoureux24/haos_apps
```

5. Cliquer sur `Ajouter`, puis recharger la boutique si nécessaire.
6. Installer l’App souhaitée depuis la boutique.

### Apps disponibles

#### Support TLS officiel

ACP, AEP et MCP Capability Bridge prennent officiellement en charge HTTP et
HTTPS sur leurs surfaces publiques, les certificats autogénérés persistants,
les certificats externes chargés depuis `/ssl`, la validation CA stricte et
l’épinglage SHA-256. Les ports, permissions, exemples OpenSSL, rotations,
sauvegardes et comportements d’erreur sont décrits dans le
[guide TLS bilingue](TLS.md). La
[conception technique](TLS_TRANSPORT_DESIGN.md) précise les frontières de
confiance.

#### MCP Capability Bridge

App MCP autonome stable destinée à transformer des accès techniques non-MCP en
capacités strictement bornées. Elle fournit un serveur MCP authentifié, des
namespaces multi-clients isolés ainsi que des capacités SSH et Web bornées.

Documentation détaillée :

- [Documentation française](mcp_capability_bridge/README.fr.md)

#### Agent Control Plane

Plan de contrôle stable entre des agents authentifiés et un ou plusieurs
serveurs MCP configurables. Elle agit comme un pare-feu applicatif MCP
deny-by-default : la configuration explicite de l’administrateur constitue
l’autorisation, et seuls les outils et arguments compris dans l’enveloppe exacte
de la tâche sont exposés à l’agent.

Fonctionnalités principales :

- connecteurs MCP Streamable HTTP génériques et inventaires indépendants ;
- tâches composées d’outils précis provenant d’un ou plusieurs connecteurs ;
- restrictions facultatives d’arguments fixes par outil, avec valeurs sensibles
  chiffrées et retirées du schéma exposé à l’agent ;
- outils virtuels uniques, même si plusieurs serveurs publient le même nom ;
- autorisation deny-by-default fondée sur la sélection explicite des capacités,
  sans classe spéciale imposée selon qu’un outil lit ou modifie l’état amont ;
- exécutions manuelles, planifiées ou déclenchées par événements authentifiés ;
- file persistante, rapports structurés, rétention et audit chaîné ;
- archivage réversible des tâches et connecteurs sans perte d’historique ;
- interface Ingress bilingue français/anglais avec métriques opérationnelles ;
- secrets des connecteurs conservés dans la passerelle, modifiables uniquement
  par une rotation explicite et jamais transmis aux agents.

Documentation détaillée :

- [Documentation française](agent_control_plane/README.fr.md)

#### Agent Execution Plane

Moteur d’exécution autonome ou worker ACP. AEP applique la priorité des modèles
définie par l’administrateur, limite chaque exécution à l’enveloppe exacte des
outils MCP fournie par sa source et conserve les résultats en attente sans
rejouer automatiquement une opération interrompue.

Fonctionnalités principales :

- API autonome authentifiée et connexion Control Plane facultative vers ACP ;
- fournisseurs Ollama, OpenAI compatibles et ChatGPT OAuth ;
- HTTPS public autogénéré ou externe avec épinglage SHA-256 sortant ;
- slot d’exécution partagé, résultats persistants jusqu’à acquittement et
  reprise sans replay après redémarrage ;
- interface Ingress bilingue avec état des modèles, ressources et connexions.

Documentation détaillée :

- [Documentation française](agent_execution_plane/README.fr.md)

#### Claude Remote

App Home Assistant expérimentale qui fait tourner Claude Code en mode Remote Control, utilisable depuis l’app Claude ou claude.ai/code sans PC allumé ni exposition sur Internet.

Fonctionnalités principales :

- connexion uniquement sortante vers Anthropic, aucun port entrant ;
- accès à Home Assistant uniquement via le serveur MCP privé de l’App HA-MCP, sans autre serveur MCP possible ;
- aucun dossier Home Assistant monté, ni API Supervisor ou Core ;
- shell, fichiers, web et sous-agents interdits par une politique Claude Code figée dans l’image ;
- outils de lecture HA-MCP directs, autres outils soumis à validation dans l’app Claude ;
- démarrage manuel, page Ingress avec état, journal d’activité et terminal d’installation.

Documentation détaillée :

- [Documentation française](claude_remote/README.fr.md)

#### Studio Code Server + Codex

App Home Assistant expérimentale fournissant un espace de développement persistant accessible exclusivement par l’Ingress authentifié de Home Assistant.

Fonctionnalités principales :

- code-server récent avec terminal intégré ;
- Git, SSH, Home Assistant CLI, Python et Node.js ;
- Codex CLI avec connexion OAuth à l’abonnement ChatGPT, sans clé OpenAI Platform imposée ;
- éditeur, extensions et terminaux exécutés sous un compte non privilégié ;
- extension officielle Codex installable facultativement depuis le Marketplace de l’éditeur ;
- persistance des dépôts, clés SSH, réglages Git, sessions Codex, paramètres et extensions ;
- récupération Git automatique et connexion HA-MCP facultative configurée depuis l’App ;
- exécution de Codex sous un compte non privilégié sans jeton Supervisor hérité ;
- accès administratif à la configuration Home Assistant et aux configurations des Apps ;
- aucun port direct : accès uniquement par Home Assistant et le VPN utilisé pour joindre Home Assistant.

Documentation détaillée :

- [Documentation française](studio_code_server/README.fr.md)

#### Rsync Manager

App Home Assistant avec interface Ingress pour configurer, planifier, tester et lancer des synchronisations `rsync`.

Fonctionnalités principales :

- tâches `rsync` planifiées par cron ;
- sources et destinations locales ou SMB/CIFS ;
- simulation, exécution manuelle et test des montages ;
- exclusions `rsync` et activation ou désactivation des tâches ;
- dernier statut et dernier journal par tâche ;
- rapports par e-mail via SMTP ;
- import et export des paramètres e-mail et des tâches.

Documentation détaillée :

- [Documentation française](rsync_manager/README.fr.md)

#### UniFi Autoblock

App Home Assistant locale qui reçoit les webhooks UniFi Alarm Manager `Threat Detected and Blocked`, valide les événements IDS/IPS et ajoute l’adresse IPv4 publique de l’attaquant à une liste UniFi `IPV4_ADDRESSES` existante.

L’App ne crée pas elle-même de règle de pare-feu. Elle met à jour la liste d’adresses IP utilisée par une règle UniFi existante, par exemple une liste `IP BAN` appliquée à un reverse proxy ou à un service exposé.

Fonctionnalités principales :

- endpoint webhook local pour UniFi Alarm Manager ;
- authentification par jeton d’URL et jeton Bearer générés automatiquement ;
- validation stricte des événements UniFi IDS/IPS entrants ;
- ajout d’adresses IPv4 publiques uniquement, avec exclusion des adresses locales, privées, réservées et IPv6 ;
- détection automatique du site UniFi et de la liste IPv4 lorsque la configuration le permet ;
- sauvegarde JSON de la liste avant chaque écriture ;
- durée de conservation configurable pour les adresses gérées par l’App ;
- clé API UniFi chiffrée dans `/data`, puis retirée de la configuration ;
- événement Home Assistant `unifi_autoblock_ip_banned` après un bannissement confirmé.

Documentation détaillée :

- [Documentation française](unifi_autoblock/README.fr.md)

#### UniFi Log Explorer

App Home Assistant autonome pour collecter, conserver et explorer localement
les Traffic Flows et événements CEF/Syslog d’un environnement UniFi.

Fonctionnalités principales :

- collecte des Traffic Flows par l’API locale UniFi avec déduplication et
  réconciliation des publications tardives ;
- réception Syslog/CEF en UDP avec filtrage strict des adresses sources ;
- vue d’ensemble sur 24 heures et classements interactifs ;
- explorateurs Traffic Flows et CEF/Syslog avec recherche, filtres et pagination ;
- interface web autonome avec compte administrateur, thèmes clair et sombre ;
- clé API chiffrée localement puis retirée des options Home Assistant ;
- rétention configurable, sauvegarde à froid et export diagnostic sans secret ;
- page Paramètres avec test API et configuration Home Assistant en lecture seule.

Documentation détaillée :

- [Documentation française](unifi_log_explorer/README.fr.md)

#### Nginx Proxy Manager

Enveloppe Home Assistant minimale autour de l’image Docker officielle Nginx Proxy Manager. L’App conserve toutes les fonctionnalités de NPM sans fork ni modification et ajoute uniquement l’intégration nécessaire au Supervisor.

Fonctionnalités principales :

- image officielle Nginx Proxy Manager épinglée sur une version stable ;
- version de l’App alignée sur NPM au format `<version NPM>-<révision>` ;
- ports standards 80, 81 et 443, sans Ingress Home Assistant ;
- données NPM persistées dans `/data` ;
- certificats et configuration Let’s Encrypt persistés dans `/data/letsencrypt` ;
- sauvegarde Home Assistant à froid pour garantir la cohérence de SQLite ;
- détection, validation et préparation automatisées des nouvelles versions NPM ;
- installation volontaire des mises à jour depuis Home Assistant ;
- fichier d’informations, sans valeur de configuration, pour l’App Veille sécurité.

Documentation détaillée :

- [Documentation française](nginx_proxy_manager/README.fr.md)

#### Veille sécurité (Security Watch)

App Home Assistant qui alerte quand une faille grave publiée touche l’installation, et dit quoi faire. Elle ne fait qu’alerter : elle n’arrête, ne reconfigure et ne met à jour rien.

Fonctionnalités principales :

- vérification horaire des avis nginx.org, des avis Home Assistant sur GitHub (Core, Supervisor, OS, app Android) et des fiches NVD de Nginx Proxy Manager ;
- alerte nginx seulement si la version est touchée, le CVSS d’au moins 7,0 et la fonction touchée réellement utilisée par NPM (par exemple HTTP/2) ;
- parade indiquée dans chaque alerte, rappel quotidien, puis messages « parade appliquée » et « corrigé » ;
- alerte quand une source ne répond plus depuis une heure ;
- notifications par services `notify` (push téléphone en priorité haute, e-mail) et notification Home Assistant, en français ou en anglais ;
- aucun secret, aucune page web, journal horodaté.

Documentation détaillée :

- [Documentation française](security_watch/README.fr.md)

#### Gatus

App Home Assistant basée sur le binaire officiel Gatus pour surveiller les équipements et services du réseau.

Fonctionnalités principales :

- version officielle Gatus épinglée et mise à jour automatiquement dans le dépôt ;
- contrôles ICMP exécutés sans root et sans capacité `NET_RAW` ;
- configuration éditable dans le dossier `addon_config` dédié ;
- identifiants SMS Free Mobile, paramètres SMTP et jeton Home Assistant facultatif injectés depuis les options privées ;
- publication facultative des alertes Gatus dans Home Assistant via les événements `gatus_alert` ;
- aucun secret dans le fichier Gatus ou dans le dépôt GitHub ;
- interface locale sur le port 8080, sans Ingress ;
- profil AppArmor, watchdog interne et sauvegarde à froid ;
- configuration initiale limitée à un contrôle loopback local, sans adresse externe.

Documentation détaillée :

- [Documentation française](gatus/README.fr.md)

#### AdGuard Home

App Home Assistant minimale basée sur l’image Docker officielle AdGuard Home pour filtrer les publicités, traqueurs et domaines indésirables au niveau DNS.

Fonctionnalités principales :

- image officielle AdGuard Home épinglée sur une version stable ;
- version de l’App alignée au format `<version AdGuard Home>-<révision>` ;
- DNS TCP/UDP et interface d’administration activés par défaut ;
- ports DoH, DoH3, DoT, DoQ, DNSCrypt et diagnostic disponibles séparément ;
- réseau bridge sans `host_network`, Ingress ni API Supervisor ;
- authentification administrateur AdGuard Home indépendante de Home Assistant ;
- exécution non-root avec AppArmor et privilèges minimaux ;
- configuration, statistiques et journaux persistés dans `addon_config` ;
- sauvegarde à froid et suivi automatisé des nouvelles versions officielles ;
- DHCP volontairement absent, car il nécessite les broadcasts de niveau 2 et le réseau hôte.

Documentation détaillée :

- [Documentation française](adguard_home/README.fr.md)

#### Vaultwarden

App Home Assistant minimale basée sur l’image officielle Vaultwarden, un serveur de mots de passe compatible avec les applications Bitwarden, pour un usage local ou par VPN.

Fonctionnalités principales :

- HTTPS intégré avec un certificat du dossier `ssl`, rechargé seul après renouvellement ;
- exécution non-root avec AppArmor, sans page d’administration ;
- création de comptes désactivée par défaut ;
- sauvegarde à froid et suivi automatisé des nouvelles versions officielles, avec test de mise à niveau d’un coffre existant.

Documentation détaillée :

- [Documentation française](vaultwarden/README.fr.md)

#### JK BMS

App Home Assistant qui lit les batteries à BMS JK en RS485, à travers un convertisseur réseau, et modifie leurs réglages si on l’y autorise.

Fonctionnalités principales :

- commutateur « Lecture seule » dans la configuration, activé par défaut et appliqué à chaque octet envoyé ;
- mesures, réglages et commandes sous forme d’entités MQTT, un appareil par batterie et un pour le total ;
- page Ingress en français et en anglais : cellules, réglages, commandes confirmées, journal du BMS, activité ;
- ligne entre les BMS seulement écoutée : rien n’y est jamais émis ;
- un seul processus, profil AppArmor strict, sans API Supervisor ni Home Assistant.

Documentation détaillée :

- [Documentation française](jk_bms/README.fr.md)

### Prérequis

Ce dépôt est destiné aux installations Home Assistant avec Supervisor, notamment :

- Home Assistant OS ;
- Home Assistant Supervised.

Il n’est pas destiné à une installation Home Assistant Core seule sans Supervisor, car les Apps Home Assistant dépendent du Supervisor.

### Convention du dépôt

- [Convention commune d’internationalisation](INTERNATIONALIZATION.md#français)
- [Politique de CI et déclenchement des validations](CI.md#français)

### Mises à jour

Home Assistant surveille les dépôts d’Apps ajoutés à la boutique. Lorsqu’une nouvelle version d’une App est publiée, elle apparaît comme mise à jour disponible dans l’interface Home Assistant.

Chaque App déclare une image précompilée `ghcr.io/tlamoureux24/{arch}-<slug>` : le Supervisor la télécharge au lieu de construire l’App sur la machine Home Assistant, ce qui évite d’accumuler du cache de compilation Docker. La CI publie cette image avant de rendre la nouvelle version visible ; voir la [politique CI](CI.md#images-des-apps).

Si la nouvelle version n’apparaît pas :

1. Aller dans `Paramètres` > `Modules complémentaires` > `Boutique des modules complémentaires`.
2. Ouvrir le menu en haut à droite.
3. Sélectionner `Rechercher les mises à jour` ou recharger la boutique.

### Support

Pour comprendre le fonctionnement d’une App ou obtenir de l’aide, consulter d’abord sa documentation française :

- [Agent Control Plane](agent_control_plane/README.fr.md)
- [Agent Execution Plane](agent_execution_plane/README.fr.md)
- [Claude Remote](claude_remote/README.fr.md)
- [MCP Capability Bridge](mcp_capability_bridge/README.fr.md)
- [Rsync Manager](rsync_manager/README.fr.md)
- [Studio Code Server + Codex](studio_code_server/README.fr.md)
- [UniFi Autoblock](unifi_autoblock/README.fr.md)
- [UniFi Log Explorer](unifi_log_explorer/README.fr.md) — exploration locale des Traffic Flows et événements CEF/Syslog
- [Nginx Proxy Manager](nginx_proxy_manager/README.fr.md)
- [Veille sécurité](security_watch/README.fr.md)
- [Gatus](gatus/README.fr.md)
- [AdGuard Home](adguard_home/README.fr.md)
- [Vaultwarden](vaultwarden/README.fr.md)
- [JK BMS](jk_bms/README.fr.md)

---

## English

App repository for Home Assistant OS and installations with Supervisor. Each App provides detailed documentation in both French and English.

### Repository installation

#### Installation with My Home Assistant

[![Open Home Assistant and display the add App repository dialog with this repository pre-filled.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Ftlamoureux24%2Fhaos_apps)

#### Manual installation

1. Open Home Assistant.
2. Go to `Settings` > `Apps` > `App store`.
3. Open the menu in the upper-right corner, then select `Repositories`.
4. Add the repository URL:

```text
https://github.com/tlamoureux24/haos_apps
```

5. Select `Add`, then reload the store if necessary.
6. Install the desired App from the store.

### Available Apps

#### Official TLS support

ACP, AEP, and MCP Capability Bridge officially support HTTP and HTTPS on their
public surfaces, persistent self-generated certificates, external certificates
loaded from `/ssl`, strict CA validation, and SHA-256 pinning. Ports,
permissions, OpenSSL examples, rotation, backup, and failure behavior are
documented in the [bilingual TLS guide](TLS.md). See the
[technical design](TLS_TRANSPORT_DESIGN.md) for trust boundaries.

#### MCP Capability Bridge

Stable independent MCP App intended to turn non-MCP technical access into
strictly bounded capabilities. It provides the authenticated MCP server,
isolated multi-client namespaces, and bounded SSH and Web capabilities.

Detailed documentation:

- [English documentation](mcp_capability_bridge/README.md)

#### Agent Control Plane

Stable control plane between authenticated agents and one or more configurable
MCP servers. It acts as a deny-by-default MCP application firewall: explicit
administrator configuration is the authorization decision, and only tools and
arguments inside the task's exact capability envelope are exposed to the agent.

Main features:

- generic Streamable HTTP MCP connectors with independent inventories;
- tasks composed from specific tools across one or several connectors;
- optional per-tool fixed arguments, with sensitive values encrypted and
  removed from the schema exposed to the agent;
- unique virtual tools even when several servers publish the same name;
- deny-by-default authorization based on explicit capability selection, without
  a special authorization class merely because an upstream tool reads or
  modifies state;
- manual, scheduled, or authenticated event-driven executions;
- persistent queue, structured reports, retention, and hash-chained audit;
- reversible task and connector archival without losing history;
- bilingual French/English Ingress interface with operational metrics;
- connector secrets remain inside the gateway, can only be replaced through an
  explicit rotation, and are never sent to agents.

Detailed documentation:

- [English documentation](agent_control_plane/README.md)

#### Agent Execution Plane

Standalone execution engine or ACP worker. AEP applies administrator-defined
model priority, constrains each execution to the exact MCP tool envelope
provided by its source, and persists pending results without automatically
replaying interrupted operations.

Main features:

- authenticated standalone API and optional Control Plane connection to ACP;
- Ollama-compatible, OpenAI-compatible, and ChatGPT OAuth providers;
- self-generated or external public HTTPS with outbound SHA-256 pinning;
- shared execution slot, durable pending results until acknowledgement, and
  restart recovery without replay;
- bilingual Ingress UI with model, resource, and connection state.

Detailed documentation:

- [English documentation](agent_execution_plane/README.md)

#### Claude Remote

Experimental Home Assistant App running Claude Code in Remote Control mode, usable from the Claude app or claude.ai/code with no computer left on and nothing exposed to the Internet.

Main features:

- outbound connection to Anthropic only, no inbound port;
- Home Assistant access only through the private MCP server of the HA-MCP App, with no other MCP server possible;
- no Home Assistant folder mounted, no Supervisor or Core API;
- shell, file, web and subagent tools denied by a Claude Code policy baked into the image;
- HA-MCP read tools run directly, other tools need approval in the Claude app;
- manual start, Ingress page with status, activity journal and setup terminal.

Detailed documentation:

- [English documentation](claude_remote/README.md)

#### Studio Code Server + Codex

Experimental Home Assistant App providing a persistent development workspace exclusively through authenticated Home Assistant Ingress.

Main features:

- current code-server with an integrated terminal;
- Git, SSH, Home Assistant CLI, Python, and Node.js;
- Codex CLI with ChatGPT subscription OAuth and no required OpenAI Platform API key;
- editor, extensions, and terminals running under an unprivileged account;
- optional official Codex extension installation from the editor Marketplace;
- persistent repositories, SSH keys, Git settings, Codex sessions, editor settings, and extensions;
- automatic Git fetching and optional HA-MCP connection configured from the App;
- Codex execution under an unprivileged account without an inherited Supervisor token;
- administrative access to Home Assistant and App configuration;
- no direct port: access only through Home Assistant and the VPN used to reach it.

Detailed documentation:

- [English documentation](studio_code_server/README.md)

#### Rsync Manager

Home Assistant App with an Ingress interface for configuring, scheduling, testing, and running `rsync` synchronizations.

Main features:

- cron-scheduled `rsync` jobs;
- local or SMB/CIFS sources and destinations;
- dry runs, manual execution, and mount tests;
- `rsync` exclusions and job enable or disable controls;
- latest status and log for each job;
- SMTP email reports;
- import and export of email settings and jobs.

Detailed documentation:

- [English documentation](rsync_manager/README.md)

#### UniFi Autoblock

Local Home Assistant App that receives UniFi Alarm Manager `Threat Detected and Blocked` webhooks, validates IDS/IPS events, and adds the attacker’s public IPv4 address to an existing UniFi `IPV4_ADDRESSES` list.

The App does not create firewall rules. It updates the address list used by an existing UniFi rule, for example an `IP BAN` list applied to a reverse proxy or exposed service.

Main features:

- local webhook endpoint for UniFi Alarm Manager;
- automatically generated URL-token and Bearer-token authentication;
- strict validation of incoming UniFi IDS/IPS events;
- public IPv4 addresses only, excluding local, private, reserved, and IPv6 addresses;
- automatic UniFi site and IPv4 list detection when the configuration allows it;
- JSON backup of the list before each write;
- configurable retention period for addresses managed by the App;
- UniFi API key encrypted in `/data` and then removed from the configuration;
- Home Assistant `unifi_autoblock_ip_banned` event after a confirmed block.

Detailed documentation:

- [English documentation](unifi_autoblock/README.md)

#### UniFi Log Explorer

Standalone Home Assistant App for locally collecting, retaining, and exploring
Traffic Flows and CEF/Syslog events from a UniFi environment.

Main features:

- Traffic Flows collection through the local UniFi API with deduplication and
  reconciliation of late publications;
- UDP Syslog/CEF reception with a strict source-address allowlist;
- interactive 24-hour overview and rankings;
- searchable, filterable, and paginated Traffic Flows and CEF/Syslog explorers;
- standalone authenticated web interface with light and dark themes;
- locally encrypted API key cleared from Home Assistant options;
- configurable retention, cold backups, and secret-free diagnostic exports;
- Settings page with API testing and a read-only Home Assistant configuration summary.

Detailed documentation:

- [English documentation](unifi_log_explorer/README.md)

#### Nginx Proxy Manager

Minimal Home Assistant wrapper around the official Nginx Proxy Manager Docker image. The App preserves all NPM functionality without a fork or modification and adds only the integration required by Supervisor.

Main features:

- official Nginx Proxy Manager image pinned to a stable release;
- App version aligned with NPM as `<NPM version>-<revision>`;
- standard ports 80, 81, and 443 without Home Assistant Ingress;
- persistent NPM data in `/data`;
- persistent certificates and Let’s Encrypt configuration in `/data/letsencrypt`;
- cold Home Assistant backups to preserve SQLite consistency;
- automated detection, validation, and preparation of new NPM releases;
- intentional update installation from Home Assistant;
- facts file, without configuration values, for the Security Watch App.

Detailed documentation:

- [English documentation](nginx_proxy_manager/README.md)

#### Security Watch

Home Assistant App that alerts when a serious published vulnerability affects the installation, and says what to do. It only alerts: it never stops, reconfigures, or updates anything.

Main features:

- hourly check of nginx.org advisories, Home Assistant GitHub advisories (Core, Supervisor, OS, Android app), and NVD records for Nginx Proxy Manager;
- nginx alerts only when the version is affected, the CVSS is at least 7.0, and NPM really uses the affected feature (for example HTTP/2);
- workaround in every alert, daily reminder, then “workaround applied” and “fixed” notices;
- alert when a source has not answered for one hour;
- notifications through `notify` services (high-priority phone push, email) and a Home Assistant notification, in French or English;
- no secret, no web page, timestamped log.

Detailed documentation:

- [English documentation](security_watch/README.md)

#### Gatus

Home Assistant App based on the official Gatus binary for monitoring network devices and services.

Main features:

- official Gatus release pinned and automatically tracked by the repository;
- ICMP checks run without root or the `NET_RAW` capability;
- editable configuration in the dedicated `addon_config` folder;
- Free Mobile SMS credentials, SMTP settings, and an optional Home Assistant token injected from private options;
- optional publication of Gatus alerts to Home Assistant as `gatus_alert` events;
- no secrets stored in the Gatus file or GitHub repository;
- local interface on port 8080 without Ingress;
- AppArmor profile, internal watchdog, and cold backups;
- initial configuration limited to a local loopback check, with no external address.

Detailed documentation:

- [English documentation](gatus/README.md)

#### AdGuard Home

Minimal Home Assistant App based on the official AdGuard Home Docker image for filtering advertisements, trackers, and unwanted domains at the DNS level.

Main features:

- official AdGuard Home image pinned to a stable release;
- App version aligned as `<AdGuard Home version>-<revision>`;
- TCP/UDP DNS and the administration interface enabled by default;
- separate optional ports for DoH, DoH3, DoT, DoQ, DNSCrypt, and diagnostics;
- bridge networking without `host_network`, Ingress, or Supervisor APIs;
- AdGuard Home administrator authentication independent from Home Assistant;
- non-root execution with AppArmor and minimal privileges;
- persistent configuration, statistics, and logs in `addon_config`;
- cold backups and automated tracking of new official releases;
- DHCP intentionally omitted because it requires layer-2 broadcasts and host networking.

Detailed documentation:

- [English documentation](adguard_home/README.md)

#### Vaultwarden

Minimal Home Assistant App based on the official Vaultwarden image, a password server compatible with the Bitwarden apps, for LAN or VPN use.

Main features:

- built-in HTTPS with a certificate from the `ssl` folder, reloaded automatically after renewal;
- non-root execution with AppArmor and no administration page;
- account creation disabled by default;
- cold backups and automated tracking of new official releases, including an upgrade test of an existing vault.

Detailed documentation:

- [English documentation](vaultwarden/README.md)

#### JK BMS

Home Assistant App that reads JK BMS batteries over RS485, through a network converter, and changes their settings when allowed to.

Main features:

- “Read only” switch in the configuration, on by default and enforced on every byte sent;
- measurements, settings, and commands as MQTT entities, one device per battery and one for the total;
- Ingress page in English and French: cells, settings, confirmed commands, log of the BMS, activity;
- the line between the BMS is only listened to: nothing is ever sent on it;
- a single process and a strict AppArmor profile, without the Supervisor or Home Assistant API.

Detailed documentation:

- [English documentation](jk_bms/README.md)

### Requirements

This repository is intended for Home Assistant installations with Supervisor, including:

- Home Assistant OS;
- Home Assistant Supervised.

It is not intended for a standalone Home Assistant Core installation without Supervisor because Home Assistant Apps depend on Supervisor.

### Repository convention

- [Shared internationalization convention](INTERNATIONALIZATION.md#english)
- [CI and validation trigger policy](CI.md#english)

### Updates

Home Assistant monitors App repositories added to the store. When a new App version is published, it appears as an available update in the Home Assistant interface.

Each App declares a prebuilt `ghcr.io/tlamoureux24/{arch}-<slug>` image: Supervisor downloads it instead of building the App on the Home Assistant machine, which avoids accumulating Docker build cache. CI publishes that image before making the new version visible; see the [CI policy](CI.md#app-images).

If the new version does not appear:

1. Go to `Settings` > `Apps` > `App store`.
2. Open the menu in the upper-right corner.
3. Select `Check for updates` or reload the store.

### Support

For details or help with an App, consult its English documentation first:

- [Agent Control Plane](agent_control_plane/README.md)
- [Agent Execution Plane](agent_execution_plane/README.md)
- [Claude Remote](claude_remote/README.md)
- [MCP Capability Bridge](mcp_capability_bridge/README.md)
- [Rsync Manager](rsync_manager/README.md)
- [Studio Code Server + Codex](studio_code_server/README.md)
- [UniFi Autoblock](unifi_autoblock/README.md)
- [UniFi Log Explorer](unifi_log_explorer/README.md)
- [Nginx Proxy Manager](nginx_proxy_manager/README.md)
- [Security Watch](security_watch/README.md)
- [Gatus](gatus/README.md)
- [AdGuard Home](adguard_home/README.md)
- [Vaultwarden](vaultwarden/README.md)
- [JK BMS](jk_bms/README.md)
