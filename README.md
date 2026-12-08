# Données d'un café : reprise, automatisation et sauvegardes

[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org)
[![Jupyter](https://img.shields.io/badge/Jupyter-F37626?logo=jupyter&logoColor=white)](https://jupyter.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![Appsmith](https://img.shields.io/badge/Appsmith-F86A2B?logo=appsmith&logoColor=white)](https://www.appsmith.com)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com)
[![uv](https://img.shields.io/badge/uv-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

Démonstration de la prestation
[Données](https://valentinbiard.fr/prestations#%F0%9F%93%8A-donnees),
présentée sur [valentinbiard.fr](https://valentinbiard.fr/demonstrations/donnees).
Ce dépôt contient cinq parties :

1. la reprise de 10 000 ventes dans une base PostgreSQL : code, base cible et
   documentation ;
2. une application web construite sur cette base avec Appsmith : tableau de
   bord, consultation et modification des ventes, saisie de nouvelles ventes,
   suivi des sauvegardes et des imports ;
3. l'import automatique des ventes exportées chaque jour par le logiciel de
   caisse ;
4. un rapport mensuel des ventes, généré automatiquement en PDF et en Excel ;
5. la sauvegarde automatique de la base, dont chaque sauvegarde est vérifiée
   par une restauration.

## Données source

Jeu de données public
[Cafe Sales - Dirty Data for Cleaning Training](https://www.kaggle.com/datasets/ahmedmohamed2003/cafe-sales-dirty-data-for-cleaning-training)
(Kaggle) : 10 000 transactions décrites par un identifiant, un article, une
quantité, un prix unitaire, un montant, un moyen de paiement, un lieu de vente
et une date.

6 911 lignes (69 %) contiennent au moins une valeur vide, `ERROR` ou `UNKNOWN`.

Le jeu de données est publié par Ahmed Mohamed (`ahmedmohamed2003` sur Kaggle)
sous licence [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Les extraits de données présents dans le notebook et les captures d'écran sont
sous la même licence ; le code est sous licence [MIT](LICENSE).

## Résultats de la reprise

| | Lignes | Part |
|---|---:|---:|
| Lignes de la source | 10 000 | 100 % |
| Reprises telles quelles | 3 089 | 30,9 % |
| Reprises après correction | 5 975 | 59,8 % |
| Rejetées, avec leur motif | 936 | 9,4 % |

Au total, 9 064 lignes (90,6 %) sont reprises dans la base.

- Les valeurs manquantes sont complétées à partir du menu (un prix par
  article) et de la relation montant = quantité × prix unitaire. Un article
  n'est pas complété lorsque son prix est commun à deux articles.
- Le nombre de lignes, le chiffre d'affaires (80 041,50) et les quantités
  vendues (27 358) sont identiques dans les données nettoyées et dans la base.
- La base de données vérifie six règles sur les ventes : article présent au
  menu, prix conforme au menu, montant égal à quantité × prix unitaire,
  quantité positive, moyen de paiement et lieu de vente connus. Un
  enregistrement qui ne les respecte pas est refusé.

## Application

L'application est construite avec
[Appsmith Community Edition](https://github.com/appsmithorg/appsmith), un
outil open source sans limite de nombre d'utilisateurs. Elle comporte cinq
pages.

[Ouvrir l'application de démonstration](https://appsmith.valentinbiard.fr/app/ventes-du-cafe/tableau-de-bord-6b12f17b309e562a806f58a7).
Elle est accessible sans compte. Chaque nuit, les données d'origine sont
rechargées, ce qui efface les ventes ajoutées ou modifiées, puis les ventes du
jour de la caisse sont importées. L'application affiche donc les 9 064 ventes
reprises et celles du dernier import.

**Tableau de bord** : nombre de ventes, chiffre d'affaires, montant moyen
d'une vente et articles vendus, puis chiffre d'affaires par mois et par
article, ventes par moyen de paiement et par lieu. Les chiffres sont calculés
par la base de données.

![Tableau de bord](docs/images/tableau-de-bord.png)

**Ventes** : liste des ventes, avec recherche et pagination. La sélection
d'une vente ouvre un formulaire de modification.

![Liste des ventes et formulaire de modification](docs/images/ventes.png)

**Nouvelle vente** : formulaire de saisie. Le prix unitaire et le montant
sont proposés d'après le menu et la quantité.

**Sauvegardes** : dernière sauvegarde, résultat de sa vérification et
historique des sauvegardes (voir [Sauvegardes](#sauvegardes)).

![Historique des sauvegardes](docs/images/sauvegardes.png)

**Imports** : dernier import des ventes de la caisse, historique des
fichiers importés et lignes écartées, avec leur motif (voir
[Import quotidien](#import-quotidien)).

![Imports des ventes de la caisse](docs/images/imports.png)

Les règles de contrôle sont appliquées par la base de données, pas par
l'application.
Une saisie ou une modification qui ne les respecte pas est refusée, et
l'application affiche le motif, par exemple : « Le montant doit être égal à
la quantité multipliée par le prix unitaire. »

L'application se connecte à la base avec un compte dédié, qui peut lire,
ajouter et modifier des ventes, mais pas les supprimer, ni modifier le menu,
les moyens de paiement ou les lieux de vente.

Les pages se modifient dans l'éditeur visuel d'Appsmith. L'application est
enregistrée dans ce dépôt, ce qui permet de suivre ses modifications et de la
réinstaller à l'identique sur un autre serveur.

## Import quotidien

Chaque nuit, le logiciel de caisse du café dépose les ventes du jour dans un
fichier CSV, au même format que le fichier repris et avec les mêmes défauts.
Le fichier est importé automatiquement :

- **Doublons** : les ventes répétées dans le fichier ou déjà présentes dans
  la base sont écartées.
- **Nettoyage** : les règles de correction de la reprise complètent les
  valeurs manquantes quand c'est possible ; les lignes incomplètes sont
  rejetées.
- **Chargement** : les lignes valides sont ajoutées aux ventes en une seule
  fois ; si la base refuse une ligne, rien n'est chargé.
- **Suivi** : chaque fichier importé et chaque ligne écartée, avec son motif,
  sont enregistrés dans la base et affichés dans la page Imports de
  l'application.

Sur la démo, la caisse est simulée : elle produit chaque jour un fichier
d'environ 30 ventes, avec quelques valeurs invalides et parfois une vente en
double. Par exemple, le fichier du 6 décembre compte 36 lignes : 33 sont
chargées, dont 6 après correction, 2 sont rejetées (date ou article
manquant) et 1 doublon est écarté.

## Rapport mensuel

Le 1er de chaque mois, le rapport des ventes du mois écoulé est généré
automatiquement, en deux fichiers :

- **PDF** d'une page : chiffre d'affaires, nombre de ventes, montant moyen et
  articles vendus, comparés au mois précédent ; points clés rédigés à partir
  des chiffres ; chiffre d'affaires par jour et par article ; répartition par
  moyen de paiement et par lieu de vente.
- **Excel** : les mêmes chiffres en tableaux, un graphique et la liste des
  ventes du mois, prêts à être filtrés ou réutilisés.

Les chiffres sont calculés avec les mêmes définitions que le tableau de bord
de l'application : additionnés sur l'année, ils redonnent ses totaux.

Exemple : le rapport de novembre 2023 (754 ventes, 6 650,00 de chiffre
d'affaires), en [PDF](docs/exemples/rapport_2023-11.pdf) et en
[Excel](docs/exemples/rapport_2023-11.xlsx).

![Rapport mensuel de novembre 2023](docs/images/rapport-mensuel.png)

## Sauvegardes

La base est sauvegardée automatiquement chaque nuit. Chaque sauvegarde est
ensuite vérifiée : elle est restaurée dans une base temporaire, qui doit
contenir le même nombre de lignes dans chaque table, le même chiffre
d'affaires et les mêmes quantités. Chaque sauvegarde conservée a donc déjà été
restaurée avec succès.

- **Conservation** : toutes les sauvegardes des 7 derniers jours, puis une
  par semaine pendant 4 semaines.
- **Historique** : chaque sauvegarde et le résultat de sa vérification sont
  enregistrés dans la base et affichés dans la page Sauvegardes de
  l'application.
- **Restauration** : une seule commande restaure une sauvegarde. Elle
  sauvegarde d'abord l'état actuel de la base, pour pouvoir revenir en
  arrière.

## Déroulé de la nuit

| Heure (UTC) | Tâche |
|---|---|
| 3 h 30 | Sauvegarde de la base, puis vérification par restauration |
| 4 h 00 | Réinitialisation de la démo : rechargement des données d'origine |
| 4 h 10 | Export des ventes du jour par la caisse simulée |
| 4 h 15 | Import du fichier de la caisse |
| 4 h 30, le 1er du mois | Rapport mensuel du mois écoulé, en PDF et en Excel |

Ces tâches sont définies dans le dépôt
([scheduler/crontab](scheduler/crontab)) et lancées par un service Docker :
rien n'est à configurer sur le serveur.

## Contenu du dépôt

Pour comprendre la reprise :

| Document | Contenu |
|---|---|
| [Notebook](notebooks/demo.ipynb) | Déroulé de la reprise, étape par étape, avec ses résultats |
| [Règles qualité](docs/regles-qualite.md) | Corrections appliquées et critères de rejet |
| [Dictionnaire de données](docs/dictionnaire-de-donnees.md) | Description de chaque table et de chaque colonne de la base |
| [Rapport d'exemple](docs/exemples/rapport_2023-11.pdf) | Rapport mensuel de novembre 2023, aussi en [Excel](docs/exemples/rapport_2023-11.xlsx) |

Pour installer ou modifier la démo :

| Élément | Contenu |
|---|---|
| [Documentation technique](docs/technique.md) | Installation, exécution et tests |
| [Déploiement](docs/deploiement.md) | Installation sur un serveur |
| [Import quotidien](docs/imports.md) | Fonctionnement et suivi de l'import des ventes de la caisse |
| [Rapport mensuel](docs/rapports.md) | Contenu, calcul et génération du rapport mensuel |
| [Sauvegardes](docs/sauvegardes.md) | Procédure de sauvegarde et de restauration |
| [Tâches planifiées](scheduler/crontab) | Horaires de la sauvegarde, de la réinitialisation, de l'import et du rapport |
| [Schéma PostgreSQL](db/schema.sql) | Tables et règles de la base |
| [Couche applicative](db/app.sql) | Calculs du tableau de bord, messages d'erreur et droits de l'application |
| [Journaux](db/operations.sql) | Historique des imports et des sauvegardes, conservé d'une nuit à l'autre |
| [Application Appsmith](appsmith/ventes-du-cafe.json) | Export de l'application, importable dans Appsmith |

## Contact

Valentin Biard, ingénieur data ·
[valentinbiard.fr](https://valentinbiard.fr) ·
[Contact](https://valentinbiard.fr/contact) ·
[LinkedIn](https://fr.linkedin.com/in/valentin-biard)
