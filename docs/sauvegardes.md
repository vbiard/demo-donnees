# Sauvegardes

Procédure de sauvegarde et de restauration de la base PostgreSQL. Les
commandes sont à lancer depuis le dossier de la démo, sur le serveur.

## Fonctionnement

Chaque nuit à 3 h 30 (heure du serveur, UTC sur la démo hébergée), le service
`scheduler` lance la commande `db-backup`, qui :

1. sauvegarde la base avec `pg_dump` dans le dossier `backups/`, dans un
   fichier nommé d'après la date et l'heure (UTC), par exemple
   `cafe_sales_2026-12-07_033000.dump` ;
2. vérifie la sauvegarde en la restaurant dans une base temporaire : le
   nombre de lignes de chaque table, le chiffre d'affaires et les quantités
   vendues doivent être identiques à ceux de la base au moment de la
   sauvegarde. La base temporaire est ensuite supprimée ;
3. supprime les sauvegardes trop anciennes, selon la
   [règle de conservation](#conservation) ;
4. enregistre le résultat dans la table
   [`backup_log`](dictionnaire-de-donnees.md#backup_log--sauvegardes).

La sauvegarde reste cohérente si l'application écrit pendant ce temps :
`pg_dump` lit la base dans l'état exact où les chiffres de contrôle ont été
calculés.

Sur la démo, la sauvegarde a lieu juste avant la réinitialisation de 4 h :
elle conserve les ventes saisies dans la journée.

## Conservation

Sont conservées :

- toutes les sauvegardes des 7 derniers jours ;
- la dernière sauvegarde de chacune des 4 dernières semaines.

Les sauvegardes trop anciennes ne sont supprimées qu'après une sauvegarde
vérifiée : en cas d'échecs répétés, les sauvegardes existantes restent en
place. Les durées se règlent dans
[backup.py](../src/demo_reprise_donnees/backup.py) (`KEEP_DAYS`,
`KEEP_WEEKS`).

## Suivre les sauvegardes

- La page **Sauvegardes** de l'application : dernière sauvegarde, résultat de
  sa vérification, nombre de sauvegardes disponibles et historique.
- Les journaux du service : `docker compose logs scheduler`. Une sauvegarde
  ou une vérification en échec y apparaît comme `job failed`.
- La table `backup_log`, qui garde une ligne par sauvegarde, avec son
  résultat et la date de suppression du fichier.

## Lancer une sauvegarde

```bash
docker compose run --rm tools db-backup
```

## Restaurer une sauvegarde

Choisir le fichier dans `backups/`, puis :

```bash
docker compose run --rm tools db-restore backups/cafe_sales_2026-12-07_033000.dump
```

La commande :

1. sauvegarde d'abord l'état actuel de la base, et vérifie cette sauvegarde,
   pour pouvoir revenir en arrière ;
2. remplace les tables, les vues et les données par celles de la sauvegarde,
   en une seule transaction : en cas d'erreur, la base reste inchangée ;
3. affiche le nombre de ventes et le chiffre d'affaires restaurés, et les
   compare à ceux enregistrés dans `backup_log` lors de la sauvegarde.

Les journaux des sauvegardes et des imports ne sont pas modifiés. Appsmith
n'a pas besoin d'être redémarré.

Si la base est illisible et que la sauvegarde préalable échoue, ajouter
`--no-backup-first`.

Sur la démo, la réinitialisation de 4 h recharge ensuite les données
d'origine.

## Restaurer sur un nouveau serveur

1. Installer la démo en suivant le [guide de déploiement](deploiement.md),
   jusqu'à `docker compose up -d` (sans charger les données).
2. Copier le fichier de sauvegarde dans `backups/`.
3. Lancer `db-restore` comme ci-dessus. La commande crée aussi le rôle
   `cafe_app` utilisé par l'application.
4. Installer l'application avec `appsmith-setup`.

## Copie hors du serveur

Les sauvegardes sont sur le même serveur que la base. Elles protègent d'une
erreur de manipulation ou d'une corruption de la base, mais pas de la perte du
serveur. Pour cela, le dossier `backups/` doit aussi être copié sur un autre
site, par exemple avec `rsync` ou `rclone` vers un stockage hébergé en France.
Cette copie n'est pas mise en place sur la démo.

## Ce qui n'est pas sauvegardé

- Les journaux `backup_log`, `import_log` et `import_rejects`,
  volontairement : restaurer une sauvegarde ne doit pas effacer l'historique
  des sauvegardes et des imports plus récents.
- La configuration d'Appsmith (volume `appsmith-stacks`) : l'application se
  réinstalle à partir de `appsmith/ventes-du-cafe.json` (voir le
  [guide de déploiement](deploiement.md#sauvegarde-dappsmith)).
