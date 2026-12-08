# Rapport mensuel

Rapport des ventes d'un mois, généré automatiquement en deux fichiers :

- un **PDF** d'une page, à lire ou à transmettre ;
- un **classeur Excel**, avec les mêmes chiffres en tableaux et la liste des
  ventes du mois, à filtrer ou à réutiliser.

Exemple : le rapport de novembre 2023, en [PDF](exemples/rapport_2023-11.pdf)
et en [Excel](exemples/rapport_2023-11.xlsx).

## Contenu

Le PDF présente :

1. **les indicateurs du mois** : chiffre d'affaires, nombre de ventes,
   montant moyen d'une vente et articles vendus, avec leur évolution par
   rapport au mois précédent ;
2. **les points clés**, rédigés à partir des chiffres : évolution du chiffre
   d'affaires, article qui rapporte le plus, meilleur jour, et ventes dont le
   moyen de paiement ou le lieu n'est pas connu ;
3. **le chiffre d'affaires par jour**, en distinguant le week-end ;
4. **le chiffre d'affaires par article**, puis la répartition par moyen de
   paiement et par lieu de vente.

Le classeur Excel contient une feuille par tableau :

| Feuille | Contenu |
|---|---|
| Synthèse | Indicateurs du mois et du mois précédent, et leur évolution |
| Par jour | Ventes, chiffre d'affaires et articles vendus de chaque jour, avec un graphique |
| Par article | Ventes, chiffre d'affaires, quantité et part du chiffre d'affaires de chaque article |
| Par moyen de paiement | Ventes, chiffre d'affaires et part de chaque moyen de paiement |
| Par lieu de vente | Ventes, chiffre d'affaires et part de chaque lieu |
| Ventes | Liste des ventes du mois, avec un filtre sur chaque colonne |

Les cellules contiennent des nombres et des dates, et pas du texte mis en
forme : elles se prêtent aux calculs et aux tableaux croisés dynamiques.

## Calcul des chiffres

Les chiffres sont calculés sur les ventes enregistrées dans la base au moment
du rapport, avec les mêmes définitions que le tableau de bord de
l'application (vues de [db/app.sql](../db/app.sql)). Additionnés sur les
douze mois de l'année, ils redonnent les chiffres du tableau de bord ; un test
le vérifie.

Une vente dont le moyen de paiement ou le lieu n'est pas connu est comptée
dans « Non renseigné », comme sur le tableau de bord.

## Planification

Le 1er de chaque mois à 4 h 30, le service `scheduler` lance la commande
`monthly-report`, qui écrit le rapport du mois écoulé dans `reports/` :
`rapport_2023-11.pdf` et `rapport_2023-11.xlsx` pour novembre.

Les données de démonstration couvrant 2023, le rapport porte sur le même mois
de 2023 : le 1er décembre 2026, c'est le rapport de novembre 2023 qui est
écrit. Un rapport existant est remplacé.

## Générer un rapport

Pour un mois donné, depuis le dossier de la démo, sur le serveur :

```bash
docker compose run --rm tools monthly-report --month 2023-11
```

Sans `--month`, la commande génère le rapport du mois écoulé.

## Modifier la présentation

La mise en page du PDF est une page HTML et CSS,
[templates/report.html](../src/demo_reprise_donnees/templates/report.html),
convertie en PDF par [WeasyPrint](https://weasyprint.org). Les graphiques sont
tracés avec matplotlib, le classeur est écrit avec openpyxl. Les calculs et
les points clés sont dans
[report.py](../src/demo_reprise_donnees/report.py).
