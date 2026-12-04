# Règles qualité

Ce document décrit comment chaque valeur de la source est contrôlée, corrigée
ou rejetée pendant la reprise. Le code correspondant est dans
[transform.py](../src/demo_reprise_donnees/transform.py), et l'effet de chaque
règle sur les données réelles est chiffré dans le
[notebook de démonstration](../notebooks/demo.ipynb).

## Démarche

- Une valeur manquante est complétée uniquement lorsqu'elle se déduit
  d'autres colonnes (section 3). Sinon, elle reste vide.
- Les lignes non reprises sont conservées avec le motif du rejet (section 5).
- La reprise se relance en une commande et produit le même résultat.
- Les règles métier sont aussi définies dans la base cible, qui refuse les
  écritures non conformes, y compris après la reprise (voir le
  [dictionnaire de données](dictionnaire-de-donnees.md)).

## 1. Détection des valeurs invalides

Trois formes de valeurs invalides sont présentes dans la source, dans toutes
les colonnes sauf l'identifiant de transaction :

| Valeur | Signification |
|---|---|
| vide | Valeur non renseignée |
| `ERROR` | Erreur lors de l'export |
| `UNKNOWN` | Valeur inconnue du système source |

Elles sont toutes traitées comme une valeur manquante. Les colonnes sont
ensuite converties dans leur type cible : quantité en entier, prix et montant
en décimal, date en date.

## 2. Référentiels utilisés

Les déductions s'appuient sur deux sources :

- le menu, où chaque article a un prix unitaire fixe (voir la table
  `menu_items` du [dictionnaire](dictionnaire-de-donnees.md#menu_items--menu)).
  Dans un projet réel, il est fourni par l'entreprise ; ici, il vient de la
  description du jeu de données ;
- la relation `montant = quantité × prix unitaire`, vérifiée sur toutes les
  lignes de la source où ces trois valeurs sont renseignées.

## 3. Règles de déduction

| # | Valeur manquante | Déduite de | Condition |
|---|---|---|---|
| R1 | Prix unitaire | Article, via le menu | — |
| R2 | Article | Prix unitaire, via le menu | Le prix correspond à un seul article. Les prix 3,00 (Cake, Juice) et 4,00 (Sandwich, Smoothie) sont communs à deux articles : l'article n'est pas complété. |
| R3 | Montant | Quantité × prix unitaire | — |
| R4 | Prix unitaire | Montant ÷ quantité | — |
| R5 | Quantité | Montant ÷ prix unitaire | Le résultat est un nombre entier. |

Les règles s'alimentent entre elles. Par exemple, un prix retrouvé par R4 peut
ensuite identifier l'article par R2. Elles sont donc rejouées jusqu'à ce
qu'aucune nouvelle valeur ne soit déduite.

## 4. Valeurs facultatives

Le moyen de paiement et le lieu de vente ne sont pas indispensables
pour exploiter une vente. Quand ils manquent, la ligne est reprise et la
valeur reste vide.

## 5. Rejet

Une ligne est rejetée s'il lui manque encore, après les déductions, une
des valeurs obligatoires suivantes :

- l'article ;
- la quantité ;
- le prix unitaire ;
- le montant ;
- la date.

Le motif liste les valeurs manquantes, par exemple « Non renseigné : article,
date ». Les lignes rejetées sont chargées dans la table `sales_rejects` et
exportées dans `data/target/rejects.csv`, pour que l'entreprise puisse les
compléter à partir de ses propres documents.

## 6. Contrôles après chargement

| Contrôle | Attendu |
|---|---|
| Aucune valeur obligatoire manquante dans les ventes reprises | ✅ |
| Montant = quantité × prix unitaire sur toutes les ventes | ✅ |
| Prix unitaire conforme au menu sur toutes les ventes | ✅ |
| Identifiants de transaction uniques | ✅ |
| Ventes reprises + rejets = lignes de la source | ✅ |
| Nombre de lignes, chiffre d'affaires et quantités identiques avant et après chargement | ✅ |

Ces contrôles sont exécutés dans le notebook et par les tests automatisés.
