"""Construit web/public/data/<commune>.json (et communes.json) à partir des sources.

Usage : uv run python -m asso.build [--refresh] [dumbea mont-dore noumea]
(sans nom de commune : toutes)
"""

import json
import re
import sys
from collections import Counter
from datetime import date

from . import classify
from .clean import fix_text, norm
from .communes import COMMUNES, Commune
from .equipements import installations, load_carte_mairie, parse_sites_noumea
from .geocode import Geocoder
from .match import match_annuaire, match_ridet, rna_titre
from .sources import (
    REF,
    ROOT,
    load_equipements,
    load_ridet,
    load_rna,
    load_sites_noumea,
    load_waldec,
)

OUT = ROOT / "web" / "public" / "data"
ANNEES_RECENTE = 5
PETITS_MOTS = {"de", "du", "des", "la", "le", "les", "et", "a", "à", "au", "aux", "en", "pour", "sur"}  # fmt: skip


def joli_nom(s: str) -> str:
    """Les titres RNA sont souvent en majuscules et entre guillemets."""
    s = fix_text(s).strip(" \"'«»")
    if s != s.upper():
        return s
    mots = []
    for i, w in enumerate(s.lower().split(" ")):
        if i and w in PETITS_MOTS:
            mots.append(w)
        elif w[:2] in ("l'", "d'"):
            mots.append(w[:2] + w[2:3].upper() + w[3:])
        else:
            mots.append(w[:1].upper() + w[1:])
    return " ".join(mots)


def load_corrections() -> dict[str, str]:
    lignes = (REF / "rapprochements.csv").read_text(encoding="utf-8").splitlines()[1:]
    return {
        nom: rna_id
        for nom, rna_id, _ in (ligne.split(";", 2) for ligne in lignes if ligne)
    }


def statut(mairie: list, r: dict | None, aujourd_hui: date) -> str:
    if mairie:
        return "confirmee"  # listée par la mairie
    derniere = (r or {}).get("declaration_date") or (r or {}).get("creation_date") or ""
    seuil = aujourd_hui.replace(year=aujourd_hui.year - ANNEES_RECENTE).isoformat()
    return "recente" if derniere >= seuil else "ancienne"


_CHEZ = re.compile(
    r"\s*\b(chez|c/o)\s+(m\.|mr|mme|mlle|monsieur|madame|mademoiselle)\b[^,]*",
    re.IGNORECASE,
)


def adresse_rna(r: dict) -> str:
    champs = (
        "street_number_asso",
        "street_type_asso",
        "street_name_asso",
        "comp_address_asso",
    )
    return _CHEZ.sub("", fix_text(" ".join(r[k] for k in champs if r.get(k)))).strip(
        " ,"
    )


def localiser(
    r: dict | None,
    mairie: list[dict],
    ridet: dict | None,
    commune: Commune,
    geo: Geocoder,
    api: bool,
) -> dict | None:
    """Position de la fiche, de la plus précise à la plus prudente.

    1. siège RNA (adresse exacte seulement si publication autorisée) ;
    2. adresse de l'annuaire mairie ou de l'établissement RIDET, ramenée au quartier
       (elle désigne parfois le domicile d'un bénévole, « chez M. … »).
    """
    precise = bool(r) and r.get("ispublic") == "oui"
    if r and commune.contient(r) and (loc := geo.locate(r, commune, precise, api=api)):
        return loc
    autres = [e["adresse"] for e in mairie if e.get("adresse")]
    if ridet:
        autres += [
            e["adresse_physique"]
            for e in ridet.get("etablissements") or []
            if e.get("adresse_physique")
            and commune.contient({"com_name_asso": e.get("ville_physique")})
        ]
    for adresse in autres:
        loc = geo.locate({"street_name_asso": adresse}, commune, precise=False, api=api)
        if loc:
            return loc
    return None


def fiche(
    cle: str,
    r: dict | None,
    mairie: list[dict],
    waldec: dict,
    geo: Geocoder,
    today: date,
    commune: Commune,
    ridet: dict | None = None,
) -> dict:
    m0 = mairie[0] if mairie else {}
    nom = m0.get("nom") or joli_nom(rna_titre(r))
    objet = fix_text(r.get("object")) if r else ""
    codes = list(
        dict.fromkeys(
            c for k in ("social_object1", "social_object2") if (c := (r or {}).get(k))
        )
    )
    # Rubrique et descriptif de l'annuaire mairie (« Danse », « football et volley-ball »)
    rubriques = list(
        dict.fromkeys(x for e in mairie for x in (e["rubrique"], e["description"]) if x)
    )
    libelles = [waldec.get(c, "") for c in codes]

    # Activités « sûres » : nom, rubrique mairie, code WALDEC (hors parenthèses d'exemples).
    texte_fort = norm(
        " ".join([nom, *rubriques, *(lib.split("(")[0] for lib in libelles)])
    )
    activites = classify.activites(texte_fort)
    # Activité déclarée au RIDET : texte libre court, traité comme l'objet RNA.
    ape = fix_text((ridet or {}).get("ape")).lstrip("* ")
    texte_tout = norm(" ".join([nom, *rubriques, objet, ape]))
    age_min, age_max = classify.ages(texte_tout)

    etat = statut(mairie, r, today)
    # API de géocodage réservée aux fiches actives : les anciennes (masquées par défaut)
    # sont placées au quartier d'après le texte de leur adresse.
    loc = localiser(r, mairie, ridet, commune, geo, api=etat != "ancienne")
    publiable = bool(r) and r.get("ispublic") == "oui" and commune.contient(r)

    contact = {
        "tels": list(dict.fromkeys(t for e in mairie for t in e["tels"])),
        "emails": list(dict.fromkeys(x for e in mairie for x in e["emails"])),
        "facebook": next((e["facebook"] for e in mairie if e["facebook"]), None),
        "site": next((e["site"] for e in mairie if e["site"]), None)
        or (r or {}).get("website"),
    }
    out = {
        "id": cle,
        "commune": commune.slug,
        "nom": nom,
        "genre": classify.genre(m0.get("categorie"), m0.get("rubrique"), codes),
        "activites": activites,
        "activites_objet": [
            a for a in classify.activites(norm(f"{objet} {ape}")) if a not in activites
        ],
        "rubriques": rubriques,
        "publics": classify.publics(texte_tout),
        "age_min": age_min,
        "age_max": age_max,
        "objet": objet,
        "statut": etat,
        "annee_declaration": (
            (r or {}).get("declaration_date") or (r or {}).get("creation_date") or ""
        )[:4],
        "contact": {k: v for k, v in contact.items() if v},
        "adresse": adresse_rna(r) if publiable else None,
        "hors_commune": bool(r) and not commune.contient(r),
        "ridet": (ridet or {}).get("rid"),
        "ridet_radiee": (ridet or {}).get("etat_rid") == "R",
        **(loc or {}),
    }
    return {k: v for k, v in out.items() if v not in (None, [], {}, "", False)}


def lieux_commune(commune: Commune, geo: Geocoder, refresh: bool) -> list[dict]:
    sites = []
    if commune.slug == "noumea":
        for s in parse_sites_noumea(load_sites_noumea(refresh)):
            if pos := geo.point(s["adresse"], commune):
                sites.append({**s, "lat": pos[0], "lon": pos[1]})
    return installations(
        load_equipements(commune.code, refresh),
        load_carte_mairie(commune.ref / "lieux_activites.csv"),
        sites,
    )


def construire(
    commune: Commune,
    annuaire: list[dict],
    matches: dict,
    revendiques: set[str],
    rna: list[dict],
    waldec: dict,
    geo: Geocoder,
    today: date,
    refresh: bool,
) -> dict:
    groupes: dict[str, tuple[dict | None, list[dict]]] = {}
    for i, e in enumerate(annuaire):
        r = matches[i][0] if i in matches else None
        cle = (
            r["id"]
            if r
            else f"mairie-{commune.slug}-" + norm(e["nom"]).replace(" ", "-")
        )
        groupes.setdefault(cle, (r, []))[1].append(e)
    for r in rna:
        # Une association reprise par l'annuaire d'une autre commune y figure déjà.
        if commune.contient(r) and r["id"] not in revendiques:
            groupes.setdefault(r["id"], (r, []))

    ridet = {}
    if commune.ridet:
        # Rapprochement sur la dénomination officielle RNA uniquement.
        noms = {cle: rna_titre(r) for cle, (r, _) in groupes.items() if r}
        ridet = match_ridet(noms, load_ridet(refresh))

    fiches = [
        fiche(cle, r, mairie, waldec, geo, today, commune, ridet.get(cle))
        for cle, (r, mairie) in groupes.items()
    ]
    fiches.sort(
        key=lambda f: (
            {"confirmee": 0, "recente": 1, "ancienne": 2}[f["statut"]],
            norm(f["nom"]),
        )
    )
    lieux = lieux_commune(commune, geo, refresh)

    print(f"\n== {commune.nom} : {len(fiches)} associations, {len(lieux)} lieux")
    if annuaire:
        sans = [e["nom"] for i, e in enumerate(annuaire) if i not in matches]
        print(f"annuaire : {len(annuaire)} fiches, {len(matches)} rapprochées du RNA")
        print(f"  sans correspondance ({len(sans)}) :", "; ".join(sans))
    print("statut :", dict(Counter(f["statut"] for f in fiches)))
    print("précision :", dict(Counter(f.get("precision", "aucune") for f in fiches)))
    if ridet:
        radiees = sum(f.get("ridet_radiee", False) for f in fiches)
        print(f"RIDET : {len(ridet)} fiches rapprochées, dont {radiees} radiées")
    return {"associations": fiches, "equipements": lieux}


def main(refresh: bool = False, slugs: list[str] | None = None) -> None:
    today = date.today()
    waldec = load_waldec()
    rna = load_rna(refresh)
    corrections = load_corrections()

    # Annuaires de toutes les communes : une association listée par une mairie est
    # rattachée à cette commune, même si son siège est déclaré ailleurs.
    annuaires = {c.slug: c.annuaire(refresh) if c.annuaire else [] for c in COMMUNES}
    codes = {c.slug: c.code for c in COMMUNES}
    matches = {
        s: match_annuaire(a, rna, corrections, code_commune=codes[s])
        for s, a in annuaires.items()
    }
    revendiques = {r["id"] for m in matches.values() for r, _ in m.values()}

    geo = Geocoder()
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        for c in COMMUNES:
            if slugs and c.slug not in slugs:
                continue
            data = construire(
                c,
                annuaires[c.slug],
                matches[c.slug],
                revendiques,
                rna,
                waldec,
                geo,
                today,
                refresh,
            )
            payload = {
                "commune": c.slug,
                "genere_le": today.isoformat(),
                "genres": classify.GENRES,
                **data,
            }
            (OUT / f"{c.slug}.json").write_text(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8",
            )
    finally:
        geo.save()

    index = []
    for c in COMMUNES:
        f = OUT / f"{c.slug}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        index.append(
            {
                "slug": c.slug,
                "nom": c.nom,
                "centre": c.centre,
                "zoom": c.zoom,
                "annuaire": c.annuaire_url,
                "actives": sum(a["statut"] != "ancienne" for a in d["associations"]),
                "lieux": len(d["equipements"]),
                "genere_le": d["genere_le"],
            }
        )
    (OUT / "communes.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(
        "\ncommunes.json :",
        ", ".join(f"{c['nom']} ({c['actives']} actives)" for c in index),
    )


if __name__ == "__main__":
    args = sys.argv[1:]
    main(
        refresh="--refresh" in args,
        slugs=[a for a in args if not a.startswith("--")] or None,
    )
