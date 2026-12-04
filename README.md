# Reprise de données : ventes d'un café

Démonstration associée à la prestation
[Reprendre et centraliser vos données](https://valentinbiard.fr/demonstrations/reprise-de-donnees).
Ce dépôt contient deux parties :

1. la reprise de 10 000 ventes dans une base PostgreSQL : code, base cible et
   documentation ;
2. une application web construite sur cette base avec Appsmith : tableau de
   bord, consultation et modification des ventes, saisie de nouvelles ventes.

## Données source

Jeu de données public
[Cafe Sales - Dirty Data for Cleaning Training](https://www.kaggle.com/datasets/ahmedmohamed2003/cafe-sales-dirty-data-for-cleaning-training)
(Kaggle) : 10 000 transactions décrites par un identifiant, un article, une
quantité, un prix unitaire, un montant, un moyen de paiement, un lieu de vente
et une date.

6 911 lignes (69 %) contiennent au moins une valeur vide, `ERROR` ou `UNKNOWN`.

## Résultats de la reprise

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

## Application

L'application est construite avec
[Appsmith Community Edition](https://github.com/appsmithorg/appsmith), un
outil open source sans limite de nombre d'utilisateurs. Elle comporte trois
pages.

[Ouvrir l'application de démonstration](https://appsmith.valentinbiard.fr/app/ventes-du-cafe/tableau-de-bord-6b12f17b309e562a806f58a7).
Elle est accessible sans compte. Les ventes ajoutées ou modifiées sont
effacées chaque nuit, lorsque les données d'origine sont rechargées.

**Tableau de bord** : nombre de ventes, chiffre d'affaires, montant moyen
d'une vente et articles vendus, puis chiffre d'affaires par mois et par
article, ventes par moyen de paiement et par lieu. Les calculs sont faits par
des vues SQL de la base.

![Tableau de bord](docs/images/tableau-de-bord.png)

**Ventes** : liste des ventes, avec recherche et pagination. La sélection
d'une vente ouvre un formulaire de modification.

![Liste des ventes et formulaire de modification](docs/images/ventes.png)

**Nouvelle vente** : formulaire de saisie. Le prix unitaire et le montant
sont proposés d'après le menu et la quantité.

Les règles de contrôle sont appliquées par la base, pas par l'application.
Une saisie ou une modification qui ne les respecte pas est refusée, et
l'application affiche le motif, par exemple : « Le montant doit être égal à
la quantité multipliée par le prix unitaire. »

L'application se connecte à la base avec un rôle dédié, qui peut lire,
ajouter et modifier des ventes, mais pas les supprimer, ni modifier le menu
ou les référentiels.

Les pages et les requêtes se modifient dans l'éditeur visuel d'Appsmith.
L'application est versionnée dans le dépôt et s'installe sur un serveur avec
Docker, en quelques commandes.

## Contenu du dépôt

| Élément | Description |
|---|---|
| [Notebook](notebooks/demo.ipynb) | Déroulé de la reprise avec ses résultats, lisible sur GitHub |
| [Schéma PostgreSQL](db/schema.sql) | Tables et règles de la base cible |
| [Couche applicative](db/app.sql) | Vues du tableau de bord, messages d'erreur et droits de l'application |
| [Application Appsmith](appsmith/ventes-du-cafe.json) | Export de l'application, importable dans Appsmith |
| [Dictionnaire de données](docs/dictionnaire-de-donnees.md) | Description de chaque table et de chaque colonne |
| [Règles qualité](docs/regles-qualite.md) | Corrections appliquées et critères de rejet |
| [Documentation technique](docs/technique.md) | Installation, exécution et tests |
| [Déploiement](docs/deploiement.md) | Installation sur un serveur |

## Contact

Valentin Biard, ingénieur data ·
[valentinbiard.fr](https://valentinbiard.fr) ·
[Contact](https://valentinbiard.fr/contact) ·
[LinkedIn](https://fr.linkedin.com/in/valentin-biard)
