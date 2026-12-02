"""Communes couvertes et sources propres à chacune.

Sources communes à toutes : RNA (tout le territoire), Data ES, API Localisation.
Sources propres : annuaire municipal des associations, activités par équipement
(data/ref/<slug>/lieux_activites.csv), liste municipale des sites sportifs, RIDET.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

from .annuaire import parse_annuaire, parse_mont_dore
from .clean import norm
from .sources import REF, load_annuaire_mont_dore, load_annuaire_pages


@dataclass(frozen=True)
class Commune:
    slug: str
    nom: str
    code: str  # code officiel (INSEE NC)
    motif_nom: str  # regex sur le nom de commune normalisé du RNA (variantes de saisie)
    centre: tuple[float, float]  # lat, lon
    zoom: int
    # Annuaire municipal des associations : refresh -> fiches (None : pas d'annuaire)
    annuaire: Callable[[bool], list[dict]] | None = None
    annuaire_url: str | None = None
    # RIDET : la recherche plein texte « <commune> » n'est exhaustive que pour Dumbéa
    # (au-delà de ~1 000 résultats l'API tronque).
    ridet: bool = False

    @property
    def ref(self):
        return REF / self.slug

    def contient(self, r: dict) -> bool:
        """Association domiciliée dans la commune (code officiel ou nom saisi)."""
        if r.get("com_code_asso"):
            return r["com_code_asso"] == self.code
        return bool(re.match(self.motif_nom, norm(r.get("com_name_asso"))))


COMMUNES = [
    Commune(
        slug="dumbea",
        nom="Dumbéa",
        code="98805",
        motif_nom=r"dumbea",
        centre=(-22.18, 166.45),
        zoom=12,
        annuaire=lambda refresh: parse_annuaire(load_annuaire_pages(refresh)),
        annuaire_url="https://www.ville-dumbea.nc/annuaire-des-associations",
        ridet=True,
    ),
    Commune(
        slug="mont-dore",
        nom="Le Mont-Dore",
        code="98817",
        motif_nom=r"(le )?mont dore",
        centre=(-22.24, 166.56),
        zoom=12,
        annuaire=lambda refresh: parse_mont_dore(load_annuaire_mont_dore(refresh)),
        annuaire_url="https://www.mont-dore.nc/annuaire",
    ),
    Commune(
        slug="noumea",
        nom="Nouméa",
        code="98818",
        motif_nom=r"noumea",
        centre=(-22.265, 166.455),
        zoom=13,
    ),
]
