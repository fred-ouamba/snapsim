"""Le moteur Rust et la référence Python doivent donner exactement la même partie, coup par coup."""
import os
import numpy as np
import pytest
import pysnap
import snapsim
from pysnap.agents import GreedyAgent
from pysnap.carddefs import POOL
from pysnap.env import SnapEnv
from pysnap.locations import DRAFT, LOCATIONS, RARITY, WEIGHT
from pysnap.rng import Rng

N = int(os.environ.get("PARITY_GAMES", 1000))        # par mode ; monte-le pour un contrôle poussé


def flat(st):
    return [[int(v) for v in st[0]]] + [[int(v) for c in z for v in c] for z in st[1:]]

def ref_obs(g, p, snap=True):
    e = SnapEnv({}, snap=snap)
    e.g = g
    return e.obs(p)

SEEN = set()            # cartes vues en jeu et lieux révélés

def check(a, b, log):
    SEEN.update(c.d.key for c in a.allies(0) + a.allies(1))
    SEEN.update("lieu " + x.key for x, o in zip(a.locs, a.open) if o)
    x, y = flat(a.state()), b.state()
    if x != y:
        names = ["général", "main 0", "main 1", "deck 0", "deck 1", "défausse 0", "défausse 1"] + \
                [f"lieu {l} j{p}" for l in range(3) for p in (0, 1)]
        diff = [(n, u, v) for n, u, v in zip(names, x, y) if u != v]
        pytest.fail(f"divergence {diff}\ncoups : {log}\n{a.board}\n{[l.key for l in a.locs]}")

def play(d0, d1, seed, rng, energy=None, locs=None, obs=False):
    a, b = pysnap.Game(d0, d1, seed, locs), snapsim.Game(d0, d1, seed, locs)
    log, turn = [d0, d1, seed], 0
    check(a, b, log)
    while not a.done:
        if energy and a.turn != turn:
            turn = a.turn
            a.energy = [energy, energy]
            b.set_energy(energy)
        for p in (0, 1):
            if a.done or a.passed[p]:
                continue
            legal = sorted(a.legal_actions(p))
            assert legal == b.legal_actions(p), log
            if obs:
                u, v = ref_obs(a, p), b.obs(p)
                for k in u:
                    assert np.array_equal(u[k], v[k][0]), (k, log)
            acts = [x for x in legal if x >= 24] if rng.random() < 0.3 else []
            acts = acts or [x for x in legal if x != 23 and (x != 21 or rng.random() < 0.3)] or [21]
            x = rng.choice(acts)
            log.append((p, x))
            a.act(p, x)
            b.act(p, x)
            check(a, b, log)
    return a


def test_same_tables():
    assert snapsim.CARD_KEYS[1:] == list(pysnap.CARDS) and snapsim.LOC_KEYS[1:] == list(pysnap.LOCATIONS)
    assert snapsim.DRAFT_LOCS == DRAFT and snapsim._core.LOC_ODDS[1:] == [WEIGHT.get(k, 0) for k in LOCATIONS]

def test_all_cards():
    rng = Rng(1)
    SEEN.clear()
    for s in range(N):
        play(rng.sample(POOL, 12), rng.sample(POOL, 12), s, rng, obs=s % 4 == 0)
    if N >= 2000:                                                                # en 1000 parties, une carte rare peut ne pas sortir
        skills = {k for k in POOL if "sort" in snapsim.CARDS[k]["tags"]}         # ils ne restent jamais sur le plateau
        assert not (set(POOL) - skills | {"lieu " + x for x in RARITY["commun"].split()}) - SEEN

def test_big_combos():
    """Énergie illimitée : beaucoup d'effets se croisent dans le même tour."""
    rng = Rng(2)
    for s in range(N):
        play(rng.sample(POOL, 12), rng.sample(POOL, 12), s, rng, energy=30)

def test_nasty_cards():
    """Seulement les cartes qui interagissent le plus."""
    nasty = ("wong odin mystique absorbingman onslaught ironman blackpanther symbiotespiderman zola cosmo jubilee "
             "lockjaw maverick arana scarletspider ironfist forge shuri zero hobgoblin titania silk professorx knull "
             "venom carnage wolverine x23 deadpool bucky multipleman humantorch heimdall juggernaut magneto cerebro "
             "patriot enchantress rogue hela modok apocalypse swarm dracula captainmarvel storm scarletwitch magik "
             "taskmaster bishop hulkbuster hellcow").split()
    rng = Rng(3)
    for s in range(N * 2):
        play(rng.sample(nasty, 12), rng.sample(nasty, 12), s, rng, energy=30)

def test_recent_cards():
    """Cartes du moment, mélangées à ce qu'elles copient, posent ou déplacent."""
    pool = ("doctordoomdoomsday ironlad surge arthurpendragon antipolarmagneto captainbritain doctordoom2099 dragonlord "
            "shadowking mordred sirpercy grandmaster psylockeff cosmicghostrider galactusfs finfangfoom monstro janefosterff "
            "redwolfff jubilee ironman doctordoom absorbingman mystique wong odin cable crystal lukecage symbiotespiderman "
            "nimrod fastball adamantium wingbeat echo mffs zombiegalacti corvusglaive khonshu phastos mastermold darkhawk ronan nebula samwilson stegron spidermanbnd superior fncarnage nicholasscratch merlin sebastianshaw scorn proximamidnight scream terrax blackwidow prowler batroc hydrastomper sage gwenpool galacta galactus spiderman redguardian baronzemo redhulk moonstone werewolf sasquatch ozymandias vision jeff nightcrawler korg quinjet ravonna cerebro mrfantastic antman moongirl titania onslaught zero sera hela modok "
            "bullseye miek prodigy jocasta ladybullseye hellcowff lunasnow scorpionbnd scorpion hazmat blade swarm "
            "highevo wasp mistyknight shocker cyclops thing abomination hulk dazzler legion lancelot tribunal superskrull howard elsa stardust "
            "thanosff marvelboy venus spiderham gambitshang htfs iwfs ssfs thingfs sunspot "
            "thanos blob clea askanison copycat firehair kahhori kingpin havok thena isca yelena hydrabob fantasticar").split()
    pool = list(dict.fromkeys(pool))
    rng = Rng(6)
    for s in range(N * 2):
        play(rng.sample(pool, 12), rng.sample(pool, 12), s, rng, energy=30 if s % 2 else None, obs=s % 8 == 0)

def test_super_skrulls():
    """Beaucoup de Super-Skrull face à beaucoup d'effets Continu."""
    a = "superskrull mystique brood mrsinister ironlad jubilee multipleman sera quinjet ravonna lancelot onslaught".split()
    rng = Rng(12)
    for s in range(N // 2):
        play(a, a, s, rng, locs=["bar_sinister", rng.choice([x for x in DRAFT if x not in ("bar_sinister", "citadel")]), "citadel"], energy=30)

def test_every_location():
    rng = Rng(4)
    for i, l in enumerate(DRAFT * max(1, N // 150)):
        play(rng.sample(POOL, 12), rng.sample(POOL, 12), i, rng, locs=rng.sample([l] + rng.sample([x for x in DRAFT if x != l], 2), 3))

def test_greedy_agent():
    rng = Rng(5)
    for s in range(N // 20):
        d = rng.sample(POOL, 12), rng.sample(POOL, 12)
        a, b = pysnap.Game(*d, s), snapsim.Game(*d, s)
        ag = GreedyAgent(s), GreedyAgent(s + 1)
        b.seed_bots(s, s + 1)
        while not a.done:
            p = int(a.passed[0])
            x = ag[p](a, p, a.legal_actions(p))
            assert x == b.greedy(p), (d, s)
            a.act(p, x)
            b.act(p, x)
        check(a, b, [d, s])

def test_arishem():
    """Deux decks avec Arishem : mêmes 12 cartes ajoutées, même énergie, et les cartes inconnues absentes des observations."""
    rng = Rng(12)
    rest = [k for k in POOL if k != "arishem"]
    for s in range(N // 4):
        play(["arishem", *rng.sample(rest, 11)], rng.sample(POOL, 12) if s % 2 else ["arishem", *rng.sample(rest, 11)], s, rng, obs=s % 4 == 0)

def test_district_x():
    rng = Rng(13)
    for s in range(N // 10):
        play(rng.sample(POOL, 12), rng.sample(POOL, 12), s, rng, locs=["district_x", "kyln", "necrosha"], obs=True)
