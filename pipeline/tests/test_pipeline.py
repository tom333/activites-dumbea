from asso import classify
from asso.annuaire import parse_mont_dore, parse_page
from asso.build import adresse_rna, joli_nom
from asso.clean import fix_text, norm
from asso.communes import COMMUNES
from asso.match import tokens

PAGE = """
<div class="field--name-field-item-body">
  <table><tr><td><a href="#a">A</a></td></tr></table>
  <h1 id="a_no_init_scroll">A</h1>
  <ul><li><strong><u>AÏKIDO</u></strong></li></ul>
  <p><strong>Aïkido Club de Dumbéa (ACD)</strong><br>Tél. : 78 65 28 / 82 04 40<br>
     Mail : <a href="mailto:aikido@example.nc">aikido@example.nc</a><br>
     <a href="https://www.facebook.com/aikido">Page Facebook</a></p>
  <h1 id="arts_divers_no_init_scroll">Arts divers</h1>
  <p><br><strong>Association </strong><span><strong>Mathiila </strong></span><em>(arts vivants)</em>
     <br>Tél. : 72 40 33</p>
  <p><strong>A</strong><span><strong>ssociation Valentin-Haüy</strong></span><br>Tél. : 24 11 15</p>
  <p>Paragraphe sans fiche.</p>
</div>
"""


def test_parse_page():
    e = parse_page(PAGE, "Sport")
    assert [x["nom"] for x in e] == [
        "Aïkido Club de Dumbéa (ACD)",
        "Association Mathiila",
        "Association Valentin-Haüy",
    ]
    assert e[0]["rubrique"] == "AÏKIDO"
    assert e[0]["tels"] == ["786528", "820440"]
    assert e[0]["emails"] == ["aikido@example.nc"]
    assert e[0]["facebook"] == "https://www.facebook.com/aikido"
    assert e[1]["rubrique"] == "Arts divers"
    assert e[1]["description"] == "arts vivants"


def test_fix_text_mojibake():
    assert fix_text("parents d'élÚves  nà°2") == "parents d'élèves n°2"


def test_norm():
    assert norm("Va'a — Ori Tahiti !") == "va a ori tahiti"


def test_activites():
    assert classify.activites(norm("Club de tennis de table")) == ["tennis de table"]
    assert classify.activites(norm("Tennis Club d'Auteuil")) == ["tennis"]
    assert "football" not in classify.activites(norm("footing et marche"))
    assert {"danse", "ori tahiti"} <= set(
        classify.activites(norm("cours de Ori Tahiti"))
    )
    assert "arts martiaux" in classify.activites(norm("Judo club"))


def test_publics_et_ages():
    t = norm("Cours de danse pour les enfants de 4 à 12 ans et les adultes")
    assert classify.publics(t) == ["enfants", "adultes"]
    assert classify.ages(t) == (4, 12)
    assert classify.ages(norm("ouvert dès 5 ans")) == (5, None)
    assert classify.ages(norm("réservé aux moins de 18 ans")) == (None, 18)
    assert classify.ages(norm("créée il y a 20 ans")) == (None, None)


def test_genre_priorite_mairie():
    assert classify.genre("Autres", "Animalier", ["011000"]) == "environnement"
    assert classify.genre(None, None, ["011075"]) == "sport"
    assert classify.genre(None, None, []) == "autres"


def test_tokens_ape():
    assert tokens("APE de l'école L'OASIS") == {"parents", "eleves", "ecole", "oasis"}


def test_joli_nom():
    assert joli_nom('" DUMBEA CLUB D\'ECHECS "') == "Dumbea Club d'Echecs"
    assert joli_nom("Déjà Bien Écrit") == "Déjà Bien Écrit"


MONT_DORE_HTML = """
<div class="views-row"><div class="card">
  <h3>Archerie Club du Mont-Dore</h3>
  <div class="p-herite-0"><p>Complexe sportif de Boulari</p><p>Le Mont-Dore</p></div>
  <a href="tel:433029">43 30 29</a>
  <div class="me-4"># Associations</div><div class="me-4"># Sports et loisirs</div>
  <a href="mailto:arc@example.nc">Envoyer un mail</a>
</div></div>
<div class="views-row"><div class="card">
  <h3>Garage X</h3><div class="me-4"># Entreprises</div>
</div></div>
"""


def test_parse_mont_dore():
    (e,) = parse_mont_dore([MONT_DORE_HTML])
    assert e["nom"] == "Archerie Club du Mont-Dore"
    assert e["categorie"] == "Sports et loisirs"
    assert e["tels"] == ["433029"] and e["emails"] == ["arc@example.nc"]
    assert e["adresse"] == "Complexe sportif de Boulari Le Mont-Dore"
    assert classify.genre(e["categorie"], e["rubrique"], []) == "sport"


def test_commune_contient():
    dumbea, mont_dore, noumea = COMMUNES
    assert dumbea.contient({"com_code_asso": "98805"})
    assert not dumbea.contient({"com_code_asso": "98818", "com_name_asso": "Dumbéa"})
    assert mont_dore.contient({"com_name_asso": "Le Mont-Dore"})
    assert mont_dore.contient({"com_name_asso": "MONT DORE"})
    assert noumea.contient({"com_name_asso": "Nouméa-Cédex"})


def test_adresse_sans_nom_de_particulier():
    r = {"street_number_asso": "630", "street_type_asso": "rue",
         "street_name_asso": "Yves Prigent Chez Mme Mélanie X"}  # fmt: skip
    assert adresse_rna(r) == "630 rue Yves Prigent"
    assert adresse_rna(
        {"street_name_asso": "30 av. d'Auteuil C/o Centre de Secours"}
    ) == ("30 av. d'Auteuil C/o Centre de Secours")
