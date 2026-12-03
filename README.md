# Reprise de données : ventes d'un café

Démonstration associée à la prestation
[Reprendre et centraliser vos données](https://valentinbiard.fr/demonstrations/reprise-de-donnees).
Ce dépôt contient le code, la base cible et la documentation d'une reprise
de 10 000 ventes dans une base PostgreSQL.

## Données source

Jeu de données public
[Cafe Sales - Dirty Data for Cleaning Training](https://www.kaggle.com/datasets/ahmedmohamed2003/cafe-sales-dirty-data-for-cleaning-training)
(Kaggle) : 10 000 transactions décrites par un identifiant, un article, une
quantité, un prix unitaire, un montant, un moyen de paiement, un lieu de vente
et une date.

6 911 lignes (69 %) contiennent au moins une valeur vide, `ERROR` ou `UNKNOWN`.

## Résultats

| | Lignes | Part |
|---|---:|---:|
| Lignes complètes dans la source | 3 089 | 30,9 % |
| Lignes reprises après correction | 9 064 | 90,6 % |
| Lignes rejetées, avec leur motif | 936 | 9,4 % |

- Les valeurs manquantes sont complétées à partir du menu (un prix par
  article) et de la relation montant = quantité × prix unitaire. Un article
  n'est pas complété lorsque son prix est commun à deux articles.
- Le nombre de lignes, le chiffre d'affaires (80 041,50) et les quantités
  vendues (27 358) sont identiques dans les données nettoyées et dans la base.
- Le schéma de la base impose six règles sur les ventes : article présent au
  menu, prix conforme au menu, montant égal à quantité × prix unitaire,
  quantité positive, moyen de paiement et lieu de vente connus. Une insertion
  qui ne les respecte pas est refusée.

## Contenu du dépôt

| Élément | Description |
|---|---|
| [Notebook](notebooks/demo.ipynb) | Déroulé de la reprise avec ses résultats, lisible sur GitHub |
| [Schéma PostgreSQL](db/schema.sql) | Tables et règles de la base cible |
| [Dictionnaire de données](docs/dictionnaire-de-donnees.md) | Description de chaque table et de chaque colonne |
| [Règles qualité](docs/regles-qualite.md) | Corrections appliquées et critères de rejet |
| [Documentation technique](docs/technique.md) | Installation, exécution et tests |

## Suite

Une seconde démonstration, en préparation, portera sur l'exploitation de
cette base dans une application web : formulaires de saisie, tableaux de
bord et modification des données.

## Contact

Valentin Biard, ingénieur data ·
[valentinbiard.fr](https://valentinbiard.fr) ·
[Contact](https://valentinbiard.fr/contact) ·
[LinkedIn](https://fr.linkedin.com/in/valentin-biard)
