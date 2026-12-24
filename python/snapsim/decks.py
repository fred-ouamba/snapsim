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
    # Decks suivis en classé sur marvelsnapzone.com et untapped.gg, automne 2026 (sources dans DECKS.md)
    "nimrod": "fastball carnage magik venom adamantium shuri symbiotespiderman blackpanther nimrod zola knull galactus".split(),
    "galacti": "wingbeat zabu americachavez echo adamwarlock surge magik mffs wong shuri gwenpool zombiegalacti".split(),
    "khonshu": "scorn blade morbius colleenwing gambit corvusglaive ladysif dracula proximamidnight modok khonshu apocalypse".split(),
    "shaw": "nova forge brood silversurfer killmonger rogue nakia phastos sebastianshaw absorbingman galacta sera".split(),
    "darkhawk": "iceman korg mordo grandmaster mastermold cassandranova terrax rockslide ironlad darkhawk ronan doctordoomdoomsday".split(),
    "widow": "nebula zabu korg adamwarlock lukecage mystique blackwidow cosmo terrax rockslide ironlad darkhawk".split(),
    "batroc": "batroc scream samwilson kraven spiderman silk hydrastomper prowler polaris miles stegron aero".split(),
    "stomper": "batroc spidermanbnd samwilson kraven silk cosmo hydrastomper fncarnage prowler superior juggernaut galactusfs".split(),
    # Adapté d'une liste avec Merlin et Prowler, en remplaçant les cartes qui manquent encore
    "merlin": "nicholasscratch spidermanbnd wingbeat quinjet merlin angela bishop hydrastomper werewolf prowler gwenpool sasquatch".split(),
    "bullseye": "miek nicominoru scorn swarm morbius goose collector bullseye magik jocasta prodigy crystal".split(),
    "scorpion": "lukecage ladybullseye scorpion mystique magik hazmat hellcowff lunasnow sera scorpionbnd doctordoomdoomsday onslaught".split(),
    "highevo": "sunspot mistyknight armor scorpion shocker cyclops shangchi highevo thing enchantress abomination hulk".split(),
    "dazzler": "antman squirrelgirl mistyknight dazzler armor mystique patriot cosmo kazar bluemarvel ultron onslaught".split(),
    "doom4": "antipolarmagneto arthurpendragon captainbritain cosmicghostrider doctordoom2099 doctordoom doctordoomdoomsday ironlad lancelot legion mordred sirpercy".split(),
    "tribunal": "howard ravonna mystique magik wave jubilee superskrull ironlad ironman sera onslaught tribunal".split(),
    "elsa": "adamwarlock americachavez elsa janefosterff marvelboy nicominoru nightcrawler spiderham spidermanbnd stardust thanosff venus".split(),
    "firststeps": "sunspot htfs venus iwfs mffs doctordoom2099 ironlad cosmicghostrider thingfs sandman doctordoom galactusfs".split(),
    "endturn": "adamwarlock fantasticar havok hydrabob iwfs isca jocasta prodigy sunspot thena venus yelena".split(),
    "kingpin": "aero batroc juggernaut kingpin kraven magneto miles polaris samwilson scream spiderman stegron".split(),
    # Adaptés : une à trois cartes qui manquent encore sont remplacées (voir DECKS.md)
    "thanos": "armor bishop bluemarvel dazzler devildino gamora nakia okoye thanos wolfsbane quinjet lancelot".split(),
    "clea": "angela bishop clea cosmo elsa jeff marvelboy nebula nightcrawler shangchi venus askanison".split(),
    "firehair": "baronzemo cable carnage death firehair killmonger deathstrike shangchi yondu venom deathlok x23".split(),
    "copycat": "copycat cosmo crystal iceman jeff juggernaut mastermold ronan scarletwitch shadowking kahhori blob".split(),
}

# Pour un premier modèle : 4 archétypes différents, dont un bâti sur Activate.
STARTER = {k: DECKS[k] for k in ("ongoing", "patriot", "destroy", "activate")}

# Entraînement v3 : les précédents plus les 5 classiques. Les autres decks servent d'examen, jamais vus à l'entraînement.
CLASSIC = {k: DECKS[k] for k in ("deadpool", "serasurfer", "negative", "shuri", "hela")}
TRAIN = {**STARTER, **CLASSIC}
HELD_OUT = {k: DECKS[k] for k in ("reveal", "zoo", "discard", "move", "surfer", "control")}
META = {k: DECKS[k] for k in ("doomsday", "nimrod", "galacti", "khonshu", "shaw", "darkhawk", "batroc", "stomper", "merlin")}
# Ajoutés à l'entraînement en v8 : fins de tour surtout, et les nouvelles mécaniques
FRESH = {k: DECKS[k] for k in ("endturn", "firststeps", "highevo", "thanos", "tribunal", "clea", "scorpion", "dazzler", "firehair")}
# Decks récents jamais montrés à l'entraînement
HELD_OUT = {**HELD_OUT, **{k: DECKS[k] for k in ("widow", "bullseye", "doom4", "elsa", "kingpin", "copycat")}}
