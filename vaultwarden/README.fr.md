# Vaultwarden pour Home Assistant

Documentation : [Français](README.fr.md) | [English](README.md)

Cette App est une enveloppe fine autour de l'image Docker officielle
[Vaultwarden](https://github.com/dani-garcia/vaultwarden), un serveur de mots de
passe compatible avec les applications Bitwarden. Vaultwarden n'est pas modifié
et ne reçoit aucun accès aux API Home Assistant ou Supervisor.

L'App est prévue pour un usage **local ou par VPN**. Ne publiez pas son port sur
Internet. Aucun proxy inverse n'est nécessaire.

La version suit `<version Vaultwarden>-<révision du paquet>`.

## Installation

1. Créez un nom DNS local, par exemple `vault.example.com`, qui pointe vers
   l'adresse LAN de Home Assistant. Les clients VPN doivent utiliser ce DNS.
2. Placez dans le dossier `ssl` de Home Assistant un certificat reconnu par vos
   appareils pour ce nom. Avec Let's Encrypt, la validation DNS n'ouvre aucun
   port. Si `fullchain.pem` et `privkey.pem` servent déjà à un autre nom,
   utilisez d'autres noms de fichiers.
3. Renseignez **Adresse du coffre**, port compris :
   `https://vault.example.com:7277`.
4. Activez **Autoriser la création de comptes**, démarrez l'App, ouvrez cette
   adresse et créez votre compte.
5. **Désactivez aussitôt la création de comptes** et redémarrez l'App.
6. Dans les applications Bitwarden, choisissez un serveur **auto-hébergé** à
   l'écran de connexion et saisissez la même adresse.

Le bouton **Ouvrir l'interface** de Home Assistant utilise l'adresse avec
laquelle vous consultez Home Assistant : le navigateur peut donc signaler que le
certificat ne correspond pas. Utilisez l'adresse du coffre.

## Certificat

L'App refuse de démarrer si le certificat est absent, expiré ou ne correspond
pas à la clé. Elle vérifie les fichiers toutes les heures et recharge seule un
certificat renouvelé, avec une coupure de quelques secondes. Un renouvellement
incomplet est ignoré : l'ancien certificat reste en service.

L'App n'obtient pas le certificat elle-même. Son renouvellement reste à
automatiser séparément.

## Sauvegardes et mises à jour

Le coffre est stocké dans l'espace privé de l'App (`/data/vaultwarden`) et inclus
dans les sauvegardes Home Assistant. L'App est arrêtée pendant la copie pour que
la base reste cohérente.

- Chiffrez vos sauvegardes et conservez leur clé **hors du coffre**.
- Sauvegardez avant chaque mise à jour : une nouvelle version peut modifier la
  base, et revenir en arrière exige alors de restaurer la sauvegarde.
- Désinstaller l'App supprime son coffre.

Quand le serveur est injoignable, les applications déjà connectées gardent une
copie en lecture seule. Ne vous déconnectez pas pendant une panne : cela efface
cette copie.

## Choix de sécurité

- HTTPS uniquement, exécution avec un compte non privilégié et profil AppArmor ;
- page d'administration officielle désactivée ;
- création de comptes désactivée par défaut, invitations désactivées ;
- pas d'envoi d'e-mail ni de notifications push : un téléphone reçoit les
  changements à la synchronisation suivante ;
- le serveur télécharge les icônes des sites enregistrés, comme l'image
  officielle. Chaque application permet de masquer ces icônes.

## Support

Consultez le [wiki officiel](https://github.com/dani-garcia/vaultwarden/wiki)
pour Vaultwarden. Ne signalez pas à Bitwarden les problèmes de ce serveur non
officiel. Ceux du paquet se signalent dans
[ce dépôt](https://github.com/tlamoureux24/haos_apps/issues).
