"""Le tuteur (src/setup.rs) par ses commandes, comme la page. Les parties complètes sont comparées dans src/setup.rs (cargo test)."""
import json, random
from pathlib import Path
import pytest
pytest.importorskip("torch")
from snapsim import CARDS, DECKS
from snapsim._core import DRAFT_LOCS, Brain, Game
from snapsim import model as M

BRAIN = Brain(M.export(M.load(Path(__file__).parents[1] / "pretrained/v8.pt")[0], None))
KNOWN = list(DECKS.values())


def ask(what, text):
    try:
        return json.loads(BRAIN.tutor(KNOWN, what + "\n" + text))
    except BaseException:
        print(what + "\n" + text)
        raise

def text(r, more=""):
    """La description renvoyée par le moteur, réécrite comme le fait la page : les champs calculés commencent par « _ »."""
    kv = lambda d: " ".join(f"{k}={v}" for k, v in d.items() if k[0] != "_")
    return "\n".join([f"g {kv(r['g'])}", "deck " + ",".join(r["deck"]), "locs " + " ".join(r["locs"]), *("c " + kv(c) for c in r["cards"]), more])

DECK = "deck " + ",".join(DECKS["ongoing"]) + "\n"


def test_logical_defaults():
    r = ask("voir", "g turn=4\n" + DECK + "locs xandar ruins ?\n" + "c s=0 z=h d=%s\nc s=0 z=0 d=%s\nc s=1 z=1 d=wong\nc s=1 z=x d=swarm" % tuple(DECKS["ongoing"][:2]))
    assert r["_"]["energy"] == 4 and r["_"]["deck1"] == 5 and r["_"]["hand1"] == 5           # 12 - 2 cartes vues - 5 dans le deck
    assert sum(c["s"] == 0 and c["z"] == "k" for c in r["cards"]) == 10
    assert ask("voir", text(r)) == r                                                        # une description relue ne change plus

def test_typed_power_is_kept_and_later_bonuses_add_up():
    r = ask("voir", "g turn=5\n" + DECK + "locs xandar ruins ruins\nc s=1 z=0 d=wong p=9 cr=1\n")
    c = next(c for c in r["cards"] if c["s"] == 1)
    assert c["_p"] == 9 and c["perm"] == 8                                                  # Xandar donne +1
    r = ask("voir", text(r, "c s=1 z=1 d=bluemarvel"))
    assert next(c for c in r["cards"] if c["d"] == "wong")["_p"] == 10

@pytest.mark.parametrize("line, words", [
    ("\n".join(f"c s=1 z=0 d={d}" for d in ("wong", "wasp", "hulk", "cosmo", "armor")), "plein"),
    ("c s=1 z=0 d=wong\nc s=1 z=1 d=wong", "double"),
    (f"c s=0 z=0 d={DECKS['ongoing'][0]}\nc s=0 z=h d={DECKS['ongoing'][0]}", "déjà ailleurs"),
    ("\n".join(f"c s=0 z=h d=rock cr=1" for _ in range(8)), "7 cartes"),
    ("\n".join(f"c s=1 z=x d={d}" for d in list(CARDS)[:13]), "12 cartes"),
    ("c s=1 z=0 d=inconnue", "inconnue"), ("c s=1 z=0 d=wong p=99999999999", "trop grande"),
    ("g turn=9", "tour"), ("g turn=7", "Limbo"), ("g turn=3 hand1=8", "7 cartes"), ("deck wong,wasp", "12 cartes")])
def test_impossible_entries_get_a_message(line, words):
    r = ask("voir", "g turn=5\n" + DECK + "locs xandar ruins ruins\n" + line)
    assert words in r.get("err", ""), r

def test_no_entry_crashes():
    """Des descriptions absurdes, et des tours racontés n'importe comment : une réponse à chaque fois."""
    rng, keys, ok = random.Random(1), list(CARDS), 0
    for i in range(3000):
        deck = rng.choice(KNOWN)
        rows = []
        for _ in range(rng.randrange(22)):
            s = rng.randrange(2)
            d = rng.choice(deck) if s == 0 and rng.random() < .8 else rng.choice(keys)
            extra = "".join(f" {k}={rng.choice([-9, -1, 0, 1, 2, 5, 40])}" for k in rng.sample(["cr", "p", "c", "sil", "used", "moved", "n", "mark", "roam", "evil", "ch", "sp", "last", "her", "lm", "zz", "times", "cut", "os", "trio", "gift"], rng.choice([0, 0, 1, 2])))
            rows.append(f"c s={s} z={rng.choice('h012012012xgbk')} d={d}{extra}")
        locs = [rng.choice(DRAFT_LOCS) if rng.random() < .8 else "?" for _ in range(3)]
        r = ask("voir", f"g turn={rng.randint(1, 6)} fx0={rng.choice(['forge:1', 'nicominoru:7', 'lockjaw:3', ''])}\ndeck {','.join(deck)}\nlocs {' '.join(locs)}\n" + "\n".join(rows))
        if "err" in r:
            continue
        ok += 1
        moves = []
        for j, c in enumerate(r["cards"]):
            if c["s"] == 0 and c["z"] == "h" and rng.random() < .3: moves.append(f"m s=0 k=play i={j} l={rng.randrange(3)}")
            if c.get("_mv") and rng.random() < .5: moves.append(f"m s=0 k=move i={j} l={c['_mv'][0]}")
            if c.get("_act"): moves.append(f"m s=0 k=act i={j}")
        moves += [f"m s=1 k=play d={rng.choice(keys)} l={rng.randrange(3)}" for _ in range(rng.randrange(3))]
        n = ask("tour", text(r, "\n".join(moves + [f"next {rng.choice(DRAFT_LOCS)}", f"seed {i}"])))
        if "cards" in n:
            again = ask("voir", text(n))
            assert "err" not in again and again["cards"] == [{k: v for k, v in c.items() if k != "_doubt"} for c in n["cards"]], (i, again.get("err"))
    assert ok > 300

def test_advice_on_a_real_position():
    g = Game(DECKS["ongoing"], DECKS["destroy"], 3)
    for _ in range(4):
        for p in (0, 1):
            for a in g.bot_turn(p, "planner"):
                g.act(p, a)
    r = ask("conseil 40", g.picture(DECKS["ongoing"]))
    assert 1 <= len(r["plans"]) <= 3 and r["plans"][0]["gap"] == 0
    for p in r["plans"]:
        assert -1 <= p["q"] <= 1 and p["x"]
        for m in p["moves"]:                                                                # chaque geste désigne une carte à moi
            c = r["cards"][m["i"]]
            assert c["s"] == 0 and (m["l"] in c["_to"] if m["k"] == "play" and m == p["moves"][0] else True)

def test_follow_a_turn():
    """Je joue, il joue : la pioche est à dire, et une carte adverse défaussée au hasard aussi."""
    d = DECKS["ongoing"]
    r = ask("voir", f"g turn=3\n{DECK}locs xandar ruins ruins\nc s=0 z=h d={d[0]}\nc s=0 z=h d=blackbolt cr=1\n")
    i = next(i for i, c in enumerate(r["cards"]) if c["d"] == "blackbolt")
    n = ask("tour", text(r, f"m s=0 k=play i={i} l=1\nm s=1 k=play d=wong l=2"))
    assert n["g"]["turn"] == 4 and n["drawn"] == 1 and n["todo"] == [{"s": 1, "z": "x"}]
    assert any(c["d"] == "wong" and c["z"] == 2 and c["s"] == 1 for c in n["cards"])
    assert any("une carte inconnue est défaussé" in x for x in n["log"]) and any(x.startswith("L'adversaire joue Wong") for x in n["log"])
    assert n["_"]["hand1"] == r["_"]["hand1"] - 1                                           # jouée, défaussée, puis une pioche
