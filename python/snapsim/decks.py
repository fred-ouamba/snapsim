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
    "thanos": "armor bishop bluemarvel dazzler devildino gamora nakia okoye thanos wolfsbane omegared rescue".split(),
    "clea": "angela bishop clea cosmo elsa jeff marvelboy nebula nightcrawler shangchi venus kittypryde".split(),
    "firehair": "baronzemo cable carnage death firehair killmonger deathstrike shangchi yondu gladiator hood misery".split(),
    "copycat": "copycat cosmo crystal iceman jeff juggernaut mastermold ronan scarletwitch shadowking crossbones maximus".split(),
    # Decks classés de la semaine du 20 décembre 2026 (sources dans DECKS.md)
    "speed": "quicksilver domino janefosterff speed caliban jubilee ensabahnur karenpage captainmarvel roguescion thanosff antipolarmagneto".split(),
    "horsemen": "captainbritain caliban jubilee arthurpendragon ensabahnur captainmarvel ironlad dragonlord gorr antipolarmagneto doctordoomdoomsday sirpercy".split(),
    "eldermoon": "spiderham americachavez nicominoru spidermanbnd nightcrawler adamwarlock yelena marvelboy venus janefosterff thanosff elderdragon".split(),
    "skaar": "chamber captainbritain jubilee arthurpendragon ironman dragonlord doctordoomdoomsday sirpercy galactusfs skaar finfangfoom monstro".split(),
    "agony": "agony fastball peniparker magik lunasnow adamantium absorbingman symbiotespiderman manspider blackpanther zola taskmaster".split(),
    "vampires": "silversable vampkillmonger lukecage zombieblade cassandranova dragonmoon hopesummers laufey leech deaconfrost legion vampenchantress".split(),
    "affliction": "polarishop scorpion hellcowff caliban omegasentinel laufey captainmarvel ironlad ikari dragonlord antipolarmagneto scorpionbnd".split(),
    "galactivow": "wingbeat echo spidermanbnd adamwarlock knightsvow surge magik superior mffs wong shuri zombiegalacti".split(),
    "sinistersix": "nightcrawler hydrabob martyr adamwarlock fastball lizard crystal lunasnow wave adamantium galactus sinistersix".split(),
    "hulkling": "captainbritain psylockeff jubilee arthurpendragon ironman dragonlord cosmicghostrider doctordoomdoomsday sirpercy hulkling finfangfoom monstro".split(),
    "madameweb": "batroc spidermanbnd vulture incursion madameweb samwilson kraven silk cosmo hydrastomper fncarnage doctordoomdoomsday".split(),
    "mockingbird": "kingeitri merlin strangesupreme mobius cosmo scarletqueen shadowking stardust gambithod thanosff mockingbird thanos".split(),
    "electro": "selene carnage wolverine greengoblin electro wave negasonic hobgoblin knull galactus destroyer death".split(),
    "cerebro": "bast mbaku nightcrawler lukecage armor mrsinister scarletwitch sentinel cerebro mystique cosmo valkyrie".split(),
    "doom2099": "zabu psylocke magik cosmo jubilee superskrull doctordoom2099 ironlad bluemarvel doctordoom doctordoomdoomsday onslaught".split(),
    "kazoo": "antman hawkeye elektra squirrelgirl nightcrawler angela mrsinister mrfantastic cosmo kazar bluemarvel onslaught".split(),
    "modok": "miek scorn swarm morbius collector colleenwing bullseye gambit prodigy wong modok khonshu".split(),
    "gambitshang": "spiderham iceman korg grandmaster mastermold cassandranova gambitshang rockslide ironlad darkhawk ronan doctordoomdoomsday".split(),
    "supergiant": "captainbritain hydrabob ironpatriot mariahill maximus negasonic ronan shadowking sirpercy stardust supergiant wilsonfisk".split(),
    "gorgon": "iceman hydrabob gorgon mastermold maximus mobius scarletqueen shadowking negasonic supergiant stardust ronan".split(),
    "malekith": "silversable mastermold zombieblade cable maximus killmonger dragonmoon ssfs deaconfrost malekith stardust ronan".split(),
    "zombies": "joaquin wingbeat nicholasscratch sasquatch scarletqueen thehunger vampkillmonger venus zombieblade zombiegiant zombiereed zombiewanda".split(),
    "fantomex": "blade bucky carnage fantomex gambit hood killmonger marrow mobius shadowking wildchild zombiecarol".split(),
    "moongirl": "blink daken marrow miek modok moongirl morbius proximamidnight scorn supergiant collector wolverine".split(),
    "bounce": "americachavez beast falcon hawkeye hitmonkey iceman joaquin nicominoru rocket sasquatch silversable toxin".split(),
    "frigga": "americachavez beast falcon frigga hawkeye joaquin nicominoru rocket silversable sinistersix toxin venom".split(),
    "sparky": "arana beast dagger frigga ghostspider ironfist linlie madameweb shadowking sparky toxin vulture".split(),
    "shanna": "americachavez angela antman armor bishop bluemarvel kazar nightcrawler rocket shanna squirrelgirl strongguy".split(),
    "gilgamesh": "antman bluemarvel elderdragon gilgamesh kazar lancelot marvelboy nightcrawler shanna spidermanbnd squirrelgirl zombiereed".split(),
    "gilmock": "antman bluemarvel cosmo dazzler gilgamesh kazar marvelboy mockingbird nightcrawler shadowking shanna squirrelgirl".split(),
    "virus": "iceman kingeitri mariahill hydrabob virus ironpatriot scarletwitch shadowdd cable shadowking stardust thanosff".split(),
    "chord": "deafening echo wingbeat spidermanbnd adamwarlock surge magik mffs superior shuri wong zombiegalacti".split(),
    "vampdust": "silversable vampkillmonger lukecage zombieblade cassandranova dragonmoon laufey stardust deaconfrost ironlad roguescion vampenchantress".split(),
    "hawkbeast": "armor mordo beast blackwidow darkhawk grandmaster iceman korg mastermold mystique rockslide ronan".split(),
    "monstrorogue": "captainbritain mordred arthurpendragon captainmarvel ironlad jubilee lancelot dragonlord roguescion antipolarmagneto sirpercy monstro".split(),
    "evojane": "sunspot nebula mistyknight scorpion redguardian cosmo janefosterff cyclops mffs highevo abomination hulk".split(),
    "loki": "agent13 coulson devildino loki mariahill mirage moongirl quinjet spiderham collector valentina victoriahand".split(),
    "lokithanos": "cassandranova enchantress ironpatriot loki mobius mockingbird phastos samwilson shangchi strangesupreme thanos wiccan".split(),
    "victoria": "mariahill quinjet hydrabob katebishop ironpatriot sentinel victoriahand mystique coulson shangchi wiccan devildino".split(),
    "nickfury": "agent13 coulson devildino gorr ironpatriot merlinavalon nickfury professorx quinjet redguardian surge victoriahand".split(),
    "miracle": "hood grandmaster ironpatriot mirage victoriahand redguardian killmonger mobius frigga shadowking supergiant misery".split(),
    "surtur": "ares armor attuma crossbones cullobsidian ironpatriot knightsvow psylocke skaar spiderham surtur zabu".split(),
    "surturwar": "nebula zabu ebonymaw armor surtur shangchi warmachine crossbones cullobsidian typhoidmary skaar infinaut".split(),
    "warmachine": "domino doctordoom ebonymaw electro giganto infinaut jubilee lockjaw magneto professorx warmachine wave".split(),
    "hercules": "arana drstrange ghostspider hercules humantorch tribunal madameweb magik multipleman peniparker sparky symbiotespiderman".split(),
    "hercmove": "cloak dagger drstrange ghostspider heimdall hercules humantorch hydrastomper ironfist kraven silk vulture".split(),
    "ajax": "abomination ajax cassandranova cyclops highevo hulk laufey mistyknight polarishop rogue thing wasp".split(),
    "invisible": "cable captainmarvel gambit grandmaster invisiblewoman killmonger lukecage mobius rogue sera shadowking shangchi".split(),
    "invishela": "crystal death giganto hela hulk infinaut invisiblewoman ironman jubilee magik modok odin".split(),
    "redonslaught": "antipolarmagneto arthurpendragon captainbritain captainmarvel dragonlord grandmaster ikari ironlad manthing psylocke redonslaught surge".split(),
    "superioriron": "americachavez antipolarmagneto captainmarvel ensabahnur janefosterff phastos psylockeff redonslaught superiorironman surge thanosff zabu".split(),
    "dormammu": "dormammu dragonmoon elektra laufey nicominoru silversable squirrelgirl tombstone deaconfrost werewolf zombieblade zombievenom".split(),
    "venomsix": "bucky carnage frigga morganlefay nicominoru sinistersix tombstone uncleben venom x23 zombienova zombievenom".split(),
    "dormadestroy": "bucky carnage death debrii dormammu killmonger squirrelgirl uncleben venom weaponx x23 zombievenom".split(),
    "weaponx": "adamantium carnage death sabretooth thehunger tombstone venom weaponx wolverine x23 zombienova zombievenom".split(),
    "morgan": "angel carnage iceman morganlefay nicominoru thehunger phoenixforce tombstone venom zombiereed zombienova zombievenom".split(),
    "deathff": "carnage deathff firehair jubilee magik misery nicominoru venom zombiegiant zombiereed zombienova zombievenom".split(),
    "helicarrier": "quinjet ironpatriot collector victoriahand swordmaster shadowking coulson corvusglaive ladysif ghostrider devildino helicarrier".split(),
    "captaincarter": "agony americachavez forge dolphin mrsinister brood captaincarter maverick silversurfer profxdoomsday jubileess stick".split(),
    "majorvictory": "agent13 coulson devildino katebishop majorvictory mariahill mirage mystique quinjet redwolfff valentina victoriahand".split(),
    "askani": "captaincarter frigga knightsvow linlie moongirl moonstone motheraskani nicominoru quinjet victoriahand wasp zabu".split(),
    "bastion": "quinjet merlinavalon snowguard mariahill katebishop linlie reedbeast victoriahand cosmo frigga bastion moonstone".split(),
    "stryfe": "doctordoomdoomsday finfangfoom kluh lunasnow mariahill mobius mordred nicominoru pixie redonslaught roguescion stryfe".split(),
    "jackflag": "agony cable captaincarter crystal forge jackflag dolphin jubileess prodigy profxdoomsday stick surge".split(),
    "submariner": "agony captainbritain ironlad isca jubileess maverick mrsinister profxdoomsday stick submariner surge zabu".split(),
    "stormhof": "nova agony americachavez stormhof brood silversurfer venus killmonger scarletqueen profxdoomsday lunasnow professorx".split(),
    "doomwitch": "doomwitch doctordoomdoomsday ironman klaw lunasnow mystique professorx ravonna stardust superskrull surge zabu".split(),
    "diamondback": "ajax antivenom diamondback domino hazmat lukecage malekith manthing quicksilver redguardian speed wiccan".split(),
    "diamondevo": "abomination ajax cassandranova cyclops diamondback hazmat hellcowff highevo polarishop scorpion scorpionbnd surge".split(),
    "tarantula": "ares cullobsidian enchantress lizard redskull sauron skaar surtur tarantula typhoidmary zabu zero".split(),
    "xorn": "cloak drstrange ghostspider hercules hulkbuster humantorch ironfist tribunal madameweb magik multipleman xorn".split(),
    "rossares": "zabu hydrabob ross armor cosmo juggernaut surtur ares attuma crossbones cullobsidian skaar".split(),
    "rosshela": "blackknight blade ross ladysif ghostrider warmachine hellcow blackcat aero hela infinaut death".split(),
    "morgandiscard": "x23 blade swarm wildchild carnage marrow angel colleenwing venom morganlefay profxdoomsday fantomex".split(),
    "weaponh": "apocalypse blade corvusglaive dracula gambit khonshu modok morbius scorn weaponh zombieblackcat zombiepowerman".split(),
    "zombiecat": "apocalypse blade colleenwing corvusglaive dracula gambit khonshu modok morbius proximamidnight scorn zombieblackcat".split(),
    "maryjane": "batroc cosmo hydrastomper janefosterff kraven maryjane nightcrawler samwilson silk spidermanbnd thanosff venus".split(),
    "spiderpunk": "arana cosmo drstrange fncarnage ghostspider humantorch juggernaut madameweb multipleman peniparker spiderpunk symbiotespiderman".split(),
    "mercury": "caliban cosmicghostrider doctordoom2099 doctordoom hulkling iwfs ironlad isca legion mercury moondragon samwilson".split(),
    "fallenone": "antipolarmagneto arthurpendragon captainbritain doctordoom2099 doctordoomdoomsday fallenone gambitshang knightsvow lancelot wingbeat psylockeff roguescion".split(),
    "ramatut": "captainbritain doctordoomdoomsday knightsvow wingbeat merlin mffs ramatut redonslaught scarletqueen stryfe surge zabu".split(),
    "ramawong": "brucebanner legion mastermold phastos ramatut scarletqueen sentry sersi spiderham sunspot wong zabu".split(),
    "ramadoom": "blade corvusglaive doctordoomdoomsday ghostrider firstghostrider gorr hellcow ironman khonshu psylockeff ramatut redonslaught".split(),
    "kang": "quinjet loki kingeitri ironpatriot cable cosmo scarletqueen kang shadowking lunasnow motheraskani gambithod".split(),
}

# Pour un premier modèle : 4 archétypes différents, dont un bâti sur Activate.
STARTER = {k: DECKS[k] for k in ("ongoing", "patriot", "destroy", "activate")}

# Entraînement v3 : les précédents plus les 5 classiques. Les autres decks servent d'examen, jamais vus à l'entraînement.
CLASSIC = {k: DECKS[k] for k in ("deadpool", "serasurfer", "negative", "shuri", "hela")}
TRAIN = {**STARTER, **CLASSIC}
# Arishem : 12 cartes au hasard de plus dans le deck (sportskeeda.com, gfinityesports.com, et une version avec Thanos)
DECKS.update({
    "arishem": "arishem quinjet coulson loki blob nocturne mockingbird adamwarlock phastos wave shangchi magneto".split(),
    "arishemdoom": "arishem sunspot grandmaster armor cosmo phastos baronzemo shangchi absorbingman loki mockingbird doctordoom".split(),
    "arishemthanos": "arishem thanos quinjet victoriahand killmonger mockingbird coulson bluemarvel shangchi mobius blob kazar".split(),
})
HELD_OUT = {k: DECKS[k] for k in ("reveal", "zoo", "discard", "move", "surfer", "control")}
META = {k: DECKS[k] for k in ("doomsday", "nimrod", "galacti", "khonshu", "shaw", "darkhawk", "batroc", "stomper", "merlin")}
# Ajoutés à l'entraînement en v8 : fins de tour surtout, et les nouvelles mécaniques
FRESH = {k: DECKS[k] for k in ("endturn", "firststeps", "highevo", "thanos", "tribunal", "clea", "scorpion", "dazzler", "firehair")}
# Decks récents jamais montrés à l'entraînement
HELD_OUT = {**HELD_OUT, **{k: DECKS[k] for k in ("widow", "bullseye", "doom4", "elsa", "kingpin", "copycat")}}
# Le lot du 24 décembre 2026, jamais montré à v8
LOT = {k: DECKS[k] for k in "speed horsemen eldermoon skaar agony vampires affliction galactivow sinistersix hulkling madameweb mockingbird electro cerebro doom2099 kazoo modok gambitshang".split()}
HELD_OUT = {**HELD_OUT, **LOT}

# Le deuxième lot du 24 décembre 2026, jamais montré à v8
LOT2 = {k: DECKS[k] for k in "supergiant gorgon malekith zombies fantomex moongirl bounce frigga sparky shanna gilgamesh gilmock virus chord vampdust hawkbeast monstrorogue evojane".split()}
HELD_OUT = {**HELD_OUT, **LOT2}

# v9 apprend les deux lots, sauf 8 decks gardés pour l'examen
UNSEEN = "doom2099 kazoo gambitshang eldermoon vampdust gilmock gorgon sparky".split()
LATE = {k: d for k, d in {**LOT, **LOT2}.items() if k not in UNSEEN}
HELD_OUT = {k: d for k, d in HELD_OUT.items() if k not in LATE}

# Le troisième lot du 24 décembre 2026, jamais montré à aucune IA
LOT3 = {k: DECKS[k] for k in "loki lokithanos victoria nickfury miracle surtur surturwar warmachine hercules hercmove ajax invisible invishela redonslaught superioriron".split()}
HELD_OUT = {**HELD_OUT, **LOT3}

# Le quatrième lot, même jour, jamais montré à aucune IA
LOT4 = {k: DECKS[k] for k in "dormammu venomsix dormadestroy weaponx morgan deathff helicarrier captaincarter majorvictory askani bastion stryfe jackflag submariner stormhof doomwitch diamondback diamondevo tarantula xorn rossares rosshela morgandiscard".split()}
HELD_OUT = {**HELD_OUT, **LOT4}

# Le cinquième lot, du 25 décembre 2026, jamais montré à aucune IA
LOT5 = {k: DECKS[k] for k in "weaponh zombiecat maryjane spiderpunk mercury fallenone ramatut ramawong ramadoom kang".split()}
HELD_OUT = {**HELD_OUT, **LOT5}

# v10 apprend deux decks sur trois des lots 3 à 5 ; le troisième reste jamais vu, pour mesurer honnêtement
RECENT = {k: d for i, (k, d) in enumerate({**LOT3, **LOT4, **LOT5}.items()) if i % 3 < 2}
HELD_OUT = {k: d for k, d in HELD_OUT.items() if k not in RECENT}

# Arishem, du 26 décembre 2026, jamais montré à aucune IA
JUDGE = {k: DECKS[k] for k in ("arishem", "arishemdoom", "arishemthanos")}
HELD_OUT = {**HELD_OUT, **JUDGE}

# Rayons du choix de deck sur la page : chaque deck est dans un seul
FAMILIES = {name: keys.split() for name, keys in {
    "Grosses cartes": "doomsday horsemen speed skaar hulkling doom4 shuri monstrorogue surtur surturwar warmachine redonslaught superioriron stryfe tarantula rossares doomwitch mercury fallenone ramatut ramawong ramadoom",
    "Petites cartes": "zoo kazoo eldermoon elsa clea bounce frigga shanna gilgamesh gilmock",
    "Continu": "ongoing patriot dazzler tribunal doom2099 cerebro ajax diamondback diamondevo",
    "Révélation": "reveal surfer serasurfer shaw galacti galactivow chord captaincarter jackflag submariner stormhof",
    "Destruction": "destroy deadpool nimrod electro firehair fantomex dormammu dormadestroy weaponx venomsix morgan deathff",
    "Défausse": "discard khonshu modok hela bullseye moongirl rosshela morgandiscard weaponh zombiecat helicarrier",
    "Déplacement": "move batroc stomper kingpin madameweb sparky hercules hercmove maryjane spiderpunk xorn",
    "Gêne et vol": "control darkhawk gambitshang widow scorpion affliction vampires highevo copycat supergiant gorgon malekith vampdust hawkbeast evojane invisible",
    "Fins de tour": "firststeps endturn",
    "Arishem": "arishem arishemdoom arishemthanos",
    "Combos": "thanos mockingbird negative agony sinistersix merlin activate zombies virus loki lokithanos victoria nickfury miracle invishela majorvictory askani kang bastion",
}.items()}
