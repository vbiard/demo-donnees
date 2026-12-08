# Déploiement sur un serveur

Installation de la démo sur un serveur Linux, avec l'application Appsmith
publiée sur un nom de domaine en HTTPS. Seul Docker est nécessaire sur le
serveur : le chargement des données et l'installation de l'application
s'exécutent dans un conteneur (service `tools` de `docker-compose.yml`), et
les tâches planifiées dans un autre (service `scheduler`).

## Prérequis

- Un serveur avec au moins 4 Go de mémoire, sans autre service lourd. Au
  repos, Appsmith occupe environ 1 Go et PostgreSQL quelques dizaines de Mo ;
  Appsmith en consomme davantage au démarrage et pendant l'import de
  l'application. La démo tourne sur un serveur de 4 Go qui héberge aussi un
  site web, avec environ 1 Go de mémoire libre.
- Docker avec le plugin Compose.
- Un nom de domaine (par exemple `demo.example.com`) dont l'enregistrement DNS
  `A` pointe vers l'adresse IP du serveur.
- Les ports 80 et 443 ouverts. Appsmith obtient et renouvelle lui-même le
  certificat HTTPS (Let's Encrypt) pour ce domaine.

PostgreSQL n'est accessible que depuis le serveur lui-même (`127.0.0.1`).

## Installation

```bash
git clone https://github.com/vbiard/demo-donnees.git
cd demo-donnees
cp .env.example .env
mkdir data backups imports reports   # sinon Docker les crée au nom de root et l'écriture échoue
```

Dans `.env` :

- remplacer les trois mots de passe (`POSTGRES_PASSWORD`, `APP_DB_PASSWORD`,
  `APPSMITH_ADMIN_PASSWORD`) par des valeurs générées, par exemple avec
  `openssl rand -base64 24` ;
- renseigner `APPSMITH_ADMIN_EMAIL` : c'est l'identifiant du compte
  administrateur Appsmith, qui sert à modifier l'application ;
- décommenter `COMPOSE_FILE` et `APPSMITH_DOMAIN`, et indiquer le domaine ;
- décommenter `HOST_UID` et `HOST_GID` et y mettre les valeurs de `id -u` et
  `id -g` de l'utilisateur qui lance les commandes.

Avec `COMPOSE_FILE`, chaque commande `docker compose` prend en compte
`docker-compose.prod.yml`, qui publie Appsmith sur les ports 80 et 443.

Démarrer les services, charger les données puis installer l'application :

```bash
docker compose up -d
docker compose run --rm tools
docker compose run --rm tools appsmith-setup --url http://appsmith --public-url https://demo.example.com
```

Au premier démarrage, Appsmith met quelques minutes à être disponible ;
`appsmith-setup` attend qu'il réponde. La commande :

1. crée le compte administrateur ;
2. ferme l'inscription publique ;
3. importe l'application depuis `appsmith/ventes-du-cafe.json` ;
4. la connecte à PostgreSQL avec le rôle `cafe_app` ;
5. la publie en accès public, sans connexion.

Elle affiche l'adresse de l'application, qui inclut l'identifiant de sa page
d'accueil.

La relancer met l'application à jour avec la version du dépôt, sans changer
son adresse. Les modifications faites dans l'éditeur Appsmith et non exportées
dans le dépôt sont alors perdues.

## Derrière un reverse proxy existant

Si un reverse proxy tourne déjà dans Docker sur le serveur et occupe les ports
80 et 443 (Caddy, Traefik…), Appsmith ne peut pas les utiliser. Dans ce cas,
utiliser `docker-compose.proxy.yml` à la place de `docker-compose.prod.yml` :

- dans `.env`, mettre
  `COMPOSE_FILE=docker-compose.yml:docker-compose.proxy.yml` et indiquer dans
  `PROXY_NETWORK` le nom du réseau Docker du proxy (`docker network ls`) ;
  `APPSMITH_DOMAIN` n'est pas utilisé ;
- configurer le proxy pour transmettre le domaine à `appsmith:80`. Avec Caddy :

```caddy
demo.example.com {
    reverse_proxy appsmith:80
}
```

Le proxy gère le certificat HTTPS. Les autres étapes sont identiques.

## Tâches planifiées

Le service `scheduler` exécute les tâches listées dans
[scheduler/crontab](../scheduler/crontab), à l'heure du serveur. Il démarre
avec les autres services (`docker compose up -d`) : aucune crontab n'est à
configurer sur le serveur. Le résultat de chaque tâche est dans les journaux
du service :

```bash
docker compose logs scheduler
```

Après une modification de `scheduler/crontab`, reconstruire et redémarrer le
service :

```bash
docker compose up -d --build scheduler
```

### Sauvegarde de la base

Chaque nuit à 3 h 30, le service sauvegarde la base dans `backups/` et
vérifie la sauvegarde (voir la [procédure de sauvegarde](sauvegardes.md)).

### Réinitialisation nocturne des données

Les visiteurs peuvent ajouter et modifier des ventes. Chaque nuit à 4 h, le
service `scheduler` remet la base dans son état d'origine : il recrée les
tables et recharge les données depuis le fichier déjà téléchargé dans
`data/raw/`. Appsmith n'a pas besoin d'être redémarré.

Le rechargement remet aussi à zéro la limite d'ajouts : l'application peut
ajouter au plus 500 ventes entre deux chargements (voir le
[dictionnaire de données](dictionnaire-de-donnees.md#limite-dajouts-de-ventes)).

### Import des ventes de la caisse

Chaque nuit à 4 h 10, la caisse simulée dépose les ventes du jour dans
`imports/`, puis à 4 h 15 le service les importe (voir
l'[import quotidien](imports.md)).

### Rapport mensuel

Le 1er de chaque mois à 4 h 30, le service écrit dans `reports/` le rapport
du mois écoulé, en PDF et en Excel (voir le [rapport mensuel](rapports.md)).

## Mise à jour

```bash
git pull
mkdir -p backups imports reports   # dossiers ajoutés par les versions récentes
docker compose build tools scheduler
docker compose up -d
docker compose run --rm tools
docker compose run --rm tools appsmith-setup --url http://appsmith --public-url https://demo.example.com
```

Le service `tools` n'étant lancé qu'à la demande, `docker compose build` seul
ne le reconstruit pas : il faut le nommer.

Les versions précédentes de la démo lançaient la réinitialisation nocturne
depuis la crontab de l'utilisateur. Elle est désormais faite par le service
`scheduler` : supprimer la ligne `docker compose run --rm tools` de la crontab
(`crontab -e`).

Le dépôt s'appelait auparavant `demo-reprise-donnees`. Docker Compose nomme
les volumes d'après le dossier : si le dossier d'une installation existante
est renommé, ajouter `COMPOSE_PROJECT_NAME=demo-reprise-donnees` dans `.env`
avant de relancer les conteneurs, pour garder la base et l'application.

Les versions de PostgreSQL et d'Appsmith sont fixées dans `docker-compose.yml`.
Avant de changer de version d'Appsmith, consulter ses notes de version.

## Sauvegardes

La base est sauvegardée chaque nuit par le service `scheduler`, et chaque
sauvegarde est vérifiée par une restauration : voir la
[procédure de sauvegarde et de restauration](sauvegardes.md).

### Sauvegarde d'Appsmith

Le volume `appsmith-stacks` contient la configuration d'Appsmith et sa clé de
chiffrement. Il n'est pas sauvegardé : l'application se réinstalle à
l'identique à partir de `appsmith/ventes-du-cafe.json`. Le sauvegarder évite
seulement de la réinstaller.
