# Dictionnaire de données

Ce document décrit la base cible PostgreSQL produite par la reprise : chaque
table, chaque colonne, et les règles que la base impose. Le schéma complet est
dans [db/schema.sql](../db/schema.sql).

## Vue d'ensemble

| Table | Rôle | Lignes après reprise |
|---|---|---:|
| [`sales`](#sales--ventes) | Ventes reprises, une ligne par transaction | 9 064 |
| [`sales_rejects`](#sales_rejects--rejets) | Lignes de la source non reprises, avec leur motif | 936 |
| [`menu_items`](#menu_items--menu) | Référentiel : articles et prix unitaires | 8 |
| [`payment_methods`](#payment_methods--moyens-de-paiement) | Référentiel : moyens de paiement acceptés | 3 |
| [`locations`](#locations--lieux-de-vente) | Référentiel : lieux de vente | 2 |

```
menu_items ──< sales >── payment_methods
                  │
                  └──── locations

sales_rejects  (indépendante : données incomplètes, à traiter par le métier)
```

## `sales` : ventes

| Colonne | Type | Obligatoire | Description | Colonne source |
|---|---|:---:|---|---|
| `sale_id` | entier | ✅ | Identifiant technique, généré par la base. | — |
| `source_transaction_id` | texte | | Identifiant de la transaction dans le fichier source, conservé pour la traçabilité. Vide pour les ventes saisies après la reprise. Unique. | `Transaction ID` |
| `item` | texte | ✅ | Article vendu, présent dans le menu. | `Item` |
| `quantity` | entier | ✅ | Nombre d'unités vendues, strictement positif. | `Quantity` |
| `unit_price` | décimal (2 décimales) | ✅ | Prix unitaire, égal au prix de l'article dans le menu. | `Price Per Unit` |
| `total_amount` | décimal (2 décimales) | ✅ | Montant payé, égal à quantité × prix unitaire. | `Total Spent` |
| `payment_method` | texte | | Moyen de paiement. Vide quand il est inconnu dans la source. | `Payment Method` |
| `location` | texte | | Lieu de la vente. Vide quand il est inconnu dans la source. | `Location` |
| `transaction_date` | date | ✅ | Date de la vente. | `Transaction Date` |

**Règles imposées par la base :**

| Règle | Ce qu'elle garantit |
|---|---|
| `sales_item_known` | L'article existe dans le menu. |
| `sales_price_matches_menu` | Le prix unitaire est celui du menu pour cet article. |
| `sales_total_matches` | Le montant est égal à quantité × prix unitaire. |
| `sales_quantity_positive` | La quantité est strictement positive. |
| `sales_payment_method_known` | Le moyen de paiement, s'il est renseigné, fait partie des moyens acceptés. |
| `sales_location_known` | Le lieu, s'il est renseigné, fait partie des lieux connus. |
| `sales_source_transaction_id_key` | Une transaction source n'est reprise qu'une fois. |

Une écriture qui enfreint une de ces règles est refusée, quelle que soit son
origine (script, application, saisie manuelle), et l'erreur indique le nom de
la règle.

## `sales_rejects` : rejets

Lignes de la source qui n'ont pas pu être reprises, même après correction. Les
colonnes reprennent celles de `sales`, avec les valeurs obtenues après
nettoyage, mais **toutes sont facultatives** : ces lignes sont incomplètes par
nature. Elles sont aussi exportées dans `data/target/rejects.csv`.

| Colonne | Type | Obligatoire | Description |
|---|---|:---:|---|
| `reject_id` | entier | ✅ | Identifiant technique, généré par la base. |
| `source_transaction_id` | texte | ✅ | Identifiant de la transaction dans le fichier source. Unique (`sales_rejects_source_transaction_id_key`). |
| `item`, `quantity`, `unit_price`, `total_amount`, `payment_method`, `location`, `transaction_date` | comme dans `sales` | | Valeurs disponibles après nettoyage. |
| `reject_reason` | texte | ✅ | Valeurs obligatoires encore manquantes, par exemple « Missing Item, Transaction Date ». |

## `menu_items` : menu

| Colonne | Type | Obligatoire | Description |
|---|---|:---:|---|
| `item` | texte | ✅ | Nom de l'article. Clé primaire. |
| `unit_price` | décimal (2 décimales) | ✅ | Prix unitaire, strictement positif (`menu_items_price_positive`). |

Le couple article / prix est unique (`menu_items_item_price_key`) : c'est ce
qui permet à la règle `sales_price_matches_menu` de vérifier le prix d'une vente.

Contenu :

| Article | Prix unitaire |
|---|---:|
| Cake | 3,00 |
| Coffee | 2,00 |
| Cookie | 1,00 |
| Juice | 3,00 |
| Salad | 5,00 |
| Sandwich | 4,00 |
| Smoothie | 4,00 |
| Tea | 1,50 |

> **Simplification de la démo :** chaque article a un prix unique et fixe,
> comme dans les données source. Pour gérer des changements de prix dans le
> temps, il faudrait historiser les prix (prix valable à une date donnée).

## `payment_methods` : moyens de paiement

| Colonne | Type | Obligatoire | Description |
|---|---|:---:|---|
| `payment_method` | texte | ✅ | Moyen de paiement accepté. Clé primaire. |

Contenu : `Cash`, `Credit Card`, `Digital Wallet`.

## `locations` : lieux de vente

| Colonne | Type | Obligatoire | Description |
|---|---|:---:|---|
| `location` | texte | ✅ | Lieu de vente. Clé primaire. |

Contenu : `In-store` (sur place), `Takeaway` (à emporter).
