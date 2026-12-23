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
}

# Pour un premier modèle : 4 archétypes différents, dont un bâti sur Activate.
STARTER = {k: DECKS[k] for k in ("ongoing", "patriot", "destroy", "activate")}
