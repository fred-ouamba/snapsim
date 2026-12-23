DECKS = {
    "destroy": "deadpool nova x23 carnage wolverine bucky venom deathlok killmonger zola knull death".split(),
    "ongoing": "antman armor lizard colossus mrfantastic captain cosmo warpath ironman klaw onslaught spectrum".split(),
    "reveal": "yondu elektra medusa starlord sentinel ironheart shangchi enchantress wong whitetiger gamora odin".split(),
    "zoo": "squirrelgirl antman nova elektra yondu medusa punisher kazar namor shangchi bluemarvel spectrum".split(),
    "discard": "blade morbius swarm colleenwing ladysif swordmaster gambit ghostrider dracula modok hela apocalypse".split(),
    "move": "ironfist nightcrawler humantorch ghostspider kraven multipleman dagger cloak vulture miles vision heimdall".split(),
    "patriot": "wasp mistyknight squirrelgirl shocker mrsinister patriot brood mystique thing bluemarvel ultron doctordoom".split(),
    "surfer": "zero forge ironheart groot brood silversurfer storm juggernaut killmonger absorbingman wong sera".split(),
    "control": "iceman korg scorpion hazmat debrii greengoblin polaris shangchi enchantress spiderwoman hobgoblin magneto".split(),
    "activate": "arana medusa lockjaw forge maverick ironheart brood scarletspider symbiotespiderman shangchi whitetiger odin".split(),
    # Decks classiques, un par époque ou archétype marquant (sources dans DECKS.md)
    "deadpool": "deadpool x23 nicominoru carnage hulkbuster wolverine killmonger venom deathlok zola knull death".split(),
    "serasurfer": "lukecage ironheart mystique brood magik silversurfer hazmat rogue wong absorbingman sera odin".split(),
    "negative": "psylocke ravonna cassandranova mystique magik mrnegative shangchi ironman janefoster zola knull gorr".split(),
    "shuri": "shuri zero armor sunspot aero cosmo typhoidmary vision redskull taskmaster shehulk zola".split(),
    "hela": "zabu ladysif swordmaster jubilee sandman ghostrider hellcow captainmarvel hela infinaut death magneto".split(),
    # Le deck le plus suivi sur snapcomplete.com, semaine du 23 déc. 2026
    "doomsday": "captainbritain psylockeff jubilee arthurpendragon ironman dragonlord cosmicghostrider doctordoomdoomsday sirpercy galactusfs finfangfoom monstro".split(),
}

# Pour un premier modèle : 4 archétypes différents, dont un bâti sur Activate.
STARTER = {k: DECKS[k] for k in ("ongoing", "patriot", "destroy", "activate")}

# Entraînement v3 : les précédents plus les 5 classiques. Les autres decks servent d'examen, jamais vus à l'entraînement.
CLASSIC = {k: DECKS[k] for k in ("deadpool", "serasurfer", "negative", "shuri", "hela")}
TRAIN = {**STARTER, **CLASSIC}
HELD_OUT = {k: DECKS[k] for k in ("reveal", "zoo", "discard", "move", "surfer", "control")}
META = {"doomsday": DECKS["doomsday"]}
