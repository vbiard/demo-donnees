# Documentation technique

Comment installer, lancer et faire évoluer la démo. Pour la présentation du
projet et de ses résultats, voir le [README](../README.md).

## Prérequis

- [uv](https://docs.astral.sh/uv/)
- Python 3.15 (installé automatiquement par uv si besoin)
- [Docker](https://docs.docker.com/get-docker/) avec Docker Compose, pour la base PostgreSQL

Le jeu de données est public : aucun compte Kaggle n'est nécessaire.

## Lancer la démo

```bash
uv sync
cp .env.example .env      # identifiants de la base, à adapter
docker compose up -d      # démarre PostgreSQL
```

Ouvrir ensuite [notebooks/demo.ipynb](../notebooks/demo.ipynb) dans VS Code ou
Jupyter, sélectionner le kernel du `.venv` du projet et exécuter toutes les
cellules. Le notebook télécharge les données au premier lancement.

Pour exécuter la reprise complète sans le notebook, et afficher le bilan :

```bash
uv run demo-reprise-donnees
```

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
- `menu_items`, `payment_methods`, `locations` : les référentiels.

Le détail de chaque table est dans le [dictionnaire de données](dictionnaire-de-donnees.md).

## Tests

```bash
uv run pytest
```

Les tests couvrent :

- les règles de correction ;
- le chargement en base et les règles imposées par la base ;
- la cohérence entre le [dictionnaire de données](dictionnaire-de-donnees.md)
  et le schéma réel ;
- les chiffres du README, sur le jeu réel.

Les tests qui utilisent la base travaillent sur une base de test séparée
(`cafe_sales_test`), et sont ignorés si PostgreSQL n'est pas démarré. Ceux sur
le jeu réel sont ignorés tant que les données n'ont pas été téléchargées.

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
db/
    schema.sql    # schéma cible et règles métier
docs/             # dictionnaire de données, règles qualité, documentation technique
notebooks/
    demo.ipynb    # le déroulé de la démo
tests/            # tests pytest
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
