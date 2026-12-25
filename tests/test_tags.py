"""Les étiquettes de cards.json doivent coller au code des cartes : si un effet détruit, la carte est étiquetée ainsi."""
import inspect
import re
import pytest
from pysnap.carddefs import CARDS as DEFS, HOOKS, NEXT_FX
from snapsim import CARDS, TAGS, TAG_MATRIX

RULES = [       # motif dans le code -> au moins une de ces étiquettes
    (r"g\.destroy\(", "detruit_allies detruit_adverses"), (r"g\.discard\(", "defausse_soi defausse_adverse"),
    (r"g\.move(_random)?\(", "deplace_allies deplace_adverses se_deplace"), (r"g\.draw\(", "pioche"),
    (r"g\.spawn\(", "ajoute_plateau"), (r"_from_hand\(", "pose_depuis_main"), (r"\bquick\b", "quickdraw"), (r"create_in_hand\((?!.widow|.sentinel., 1)|g\.to_hand\(", "ajoute_main aime_etre_detruit aime_etre_defausse"),
    (r"next_energy", "donne_energie"), (r"set_location|random_location", "change_de_lieu"),
    (r"silenced(, x\.silenced)? = (x\.t, )?True", "retire_capacites"), (r"switch_side", "change_de_camp"),
    (r"shuffle_in\((?!.mjolnir|.stormbreaker|.demon)", "encombre_adverse"), (r"c\.t = x\.t|c\.t, x\.silenced = x\.t|run_text", "copie_texte"),
]

def code(k):
    fs = [getattr(DEFS[k], h) for h in HOOKS if getattr(DEFS[k], h)] + ([NEXT_FX[k][1]] if k in NEXT_FX else [])
    return "\n".join(inspect.getsource(f) for f in fs if f.__name__ != "f" and "lambda" not in f.__name__)

def test_every_card_is_tagged():
    for k, c in CARDS.items():
        assert c["tags"] and len(set(c["tags"])) == len(c["tags"]), k
        if c["text"] and not c["token"]:
            timing = {t for t in c["tags"] if t.startswith("quand_") or t in ("en_continu", "fin_de_tour", "fin_de_partie")}
            assert set(c["tags"]) - timing, f"{k} : aucun effet étiqueté"
    assert TAG_MATRIX.shape == (len(CARDS) + 1, len(TAGS)) and not TAG_MATRIX[0].any()

@pytest.mark.parametrize("k", [k for k, c in CARDS.items() if not c["token"]])
def test_tags_match_code(k):
    src = code(k)
    for pat, tags in RULES:
        if re.search(pat, src):
            assert set(tags.split()) & set(CARDS[k]["tags"]), f"{k} : {pat} attend une étiquette parmi {tags}"

def test_every_deck_has_one_family():
    from snapsim import DECKS, FAMILIES
    assert sorted(k for ks in FAMILIES.values() for k in ks) == sorted(DECKS)
