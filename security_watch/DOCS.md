# Security Watch

[Français](#francais) | [English](#english)

<a id="francais"></a>

## Français

Veille sécurité alerte quand une faille grave publiée touche ton Home
Assistant ou ton Nginx Proxy Manager, et dit quoi faire. Elle ne fait
qu'alerter.

- Sources : avis nginx.org (score CVSS de cve.org), avis Home Assistant sur
  GitHub (Core, Supervisor, OS, app Android), fiches NVD de Nginx Proxy Manager.
- Une faille nginx n'alerte que si ta version est touchée, si son CVSS est
  d'au moins 7,0 et si NPM utilise la fonction touchée (par exemple HTTP/2).
  Il faut l'App Nginx Proxy Manager `2.17.1-3` ou plus.
- Faille grave de Home Assistant Core : mets à jour, et arrête NPM en
  attendant pour couper l'accès depuis Internet.
- Rappel quotidien tant que tu es exposé, puis message quand la parade est
  appliquée et quand le correctif est installé.
- Alerte quand une source ne répond plus depuis une heure.

Renseigne `notify_services` sans le préfixe `notify.`, par exemple
`mobile_app_galaxy_s25` et `gmail`.

Documentation française complète :
[README.fr.md](https://github.com/tlamoureux24/haos_apps/blob/main/security_watch/README.fr.md)

---

<a id="english"></a>

## English

Security Watch alerts when a serious published vulnerability affects your Home
Assistant or your Nginx Proxy Manager, and says what to do. It only alerts.

- Sources: nginx.org advisories (CVSS from cve.org), Home Assistant GitHub
  advisories (Core, Supervisor, OS, Android app), NVD records for Nginx Proxy
  Manager.
- An nginx flaw alerts only if your version is affected, its CVSS is at least
  7.0 and NPM uses the affected feature (for example HTTP/2). It needs the
  Nginx Proxy Manager app `2.17.1-3` or later.
- Serious Home Assistant Core flaw: update, and stop NPM meanwhile to cut
  access from the Internet.
- Daily reminder while exposed, then a notice when the workaround is applied
  and when the fix is installed.
- Alert when a source has not answered for one hour.

Set `notify_services` without the `notify.` prefix, for example
`mobile_app_galaxy_s25` and `gmail`.

Complete English documentation:
[README.md](https://github.com/tlamoureux24/haos_apps/blob/main/security_watch/README.md)
