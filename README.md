# Démo de reprise de données : ventes d'un café

Démonstration d'une reprise de données de bout en bout : partir d'un export
source « sale », le fiabiliser, puis le charger dans une base cible, avec un
bilan chiffré et traçable à chaque étape.

Les données utilisées sont le jeu public Kaggle
[Cafe Sales - Dirty Data for Cleaning Training](https://www.kaggle.com/datasets/ahmedmohamed2003/cafe-sales-dirty-data-for-cleaning-training) :
10 000 ventes d'un café, dont 69 % contiennent au moins une valeur invalide
(vide, `ERROR` ou `UNKNOWN`).

## Résultat

| | Lignes | % de la source |
|---|---:|---:|
| Source | 10 000 | 100 |
| Reprises sans correction | 3 089 | 30,9 |
| **Reprises après correction** | **9 064** | **90,6** |
| Rejetées, avec motif | 936 | 9,4 |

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

Ouvrir ensuite [notebooks/demo.ipynb](notebooks/demo.ipynb) dans VS Code ou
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
3. **Correction** : déduction des valeurs manquantes à partir du menu (prix
   fixe par article) et de la relation `total = quantité × prix`. Les colonnes
   facultatives (moyen de paiement, lieu) restent vides si l'information manque.
4. **Rejet** : les lignes auxquelles il manque encore une valeur obligatoire
   sont isolées, avec leur motif.
5. **Chargement** : écriture dans PostgreSQL, en une seule transaction, dans
   un schéma qui impose les règles métier ([db/schema.sql](db/schema.sql)),
   puis rapprochement source / cible.

La base contient :

- `sales` : les ventes reprises ;
- `sales_rejects` : les lignes rejetées et leur motif, aussi exportées dans
  `data/target/rejects.csv` ;
- `menu_items`, `payment_methods`, `locations` : les référentiels.

## Tests

```bash
uv run pytest
```

Les tests couvrent les règles de correction, le chargement en base et ses
contraintes, et les chiffres de ce README sur le jeu réel. Les tests de
chargement utilisent une base de test séparée, et sont ignorés si PostgreSQL
n'est pas démarré ; ceux sur le jeu réel, tant que les données n'ont pas été
téléchargées.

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
notebooks/
    demo.ipynb    # le déroulé de la démo
tests/            # tests pytest
```

Le notebook ne contient que la présentation : toute la logique est dans le
paquet Python.

Le notebook est versionné **avec ses résultats**, pour qu'ils soient lisibles
directement sur GitHub. Après une modification du code, le réexécuter en
entier avant de le committer, pour que les résultats affichés restent à jour :

```bash
uv run jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.record_timing=False notebooks/demo.ipynb
```

Cette commande donne un fichier identique d'une exécution à l'autre : seul un
changement réel des résultats apparaît dans le diff.
