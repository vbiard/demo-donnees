# Démo de reprise de données : ventes d'un café

Ce dépôt est la démonstration complète, code compris, de la prestation
**[Reprendre et centraliser vos données](https://valentinbiard.fr/demonstrations/reprise-de-donnees)** :
partir d'un fichier de ventes inexploitable et en faire une base de données
fiable, sans rien inventer et sans rien perdre en silence.

## Le point de départ

Un export de **10 000 ventes** d'un café, comme on en trouve dans beaucoup
d'entreprises : **69 % des lignes** contiennent au moins une valeur vide,
erronée ou inconnue. Article, quantité, prix, montant, date : aucune colonne
n'est épargnée.

> Les données sont un jeu public ([Kaggle](https://www.kaggle.com/datasets/ahmedmohamed2003/cafe-sales-dirty-data-for-cleaning-training)),
> conçu pour reproduire les défauts d'un fichier réel.

## Le résultat

<table>
  <tr>
    <td align="center"><h3>31 %</h3>des ventes exploitables<br>sans traitement</td>
    <td align="center"><h3>→</h3></td>
    <td align="center"><h3>91 %</h3>des ventes reprises<br>après correction</td>
  </tr>
</table>

- **9 064 ventes sur 10 000** sont reprises dans une base PostgreSQL, contre
  3 089 si l'on s'était contenté d'écarter les lignes incomplètes.
- **Aucune valeur n'est devinée** : une information manquante n'est complétée
  que lorsqu'elle se déduit avec certitude des autres (le prix d'un article
  connu, un montant égal à quantité × prix…).
- **Les 936 lignes irrécupérables ne sont pas perdues** : elles sont isolées,
  chacune avec le motif de son rejet, prêtes à être traitées par le métier.
- **Zéro écart** : nombre de ventes, chiffre d'affaires et quantités sont
  identiques avant et après le chargement.
- **La base se protège elle-même** : un prix différent du menu, un montant
  faux ou un article inconnu sont refusés, y compris pour les saisies futures.

## Voir la démonstration

Le **[notebook de démonstration](notebooks/demo.ipynb)** déroule toute la
reprise, étape par étape, avec ses résultats. Il se lit directement sur
GitHub, sans rien installer :

1. Récupération des données brutes
2. État des lieux de la qualité
3. Règles de correction
4. Bilan de la reprise
5. Chargement dans PostgreSQL et rapprochement
6. Une base qui se protège : tentatives d'insertion de données incohérentes

## Ce que vous recevez avec une reprise

Les livrables d'une reprise sont présents dans ce dépôt, sur les données de
démonstration :

| Livrable | Dans ce dépôt |
|---|---|
| Une base de données propre, dont les règles métier sont garanties | [Schéma PostgreSQL](db/schema.sql) |
| Le dictionnaire de données : ce que contient chaque table et chaque colonne | [Dictionnaire de données](docs/dictionnaire-de-donnees.md) |
| Les règles qualité : ce qui a été corrigé, comment, et ce qui a été rejeté | [Règles qualité](docs/regles-qualite.md) |
| La liste des lignes rejetées, avec leur motif | Table `sales_rejects` et fichier CSV |
| Une reprise rejouable à l'identique, en une commande | [Documentation technique](docs/technique.md) |

## Et ensuite ?

Une fois les données fiables, elles peuvent enfin être utilisées au quotidien :
formulaires de saisie, tableaux de bord, modification des données avec
vérification automatique. C'est l'objet de la seconde partie de cette
démonstration, en préparation.

## Vos données ressemblent à ça ?

Fichiers Excel éparpillés, doublons, valeurs manquantes, export d'un ancien
logiciel : **[décrivez-moi votre contexte](https://valentinbiard.fr/contact)**,
je vous propose une solution adaptée.

**Valentin Biard**, ingénieur data · [valentinbiard.fr](https://valentinbiard.fr) ·
[LinkedIn](https://fr.linkedin.com/in/valentin-biard)

---

*Pour installer et lancer la démo vous-même : [documentation technique](docs/technique.md).*
