# Activités à Dumbéa, au Mont-Dore et à Nouméa

Trouver une activité à Dumbéa, au Mont-Dore ou à Nouméa (Nouvelle-Calédonie) : associations,
clubs et lieux de pratique, sur une carte, par ville, domaine, activité et âge — par exemple
« danse pour enfant de 5 ans ».

**Site : https://tom333.github.io/activites-dumbea/**

Projet libre et non officiel, sans lien avec les mairies. Les informations viennent de
données publiques et peuvent être incomplètes ou datées : vérifiez auprès de l'association.

## Comment ça marche

Un pipeline Python croise plusieurs sources publiques et produit un fichier par commune
(`web/public/data/<commune>.json`) et un index `communes.json`. Le site (Vite + Leaflet, sans
serveur) ne charge que les villes sélectionnées et fait la recherche dans le navigateur.

- **Associations actives** : listées dans l'annuaire de la mairie (« confirmée ») ou ayant fait une
  déclaration au RNA depuis moins de 5 ans (« récente »). Les autres sont masquées par défaut.
  Nouméa n'a pas d'annuaire municipal : le statut n'y repose que sur la date de déclaration.
- **Filtres** : villes (plusieurs à la fois), domaine, statut, zone visible de la carte.
- **Recherche** : « danse pour enfant de 5 ans » est compris comme activité *danse*, âge *5 ans*,
  public *enfants*. Les associations dont les textes ne précisent pas le public sont listées à part,
  « à vérifier ».
- **Où pratiquer** : installations sportives où l'activité est proposée. Aucune source ne dit quel
  club utilise quelle salle.
- **Vie privée** : l'adresse du siège n'est affichée que si l'association a autorisé sa publication
  au RNA (`ispublic = oui`) ; sinon la position est arrondie au quartier. Les noms des dirigeants
  ne sont pas repris.

## Sources

| Source | Licence | Usage |
|---|---|---|
| [Répertoire des associations de Nouvelle-Calédonie (RNA)](https://data.gouv.nc/explore/dataset/rna-nc/) | Licence Ouverte 2.0 | base : objet, codes WALDEC, déclarations, siège |
| Annuaires des associations de [Dumbéa](https://www.ville-dumbea.nc/annuaire-des-associations) et du [Mont-Dore](https://www.mont-dore.nc/annuaire) | sites des villes | associations actives, rubrique d'activité, contacts |
| [Carte des infrastructures sportives de Dumbéa (2022)](https://www.ville-dumbea.nc/sites/default/files/datocms/1685579402-carte-infras-sportives-2022.jpg), [Sports et loisirs du Mont-Dore](https://www.mont-dore.nc/sports-et-loisirs) | sites des villes | activités proposées par complexe (transcrites à la main) |
| [Équipements sportifs municipaux de Nouméa](https://www.noumea.nc/noumea-dynamique/sport/equipements-sportifs-municipaux) | site de la Ville | sites absents de Data ES |
| [Data ES – équipements sportifs](https://www.data.gouv.fr/datasets/recensement-des-equipements-sportifs-espaces-et-sites-de-pratiques) | Licence Ouverte 2.0 | lieux de pratique : position, activités, accès libre |
| [Annuaire des entreprises NC (RIDET)](https://annuaire-entreprises.gouv.nc) | API publique | Dumbéa seulement : n° RIDET, lien officiel, radiation, activité déclarée ; adresse d'établissement utilisée seulement pour situer le quartier |
| [API Localisation NC](https://localisation.gouv.nc/api/openapi) | API publique | géocodage des adresses |
| [Nomenclature WALDEC](https://data.orleans-metropole.fr/explore/dataset/rna-associations-nomenclature-waldec/) | Licence Ouverte | libellés des codes d'objet social |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | ODbL | fond de carte |

Fichiers de référence maintenus à la main (`data/ref/`) :

- `rapprochements.csv` : corrections du rapprochement annuaires mairie ↔ RNA (`rna_id` vide = aucune correspondance) ;
- `<commune>/quartiers.csv` : coordonnées des quartiers ;
- `<commune>/lieux_activites.csv` : activités par complexe transcrites des documents municipaux, reliées aux installations Data ES.

Ajouter une commune : une entrée dans `pipeline/asso/communes.py`, un dossier `data/ref/<commune>/`
avec au moins `quartiers.csv`, et éventuellement un lecteur pour son annuaire municipal.

## Développement

```bash
# Données (Python ≥ 3.12, uv)
cd pipeline
uv run python -m asso.build                 # toutes les communes, avec le cache data/raw/
uv run python -m asso.build mont-dore       # une seule commune
uv run python -m asso.build --refresh      # retélécharge toutes les sources
uv run pytest

# Site (Node ≥ 20)
cd web
npm install
npm run dev      # http://localhost:5173
npm test
npm run build    # -> web/dist/
```

**Mettre à jour les données** (le RNA est republié chaque mois, le 3) : lancer
`uv run python -m asso.build --refresh`, vérifier la sortie (rapprochements, nombre de fiches),
puis committer `web/public/data/*.json`. Le site est redéployé automatiquement à chaque
push sur `main` (GitHub Actions → GitHub Pages).

## Contribuer

Une association manque, une information est fausse ? Ouvrez une
[issue](https://github.com/tom333/activites-dumbea/issues).

## Licence

Code sous licence [MIT](LICENSE). Les données restent sous la licence de leurs producteurs (voir Sources).
