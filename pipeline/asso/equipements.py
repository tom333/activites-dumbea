"""Lieux de pratique : installations sportives d'une commune.

Sources :
- Data ES (ministère chargé des Sports) : installations, équipements, activités possibles ;
- documents des mairies transcrits dans data/ref/<commune>/lieux_activites.csv : activités
  réellement proposées par complexe (Dumbéa : carte 2022 ; Mont-Dore : page Sports et loisirs) ;
- liste municipale des sites sportifs (Nouméa), pour les sites absents de Data ES.

Aucune source ne dit quel club utilise quelle salle : on n'invente pas ce lien.
"""

import math
import re
from collections import defaultdict
from pathlib import Path

from bs4 import BeautifulSoup

from . import classify
from .clean import fix_text, norm

# Étiquettes non sportives déclenchées par des noms de lieux (« Rivière », « parcours de santé »).
HORS_SPORT = {"environnement", "santé", "cultures du Pacifique"}


def _true(v) -> bool:
    return str(v).lower() in ("true", "oui", "1")


def _activites(*textes: str) -> list[str]:
    return [
        a for a in classify.activites(norm(" ".join(textes))) if a not in HORS_SPORT
    ]


DOUBLON_M = (
    150  # un site municipal à moins de 150 m d'une installation Data ES est un doublon
)


def load_carte_mairie(fichier: Path) -> list[dict]:
    if not fichier.exists():
        return []
    lignes = fichier.read_text(encoding="utf-8").splitlines()
    cles = lignes[0].split(";")
    return [
        dict(zip(cles, ligne.split(";"), strict=True)) for ligne in lignes[1:] if ligne
    ]


def parse_sites_noumea(html: str) -> list[dict]:
    """Liste « catégorie > Nom – adresse (Quartier) » de la page de la Ville de Nouméa."""
    sites = []
    soup = BeautifulSoup(html, "html.parser")
    for dt in soup.select("dl.ckeditor-accordion > dt"):
        categorie = dt.get_text(" ", strip=True)
        dd = dt.find_next_sibling("dd")
        for li in dd.find_all("li") if dd else []:
            texte = re.sub(r"\s+", " ", li.get_text(" ", strip=True))
            m = re.match(r"(.+?)\s*\(([^()]+)\)\s*$", texte)
            corps, quartier = (m.group(1), m.group(2)) if m else (texte, None)
            parts = re.split(r"\s[–-]\s", corps)
            if len(parts) < 2:
                continue  # « 4 aires de workout sont réparties le long de… »
            sites.append(
                {
                    "categorie": categorie,
                    "nom": " – ".join(parts[:-1]).strip(),
                    "adresse": parts[-1].strip(),
                    "quartier": quartier,
                }
            )
    return sites


def _distance_m(a: dict, b: dict) -> float:
    return math.hypot((a["lon"] - b["lon"]) * 103_000, (a["lat"] - b["lat"]) * 111_000)


def installations(
    equipements: list[dict], carte_mairie: list[dict], sites: list[dict] = ()
) -> list[dict]:
    """`sites` : sites municipaux déjà géocodés (lat, lon), ajoutés s'ils manquent à Data ES."""
    groupes = defaultdict(list)
    for e in equipements:
        if not _true(e.get("inst_hs_bool")) and e.get("equip_coordonnees"):
            groupes[e["inst_numero"]].append(e)

    lieux = {}
    for num, eqs in groupes.items():
        pratiques = sorted({a for e in eqs for a in (e.get("aps_name") or [])})
        types = sorted({e["equip_type_name"] for e in eqs if e.get("equip_type_name")})
        pos = eqs[0]["equip_coordonnees"]  # équipements regroupés à quelques mètres
        lieux[f"es-{num}"] = {
            "id": f"es-{num}",
            "nom": fix_text(eqs[0].get("inst_nom")),
            "adresse": fix_text(eqs[0].get("inst_adresse")),
            "lat": pos["lat"],
            "lon": pos["lon"],
            "pratiques": [fix_text(re.split(r"\s*/\s*", p)[0]) for p in pratiques],
            "types": types,
            "_texte": " ".join(
                [*pratiques, *types, *(e.get("equip_nom") or "" for e in eqs)]
            ),
            "acces_libre": any(_true(e.get("equip_acc_libre")) for e in eqs),
            "sources": ["data-es"],
        }

    for ligne in carte_mairie:
        lieu = lieux.get(ligne["installation"])
        if lieu is None:  # lieu absent de Data ES : coordonnées dans le fichier
            lieu = lieux[ligne["installation"]] = {
                "id": ligne["installation"],
                "nom": ligne["lieu_carte_mairie"],
                "lat": float(ligne["lat"]),
                "lon": float(ligne["lon"]),
                "_texte": "",
                "sources": [],
            }
        lieu["activites_mairie"] = [a.strip() for a in ligne["activites"].split(",")]
        lieu["complexe"] = ligne["lieu_carte_mairie"]
        lieu["sources"].append("mairie")

    for i, site in enumerate(sites):
        if any(_distance_m(site, lieu) < DOUBLON_M for lieu in lieux.values()):
            continue
        lieux[f"ville-{i}"] = {
            "id": f"ville-{i}",
            "nom": site["nom"],
            "adresse": ", ".join(
                x for x in (site["adresse"], site.get("quartier")) if x
            ),
            "lat": site["lat"],
            "lon": site["lon"],
            "types": [site["categorie"]],
            "_texte": f"{site['categorie']} {site['nom']}",
            "sources": ["ville"],
        }

    out = []
    for lieu in lieux.values():
        lieu["activites"] = _activites(
            lieu.pop("_texte"), *lieu.get("activites_mairie", [])
        )
        out.append({k: v for k, v in lieu.items() if v not in (None, [], "", False)})
    return sorted(out, key=lambda i: norm(i["nom"]))
