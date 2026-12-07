# Import quotidien

Import automatique des ventes exportées chaque jour par le logiciel de caisse
du café. Les commandes sont à lancer depuis le dossier de la démo, sur le
serveur.

## Scénario

Chaque nuit, le logiciel de caisse dépose les ventes du jour dans le dossier
`imports/`, dans un fichier CSV au même format que le fichier repris
(identifiant, article, quantité, prix unitaire, montant, moyen de paiement,
lieu, date). Comme le fichier repris, il peut contenir des valeurs manquantes
ou invalides, et une même vente peut y figurer deux fois.

Sur la démo, la caisse est simulée par la commande `cash-register-export`.
Les données de démonstration couvrant 2023, le fichier du jour porte sur le
même jour de 2023, par exemple `caisse_2023-12-07.csv` le 7 décembre.

## Fonctionnement

À 4 h 15, le service `scheduler` lance la commande `data-import`, qui traite
chaque fichier en attente dans `imports/` :

1. **Doublons** : les lignes répétées dans le fichier, et les ventes déjà
   présentes dans la base (même identifiant de transaction), sont écartées.
2. **Nettoyage** : les autres lignes passent par les
   [règles de correction](regles-qualite.md) de la reprise. Les valeurs qui
   peuvent être déduites sont complétées ; les lignes auxquelles il manque une
   valeur obligatoire sont rejetées.
3. **Chargement** : les lignes valides sont ajoutées aux ventes, en une seule
   transaction. Si la base refuse une ligne, rien n'est chargé et le fichier
   est signalé en échec.
4. **Journal** : le résultat est enregistré dans
   [`import_log`](dictionnaire-de-donnees.md#import_log--imports), et chaque
   ligne écartée dans
   [`import_rejects`](dictionnaire-de-donnees.md#import_rejects--lignes-écartées-à-limport),
   telle qu'elle figure dans le fichier, avec son motif.
5. **Rangement** : le fichier est déplacé dans `imports/traites/`, ou dans
   `imports/erreurs/` s'il n'a pas pu être chargé. Un fichier n'est donc
   traité qu'une fois ; importé à nouveau, toutes ses ventes seraient
   écartées comme doublons.

Un fichier dont les colonnes ne correspondent pas au format attendu est rangé
dans `imports/erreurs/` sans être chargé.

## Suivre les imports

- La page **Imports** de l'application : dernier import, lignes chargées,
  rejetées et écartées, historique et détail des lignes écartées.
- Les journaux du service : `docker compose logs scheduler`. Un fichier en
  échec y apparaît comme `job failed`.

## Lancer un import

Déposer le fichier dans `imports/`, puis :

```bash
docker compose run --rm tools data-import
```

Pour générer l'export simulé d'un jour de 2023 :

```bash
docker compose run --rm tools cash-register-export --date 2023-12-07
```

## Sur la démo

La réinitialisation de 4 h recharge les données d'origine : les ventes
importées les nuits précédentes sont effacées, puis le fichier du jour est
importé. La base contient donc les ventes reprises et celles du dernier
import. Le journal des imports, lui, est conservé.
