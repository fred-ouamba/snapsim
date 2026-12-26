"""Étiquettes de deck : celles de cards.json, plus celles d'ici. Elles servent à l'évaluateur de decks (deck_score.py), au
constructeur, et à l'IA à partir de v11. Les versions d'avant ne les ont pas apprises et les ignorent. Trois sortes :
- `besoin_...` : la carte est faible si le deck ne fournit pas ce qu'elle attend (Ikari sans carte qui affaiblit) ;
- ce qui répond à ces besoins (affaiblit_en_jeu, cree_en_main...) ;
- des faits utiles à la cohérence (surprise_finale, malus_a_enlever...).
"""
from . import CARDS, POOL

LISTES = {
    # ---- besoins ----
    "besoin_adverse_affaibli": "ikari polarishop ajax diamondback scorpionbnd",
    "besoin_cree_en_main": "eson victoriahand quinjet gambithod collector",
    "besoin_cree_en_jeu": "mockingbird strangesupreme reedbeast zombiereed gambithod",
    "besoin_cree_dans_deck": "kingeitri ross",
    "besoin_cartes_detruites": "elixir adamantium phoenixforce deathff archangel firelord morganlefay knull death firehair angel muse weaponx fantomex wildchild zombievenom",
    "besoin_cartes_defaussees": "ghostrider hela khonshu firelord morganlefay fantomex wildchild miek morbius colonelamerica blackknight dracula",
    "besoin_adverse_detruit": "fenris stature",
    "besoin_allies_renforces": "lancelot gilgamesh elderdragon jackflag superior venus wolverinehow",
    "besoin_etre_renforce": "clea submariner sebastianshaw superiorironman wolverinehow entropichavok fallenone maverick stick jubileess lasher danger profxdoomsday captaincarter",
    "besoin_vol": "deaconfrost",
    "besoin_sorts": "nicholasscratch",
    "besoin_energie_en_trop": "sunspot shehulk ladybullseye stormhof starlordsun magus warlock brucebanner infinaut",
    "besoin_tout_depenser": "speed vampkillmonger wiccan moondragon",
    "besoin_cote_plein": "antman dazzler htfs thingfs mojo elsa ensabahnur wolfsbane sage juggernauthow vampenchantress captain captaincarter bluemarvel msmarvel kluh",
    "besoin_etre_seul": "namor orka galactus namorita namora warpath",
    "besoin_fins_de_tour": "iwfs fantasticar aurora",
    "besoin_activations": "jocasta aurora herbie",
    "besoin_cartes_a_4": "zabu airwalker captainbritain arthurpendragon caliban knightsvow antipolarmagneto",
    "besoin_cartes_a_6": "novafrankie caiera hulkling blink zola lockjaw jubilee",
    "besoin_petites_puissances": "ravonna bast mrnegative agentvenom valkyrie karenpage",
    "besoin_grosses_puissances": "skaar surtur ross ares wilsonfisk taskmaster manspider zola fastball adamantium tribunal ironman",
    "besoin_puissance_negative": "annihilus viper shadowking valkyrie inversion",
    "besoin_rochers": "ozymandias",
    "besoin_deplacer_adverse": "scream kingpin batroc kraven",
    "besoin_deplacables": "auntmay spidersense sparky maryjane hydrastomper miles prowler",
    "besoin_mener": "vivvision zombiepowerman omegared ssfs galactusfs crossbones adamwarlock tarantula punisherwm askanison vampchavez galactus ironpatriot wilsonfisk",
    "besoin_perdre": "isca martyr zombiecarol captainmarvel",
    "besoin_adversaire_charge": "ronan darkhawk",
    "besoin_grande_main": "devildino madthinker moongirl nakia gwenpool kahhori redwolfff psylockeff bast knightsvow chamber sirpercy profxdoomsday mffs headpool nightmare astral stryfe",
    "besoin_petite_main": "strongguy modok",
    "besoin_belle_revelation": "wong odin grandmaster absorbingman misery firehair ssfs doctordoomdoomsday joaquin astral chameleon stryfe",
    "besoin_beau_continu": "onslaught moonstone mystique magus doctordoomdoomsday captain spectrum goliath",
    "besoin_malus_a_enlever": "zero sauron lukecage",
    "besoin_carte_chere_en_main": "dragonlord polarishop redwing psylockeff wingbeat valentina antivenom hydroman",
    "besoin_carte_3_ou_4_en_main": "antipolarmagneto airwalker",
    "besoin_horde": "zombiegiant zombieblade",
    "besoin_jouer_une_carte": "doctordoom2099 moondragon electro havok",
    "dure_a_jouer": "ikari crossbones cullobsidian giganto infinaut ebonymaw sentry",
    # ---- ce qui y répond ----
    "affaiblit_en_jeu": "hazmat scorpion spiderwoman janefosterff redguardian fastball hellcowff bullseye ladybullseye scream caliban selenehof laufey vampenchantress kingpin omegasentinel "
                        "fantomex marrow manthing usagent whitewidow spiderman2099 lasher lockheed spiderpunk rocketgroot clea inversion dragonmoon selene boomerang zombieblade valkyrie shadowking",
    "cree_en_main": "sentinel agent13 mantis moongirl whitequeen cable swarm prowler merlin coulson nickfury mariahill ironpatriot katebishop mirage valentina hood frigga daken snowguard merlinavalon "
                    "bastion motheraskani majorvictory moleman sandstorm doomguard docockff esme infinityultron shangchirings ancientone vampkillmonger clea peniparker blackknight submariner helicarrier "
                    "virus dormammu moirax scarletqueen reedbeast ramatut",
    "cree_en_jeu": "squirrelgirl whitetiger doctordoom brood debrii mrsinister ultron doctordoom2099 arthurpendragon rhino lunasnow samwilson askanison linlie shanna scarletspider mysterio sentry "
                   "thehunger zombiereed zombiewanda zombienova zombievenom zombiesentry zombiegiant zombieblade multipleman nimrod zola bucky uncleben leader zombiegalacti",
    "cree_dans_deck": "arishem thanos agamotto thor betaray shadowdd zombiegalacti",
    "renforce_durable": "nova ironheart forge nakia okoye americachavez shuri karenpage marvelboy phastos gwenpool mffs vivvision profxdoomsday kahhori wingbeat captainbritain silversurfer spectrum shoulao "
                        "starhawk triton awesomeandy toxiedoxie tarantula virus fantasticar maryjane spidermanbnd yelena elsa scorn janefosterff knightsvow aurora dolphin wolverinehow stormhof stick "
                        "jubileess hulkbuster agony maverick arana websling fanfei sparky headpool surge redwolfff galacta docockff arthurpendragon shangchirings inversion venus",
    "vole_puissance": "silversable laufey dragonmoon vampenchantress vampkillmonger zombieblade selenehof scream boomerang spiderpunk rocketgroot cassandranova vampchavez deaconfrost",
    "fait_des_sorts": "fastball adamantium wingbeat knightsvow incursion thehunger virus deafening astral sandstorm spidersense inversion websling scarletqueen merlin agamotto",
    "garde_de_l_energie": "hopesummers corvusglaive wiccan psylocke jenniferkale starlordsun kraglin superior peniparker x23 punisherwm fallenone electro lunasnow entropichavok",
    "pose_des_rochers": "debrii rhino moleman sandstorm korg rockslide terrax cannonball",
    "charge_adversaire": "korg rockslide mastermold blackwidow maximus crystal whitewidow terrax",
    "belle_revelation": "ironheart silversurfer spectrum whitetiger doctordoom squirrelgirl ultron blackpanther brood zola mrsinister scorpion hazmat psylocke nakia okoye phastos gwenpool janefosterff kahhori "
                        "ladybullseye mirage sentinel agent13 dragonlord antipolarmagneto jubilee hela arthurpendragon laufey vampenchantress shanna infinityultron morganlefay deathff gilgamesh whitequeen "
                        "wolfsbane venom carnage finfangfoom shuri",
    "beau_continu": "ironman tribunal bluemarvel klaw kazar mrfantastic cerebro devildino omegared knull doomwitch msmarvel captaincarter gorr jackflag lancelot warpath namor orka mojo antman darkhawk ronan "
                    "hydrastomper morbius goliath patriot muse dazzler moonstone superskrull",
    "malus_a_enlever": "lizard redskull typhoidmary ebonymaw infinaut goose starbrand electro attuma hazmat yellowjacket",
    "enleve_mon_texte": "zero sauron enchantress virus",
    "affaiblit_aussi_les_miens": "hazmat typhoidmary manthing usagent yellowjacket hellcowff laufey selene valkyrie",
    "protege_du_malus": "lukecage colossus",
    "puissance_negative": "hood sentry greengoblin hobgoblin mrnegative debrii rhino",
    "triche_sur_le_cout": "dragonlord polarishop redwing jubilee lockjaw blink malekith baronzemo antipolarmagneto airwalker wadewilson spidernoir eson makkari",
    "reprend_en_main": "beast toxin falcon kittypryde boomerang morganlefay bastion deadpool sabretooth",
    "horde": "thehunger zombiereed zombiewanda zombienova zombievenom zombiesentry zombiegiant zombieblade",
    "bloque_mes_effets": "cosmo professorx armor stardust supergiant goose caiera",
    "defausse_ciblee": "blade colleenwing ladysif swordmaster bullseye zombiepowerman firstghostrider blackcat zombieblackcat",
    "defausse_beaucoup": "modok corvusglaive hellcow moonknight silversamurai gambit bullseye",
    "detruit_plusieurs": "carnage venom deathlok zombiecarol misery destroyer tombstone hellcowff killmonger deathstrike",
    "revient_souvent": "apocalypse weaponh deadpool sabretooth x23 wolverine swarm headpool scorn proximamidnight khonshu",
    # ---- faits de jeu ----
    "surprise_finale": "captainmarvel dracula mbaku taskmaster zombiegalacti infinaut death doctordoomdoomsday odin heimdall destroyer hulkling knull shehulk monstro magneto aero shangchi elderdragon skaar "
                       "mockingbird sasquatch gorr blackpanther zola alioth hela spidersense gilgamesh finfangfoom galactus tribunal valkyrie annihilus leader deathff hobgoblin martyr",
    "se_voit_venir": "sunspot antman morbius bishop angela colossus wong electro ronan darkhawk invisiblewoman galactusfs nebula thena havok isca hydrastomper goliath",
    "vise_la_main_adverse": "iceman scorpion blackbolt leech whitequeen spiderham dragonmoon zombieblade roguescion selene mirage morph docock boomerang silversamurai",
    "utilise_ma_derniere_carte": "mystique absorbingman taskmaster frigga manspider blink ghostspider shoulao triton sparky",
    "tient_un_lieu": "armor professorx storm ebonymaw goose stardust jeangrey invisiblewoman cosmo mercury caiera iwnamor negasonic",
}


def _auto(k):
    c, out = CARDS[k], []
    t, p, cost = c["text"], c["power"], c["cost"]
    if p >= 10: out.append("puissance_10_ou_plus")
    if p <= 1: out.append("puissance_1_ou_moins")
    if cost <= 3 and p >= 4 and p >= 2 * cost - 1: out.append("forte_tot")
    return out


_inconnues = {x for v in LISTES.values() for x in v.split()} - set(POOL)
assert not _inconnues, f"cartes inconnues : {_inconnues}"
DE_DECK = {k: list(dict.fromkeys([*CARDS[k]["tags"], *(t for t, v in LISTES.items() if k in v.split()), *_auto(k)])) for k in POOL}
TOUTES = sorted({t for v in DE_DECK.values() for t in v})
