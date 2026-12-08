# Documentation technique

Comment installer, lancer et faire évoluer la démo en local. L'installation
sur un serveur est décrite dans le [guide de déploiement](deploiement.md). Pour la présentation du
projet et de ses résultats, voir le [README](../README.md).

## Prérequis

- [uv](https://docs.astral.sh/uv/)
- Python 3.15 (installé automatiquement par uv si besoin)
- [Docker](https://docs.docker.com/get-docker/) avec Docker Compose, pour PostgreSQL et Appsmith
- Environ 2 Go de mémoire libre pour Appsmith

Le jeu de données est public : aucun compte Kaggle n'est nécessaire.

## Lancer la démo

```bash
uv sync
cp .env.example .env      # identifiants, à adapter
docker compose up -d      # démarre PostgreSQL et Appsmith
```

Ouvrir ensuite [notebooks/demo.ipynb](../notebooks/demo.ipynb) dans VS Code ou
Jupyter, sélectionner le kernel du `.venv` du projet et exécuter toutes les
cellules. Le notebook télécharge les données au premier lancement.

Pour exécuter la reprise complète sans le notebook, et afficher le bilan :

```bash
uv run demo-reprise-donnees
```

## Lancer l'application Appsmith

Après le chargement des données (notebook ou `uv run demo-reprise-donnees`) :

```bash
uv run appsmith-setup
```

La commande attend qu'Appsmith soit démarré (quelques minutes au premier
lancement), crée le compte administrateur défini dans `.env`
(`APPSMITH_ADMIN_EMAIL`, `APPSMITH_ADMIN_PASSWORD`) et ferme l'inscription
publique. Elle importe ensuite l'application, la connecte à PostgreSQL avec le
rôle `cafe_app` (mot de passe `APP_DB_PASSWORD`), la publie en accès public et
affiche son adresse, de la forme
`http://localhost:8080/app/ventes-du-cafe/tableau-de-bord-<identifiant>`.

L'éditeur est accessible sur <http://localhost:8080> avec le compte
administrateur. Relancer `appsmith-setup` met l'application à jour avec la
version du dépôt, sans changer son adresse.

Recharger les données (`uv run demo-reprise-donnees`) remet la base dans son
état d'origine. Les ventes saisies dans l'application sont alors perdues.

## Étapes de la reprise

1. **Extraction** : téléchargement du CSV dans `data/raw/` et lecture en texte
   brut, pour conserver les valeurs invalides telles quelles.
2. **État des lieux** : comptage des valeurs invalides par colonne.
3. **Correction** : déduction des valeurs manquantes à partir du menu et de la
   relation `montant = quantité × prix`, détaillée dans les
   [règles qualité](regles-qualite.md).
4. **Rejet** : les lignes auxquelles il manque encore une valeur obligatoire
   sont isolées, avec leur motif.
5. **Chargement** : écriture dans PostgreSQL, en une seule transaction, dans
   un schéma qui impose les règles métier ([db/schema.sql](../db/schema.sql)),
   puis rapprochement source / cible.

La base contient :

- `sales` : les ventes reprises ;
- `sales_rejects` : les lignes rejetées et leur motif, aussi exportées dans
  `data/target/rejects.csv` ;
- `menu_items`, `payment_methods`, `locations` : les référentiels ;
- `backup_log`, `import_log` et `import_rejects` : l'historique des
  sauvegardes et des imports, créé par
  [db/operations.sql](../db/operations.sql) et conservé d'un chargement à
  l'autre.

Le détail de chaque table est dans le [dictionnaire de données](dictionnaire-de-donnees.md).

## Application Appsmith

L'application repose sur [db/app.sql](../db/app.sql), exécuté à chaque
chargement :

- des vues (`sales_kpis`, `sales_by_month`, `sales_by_item`,
  `sales_by_payment_method`, `sales_by_location`) qui calculent les chiffres
  du tableau de bord ;
- la table `constraint_messages`, qui associe chaque règle de la table
  `sales` au message affiché quand une saisie est refusée ;
- les droits du rôle `cafe_app` : lecture des ventes, des référentiels et
  des vues, ajout et modification des ventes. Il ne peut pas supprimer de
  vente ni modifier la référence source d'une vente reprise.

Les pages Imports et Sauvegardes lisent les tables `import_log`,
`import_rejects` et `backup_log`, en lecture seule.

Dans Appsmith, chaque page contient ses requêtes SQL. Les pages Ventes et
Nouvelle vente ont aussi un objet JavaScript (`SalesActions`,
`NewSaleActions`) qui lance l'enregistrement. En cas de refus, il retrouve la
règle concernée dans le message d'erreur de PostgreSQL et affiche le message
correspondant.

Les vérifications sont faites par la base : l'application ne fait que
proposer des valeurs (prix du menu, montant) et afficher les refus.

### Versionner une modification de l'application

L'application versionnée est [appsmith/ventes-du-cafe.json](../appsmith/ventes-du-cafe.json).
Après une modification dans l'éditeur :

1. dans l'éditeur, cliquer sur le nom de l'application puis sur *Export application* ;
2. remplacer le fichier du dépôt par l'export, mis en forme pour que les
   diffs restent lisibles :

```bash
uv run python -m json.tool --indent 2 --no-ensure-ascii \
    ~/Téléchargements/ventes-du-cafe.json appsmith/ventes-du-cafe.json
```

L'export ne contient aucun identifiant de connexion : ils sont renseignés par
`appsmith-setup` à l'installation.

## Import quotidien

Les commandes `cash-register-export` (caisse simulée) et `data-import` sont
décrites dans l'[import quotidien](imports.md). L'import réutilise les
fonctions de la reprise : lecture (`extract.py`), règles de correction
(`transform.py`) et écriture en base (`load.py`).

## Rapport mensuel

La commande `monthly-report` est décrite dans le
[rapport mensuel](rapports.md). Le PDF est mis en page par
[WeasyPrint](https://weasyprint.org), qui a besoin de la bibliothèque Pango et
d'une police : l'image du service `tools` contient Pango et la police Inter.
Pour générer les rapports ou lancer leurs tests en local, installer Pango
comme indiqué dans la
[documentation de WeasyPrint](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html).

## Sauvegardes

Les commandes `db-backup` et `db-restore` sont décrites dans la
[procédure de sauvegarde](sauvegardes.md). Elles utilisent `pg_dump` et
`pg_restore`, dans une version au moins égale à celle du serveur
(PostgreSQL 18). L'image du service `tools` les contient :

```bash
docker compose run --rm tools db-backup
```

## Tests

```bash
uv run pytest
```

Les tests couvrent :

- les règles de correction ;
- le chargement en base et les règles imposées par la base ;
- la cohérence entre le [dictionnaire de données](dictionnaire-de-donnees.md)
  et le schéma réel ;
- les chiffres du README, sur le jeu réel ;
- les vues, les messages et les droits du rôle `cafe_app` ;
- l'export Appsmith : absence d'identifiants, écritures limitées à la table
  `sales`, exécution des requêtes de lecture avec le rôle `cafe_app` ;
- l'import : fichier de la caisse simulée, chargement, doublons, fichier
  d'un autre format, fichier refusé par la base ;
- le rapport mensuel : mois couvert, chiffres du mois, total des douze mois
  égal au tableau de bord, points clés, fichiers PDF et Excel ;
- les sauvegardes : règle de conservation, vérification par restauration,
  journal, restauration.

Les tests qui utilisent la base travaillent sur une base de test séparée
(`cafe_sales_test`), et sont ignorés si PostgreSQL n'est pas démarré. Ceux sur
le jeu réel sont ignorés tant que les données n'ont pas été téléchargées.
Ceux des sauvegardes sont ignorés si `pg_dump` n'est pas installé. Pour lancer
tous les tests dans l'image du service `tools`, sans rien installer :

```bash
docker compose run --rm -v .:/src:ro -w /src \
    -e UV_PROJECT_ENVIRONMENT=/tmp/venv -e UV_CACHE_DIR=/tmp/uv \
    tools uv run --frozen pytest -p no:cacheprovider
```

## Organisation du code

```
src/demo_reprise_donnees/
    config.py     # connexion à la base, lue depuis .env
    extract.py    # téléchargement et lecture des données brutes
    quality.py    # profil qualité (valeurs invalides)
    reference.py  # référentiels métier : menu, moyens de paiement, lieux
    transform.py  # normalisation, règles de déduction, rejets
    load.py       # modèle cible, chargement PostgreSQL, export des rejets
    pipeline.py   # enchaînement complet, utilisé par la commande
    appsmith.py   # installation de l'application (commande appsmith-setup)
    imports.py    # caisse simulée et import quotidien (cash-register-export, data-import)
    backup.py     # sauvegarde vérifiée et restauration (db-backup, db-restore)
    report.py     # rapport mensuel en PDF et en Excel (monthly-report)
    templates/
        report.html  # mise en page du rapport PDF
db/
    schema.sql    # schéma cible et règles métier
    app.sql       # vues, messages et droits utilisés par l'application
    operations.sql  # journaux des sauvegardes et des imports, conservés entre les chargements
appsmith/
    ventes-du-cafe.json  # export de l'application Appsmith
docs/             # dictionnaire de données, règles qualité, documentation technique, déploiement
    exemples/     # rapport mensuel de novembre 2023, en PDF et en Excel
notebooks/
    demo.ipynb    # le déroulé de la démo
tests/            # tests pytest
scheduler/
    crontab       # tâches planifiées, exécutées par le service scheduler
Dockerfile        # image des services tools et scheduler
docker-compose.yml       # PostgreSQL, Appsmith et les services tools et scheduler
docker-compose.prod.yml  # publication d'Appsmith en HTTPS sur un serveur
docker-compose.proxy.yml # publication derrière un reverse proxy existant
```

Le notebook ne contient que la présentation : toute la logique est dans le
paquet Python.

## Mettre à jour le notebook

Le notebook est versionné **avec ses résultats**, pour qu'ils soient lisibles
directement sur GitHub. Après une modification du code, le réexécuter en
entier avant de le committer, pour que les résultats affichés restent à jour :

```bash
uv run jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.record_timing=False notebooks/demo.ipynb
```

Cette commande donne un fichier identique d'une exécution à l'autre : seul un
changement réel des résultats apparaît dans le diff.
