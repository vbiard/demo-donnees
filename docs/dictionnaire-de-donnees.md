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

sales_rejects  (indépendante : lignes incomplètes, à compléter par l'entreprise)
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
| `sales_date_in_demo_period` | La date est comprise en 2023, la période du jeu de données. Ajoutée par la [couche applicative](#couche-applicative), pour que les tableaux de bord de la démonstration restent lisibles. |

Une écriture qui enfreint une de ces règles est refusée, quelle que soit son
origine (script, application, saisie manuelle), et l'erreur indique le nom de
la règle.

## `sales_rejects` : rejets

Lignes de la source qui n'ont pas pu être reprises, même après correction. Les
colonnes reprennent celles de `sales`, avec les valeurs obtenues après
nettoyage, mais toutes sont facultatives, puisque ces lignes sont incomplètes. Elles sont aussi exportées dans `data/target/rejects.csv`.

| Colonne | Type | Obligatoire | Description |
|---|---|:---:|---|
| `reject_id` | entier | ✅ | Identifiant technique, généré par la base. |
| `source_transaction_id` | texte | ✅ | Identifiant de la transaction dans le fichier source. Unique (`sales_rejects_source_transaction_id_key`). |
| `item`, `quantity`, `unit_price`, `total_amount`, `payment_method`, `location`, `transaction_date` | comme dans `sales` | | Valeurs disponibles après nettoyage. |
| `reject_reason` | texte | ✅ | Valeurs obligatoires encore manquantes, par exemple « Non renseigné : article, date ». |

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

Dans cette démonstration, chaque article a un prix unique et fixe, comme dans
les données source. Pour gérer des changements de prix dans le temps, il
faudrait conserver l'historique des prix, avec leur date de validité.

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

# Couche applicative

Objets créés par [db/app.sql](../db/app.sql) pour l'application de
consultation et de saisie. Ils sont recréés à chaque chargement.

## `constraint_messages` : messages des règles

Message affiché par l'application lorsque la base refuse une écriture.

| Colonne | Type | Obligatoire | Description |
|---|---|:---:|---|
| `constraint_name` | texte | ✅ | Nom de la règle de la base, par exemple `sales_total_matches`. Clé primaire. |
| `message` | texte | ✅ | Message en français, par exemple « Le montant doit être égal à la quantité multipliée par le prix unitaire. » |

## `sales_kpis` : indicateurs

Vue sur l'ensemble des ventes, une seule ligne.

| Colonne | Type | Description |
|---|---|---|
| `sales_count` | entier | Nombre de ventes. |
| `revenue` | décimal | Chiffre d'affaires. |
| `quantity` | entier | Quantités vendues. |
| `average_basket` | décimal | Montant moyen d'une vente. |
| `first_date` | date | Date de la première vente. |
| `last_date` | date | Date de la dernière vente. |

## `sales_by_month` : ventes par mois

| Colonne | Type | Description |
|---|---|---|
| `month` | date | Premier jour du mois. |
| `sales_count` | entier | Nombre de ventes. |
| `revenue` | décimal | Chiffre d'affaires. |
| `quantity` | entier | Quantités vendues. |

## `sales_by_item` : ventes par article

| Colonne | Type | Description |
|---|---|---|
| `item` | texte | Article. |
| `sales_count` | entier | Nombre de ventes. |
| `revenue` | décimal | Chiffre d'affaires. |
| `quantity` | entier | Quantités vendues. |

## `sales_by_payment_method` : ventes par moyen de paiement

| Colonne | Type | Description |
|---|---|---|
| `payment_method` | texte | Moyen de paiement, ou « Non renseigné ». |
| `sales_count` | entier | Nombre de ventes. |
| `revenue` | décimal | Chiffre d'affaires. |

## `sales_by_location` : ventes par lieu

| Colonne | Type | Description |
|---|---|---|
| `location` | texte | Lieu de vente, ou « Non renseigné ». |
| `sales_count` | entier | Nombre de ventes. |
| `revenue` | décimal | Chiffre d'affaires. |

## Droits de l'application

L'application se connecte avec le rôle `cafe_app`, dont le mot de passe est
défini dans `.env` (`APP_DB_PASSWORD`). Ce rôle peut :

- lire les référentiels, les messages des règles, les vues, les ventes et les
  journaux des sauvegardes et des imports ;
- ajouter des ventes et modifier leurs colonnes métier (article, quantité,
  prix, montant, moyen de paiement, lieu, date).

Il ne peut pas supprimer de ventes, modifier les identifiants, lire les
rejets, modifier les référentiels ni changer la structure de la base.

## Limite d'ajouts de ventes

Le déclencheur `sales_insert_limit` refuse les ajouts de ventes du rôle
`cafe_app` au-delà de 500 depuis le dernier chargement. La séquence
`app_insert_counter` compte les tentatives d'ajout, y compris celles refusées
par une autre règle. Le chargement remet le compteur à zéro ; sur la démo
hébergée, il a lieu chaque nuit. Les ventes chargées depuis la source ne sont
pas concernées.

# Journal des opérations

Tables créées par [db/operations.sql](../db/operations.sql). Contrairement
aux autres, elles ne sont pas recréées au chargement : leur historique est
conservé. Elles ne sont pas incluses dans les sauvegardes, pour que la
restauration d'une sauvegarde ne modifie pas l'historique.

## `backup_log` : sauvegardes

Une ligne par sauvegarde, écrite par la commande `db-backup` (voir la
[procédure de sauvegarde](sauvegardes.md)). L'application peut la lire.

| Colonne | Type | Obligatoire | Description |
|---|---|:---:|---|
| `backup_id` | entier | ✅ | Identifiant technique, généré par la base. |
| `started_at` | date et heure | ✅ | Début de la sauvegarde. |
| `duration_seconds` | décimal | ✅ | Durée de la sauvegarde et de sa vérification, en secondes. |
| `file_name` | texte | | Fichier de sauvegarde, dans le dossier `backups/`. Vide si la sauvegarde a échoué. |
| `size_bytes` | entier | | Taille du fichier, en octets. |
| `sales_count` | entier | | Nombre de ventes au moment de la sauvegarde. |
| `revenue` | décimal | | Chiffre d'affaires au moment de la sauvegarde. |
| `succeeded` | booléen | ✅ | Vrai si la sauvegarde a réussi et si sa restauration dans une base temporaire a retrouvé les mêmes données. |
| `message` | texte | ✅ | Résultat, en français, par exemple « Restauration vérifiée : 6 tables identiques, dont 9 064 ventes. » |
| `removed_at` | date et heure | | Date de suppression du fichier par la règle de conservation. Vide tant qu'il est conservé. |

## `import_log` : imports

Une ligne par fichier importé, écrite par la commande `data-import` (voir
l'[import quotidien](imports.md)). L'application peut la lire.

| Colonne | Type | Obligatoire | Description |
|---|---|:---:|---|
| `import_id` | entier | ✅ | Identifiant technique, généré par la base. |
| `imported_at` | date et heure | ✅ | Date de l'import. |
| `file_name` | texte | ✅ | Nom du fichier importé. |
| `rows_read` | entier | ✅ | Nombre de lignes du fichier, hors en-tête. |
| `rows_loaded` | entier | ✅ | Lignes chargées dans `sales`. |
| `rows_corrected` | entier | ✅ | Parmi les lignes chargées, celles qui contenaient une valeur invalide, complétée ou laissée vide par les règles de correction. |
| `rows_rejected` | entier | ✅ | Lignes rejetées car incomplètes. |
| `rows_duplicate` | entier | ✅ | Lignes écartées car déjà présentes dans le fichier ou dans la base. |
| `succeeded` | booléen | ✅ | Faux si le fichier n'a pas pu être lu ou chargé : aucune ligne n'est alors chargée. |
| `message` | texte | ✅ | Résultat, en français, par exemple « 35 lignes : 32 chargées (dont 5 corrigées), 2 rejetées, 1 doublon écarté. » |

## `import_rejects` : lignes écartées à l'import

Lignes des fichiers importés qui n'ont pas été chargées, telles qu'elles
figurent dans le fichier, avec leur motif. L'application peut la lire.

| Colonne | Type | Obligatoire | Description |
|---|---|:---:|---|
| `import_reject_id` | entier | ✅ | Identifiant technique, généré par la base. |
| `import_id` | entier | ✅ | Import concerné, dans `import_log`. |
| `line_number` | entier | ✅ | Numéro de la ligne dans le fichier, l'en-tête étant la ligne 1. |
| `source_transaction_id` | texte | | Identifiant de la transaction, tel que dans le fichier. |
| `item` | texte | | Article, tel que dans le fichier. |
| `quantity` | texte | | Quantité, telle que dans le fichier. |
| `unit_price` | texte | | Prix unitaire, tel que dans le fichier. |
| `total_amount` | texte | | Montant, tel que dans le fichier. |
| `payment_method` | texte | | Moyen de paiement, tel que dans le fichier. |
| `location` | texte | | Lieu de vente, tel que dans le fichier. |
| `transaction_date` | texte | | Date, telle que dans le fichier. |
| `reject_reason` | texte | ✅ | Motif : valeurs obligatoires manquantes (« Non renseigné : date ») ou doublon (« Doublon : ligne répétée dans le fichier », « Doublon : vente déjà présente dans la base »). |

Règle : `import_rejects_import_known`, l'import doit exister dans
`import_log`.
