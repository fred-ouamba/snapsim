//! Moteur de règles. L'ordre de résolution est décrit dans RULES.md.
//! Une carte est désignée par son index (Id) dans `Game::cards` et le garde toute la partie.
use crate::cards::{k, rule, rules, DEFS, POOL};
use crate::locations::{self as loc, DRAFT, LOCS};
use crate::util::{List, Rng};

/// Tuteur : construire une partie à partir d'une description. Enfant de ce module pour accéder à ses champs privés.
#[path = "setup.rs"]
pub mod setup;

pub type Id = u16;
pub const MAX_HAND: usize = 7;
pub const SLOTS: usize = 4;
pub const CAP: i64 = 1_000_000_000;
pub const MAX_REVEALS: i32 = 300;
// 0..20 jouer (main*3 + lieu) | 24..59 déplacer ((lieu*4 + place)*3 + cible) | 60..71 activer (lieu*4 + place)
pub const END_TURN: usize = 21;
pub const SNAP: usize = 22;
pub const RETREAT: usize = 23;
pub const MOVE0: usize = 24;
pub const ACTIVATE0: usize = 60;
pub const N_ACTIONS: usize = ACTIVATE0 + 12;
/// Qui parle dans le journal : toi contre l'IA, toi contre un bot, ou deux joueurs que tu regardes (`Game::cast`).
const WHO: [[&str; 2]; 3] = [["Toi", "L'IA"], ["Toi", "Le bot"], ["Joueur 1", "Joueur 2"]];
const WHO_PLAYS: [[&str; 2]; 3] = [["Tu joues", "L'IA joue"], ["Tu joues", "Le bot joue"], ["Joueur 1 joue", "Joueur 2 joue"]];
const WHO_SIDE: [[&str; 2]; 3] = [["de ton côté", "du côté de l'IA"], ["de ton côté", "du côté du bot"], ["du côté du joueur 1", "du côté du joueur 2"]];
const WHO_DECK: [[&str; 2]; 3] = [["de ton deck", "du deck de l'IA"], ["de ton deck", "du deck du bot"], ["du deck du joueur 1", "du deck du joueur 2"]];
pub const WHO_HAND: [[&str; 2]; 3] = [["ta main", "la main de l'IA"], ["ta main", "la main du bot"], ["la main du joueur 1", "la main du joueur 2"]];
/// Partie regardée : la vue montre les deux mains.
pub const WATCHED: u8 = 2;

#[derive(Clone, Copy, PartialEq)]
pub enum Plan {
    Play,
    Move(u8),
    Activate,
}

/// d = carte d'origine, t = texte actif (diffère après Mystique, Rogue, Absorbing Man, Symbiote).
#[derive(Clone, Copy)]
pub struct Card {
    pub d: u16,
    pub t: u16,
    pub owner: u8,
    pub loc: i8,
    pub mark: i8,
    pub n: u16,
    pub seq: u32,
    pub perm: i64,
    pub base: i64,
    pub cost_mod: i64,
    /// Bonus continus, recalculés par `ensure`.
    pub add: i64,
    /// Pertes de puissance continues, recalculées par `ensure`, et pertes permanentes cumulées (Scorpion Brand New Day).
    pub neg: i64,
    pub cut: i64,
    pub revealed: bool,
    pub silenced: bool,
    pub created: bool,
    pub moved: bool,
    pub used: bool,
    pub displaced: bool,
    pub mordo: bool,
    /// Choisie par Zombie Galacti au début de la partie.
    pub chosen: bool,
    /// Déjà vue par les deux joueurs (jouée, défaussée, ajoutée).
    pub seen: bool,
    /// Dévoilée dans sa main (Iceman, Galactus First Steps, Red Hulk) : l'autre joueur sait qu'elle y est, jusqu'à ce qu'elle retourne dans le deck.
    pub shown: bool,
    /// Tirée au hasard dans un deck (Arishem, District X) et jamais piochée : même son joueur ne sait pas ce que c'est.
    pub fog: bool,
    /// Ajoutée au deck par Arishem (seulement pour l'affichage).
    pub judged: bool,
    /// Tour où son Quickdraw est actif.
    pub quick: i32,
    /// Renforcée par Surge : l'effet recommence quand elle est jouée.
    pub surged: bool,
    /// Tour où elle peut se déplacer (-1 = toujours), où elle est gratuite, où elle coûte 1 de moins.
    pub roam: i8,
    pub cheap: i8,
    pub less: i8,
    /// Sinister Six : 1 = EVIL, 2 = jouée aussi.
    pub evil: u8,
    /// A déjà volé de la puissance.
    pub stole: bool,
    /// Iron Patriot : tour et lieu à gagner pour la réduction.
    pub due: i8,
    pub spot: u8,
    /// Puissance de base, et combien de fois elle compte dans `perm` (1, 2 une fois doublée, 0 si la puissance a été fixée).
    pub root: i64,
    pub times: i64,
    /// Nico Minoru : sort du moment (1 à 7, 0 = pas encore tiré), et sorts déjà passés, un bit chacun.
    pub spell: u8,
    pub past: u8,
    /// Créée dans une main (Victoria Hand). Red Onslaught : ses 3 textes, tirés quand il arrive en jeu.
    pub gift: bool,
    pub trio: [u16; 3],
    /// Capacité coupée par Deep Space, tant qu'elle y reste.
    pub numbed: bool,
    /// Tour où elle ne peut pas être jouée (Toxie Doxie).
    pub ban: i8,
    /// Tour où elle a été détruite (Elixir), où elle s'est déplacée (Mary Jane).
    pub died: i8,
    pub went: i8,
}

impl Card {
    pub fn new(d: u16, owner: usize) -> Card {
        let x = &DEFS[d as usize];
        Card {
            d, t: d, owner: owner as u8, loc: -1, mark: -9, n: 0, seq: 0, perm: x.power, base: x.cost,
            cost_mod: 0, add: 0, neg: 0, cut: 0, revealed: false, silenced: false, created: false, moved: false, used: false,
            displaced: false, mordo: false, chosen: false, seen: false, shown: false, fog: false, judged: false, quick: -9, surged: false, roam: 0, cheap: 0, less: 0, evil: 0, stole: false, due: 0, spot: 0, root: x.power, times: 1, spell: 0, past: 0, gift: false, trio: [0; 3], numbed: false, ban: 0, died: 0, went: 0,
        }
    }
    #[inline]
    pub fn p(&self) -> usize {
        self.owner as usize
    }
    #[inline]
    pub fn l(&self) -> usize {
        self.loc as usize
    }
    pub fn cost(&self) -> i64 {
        (self.base + self.cost_mod).max(0)
    }
    #[inline]
    pub fn has(&self, r: u64) -> bool {
        !self.silenced && (rules(self.t) & r != 0 || (self.t == k::REDONSLAUGHT && self.trio.iter().any(|&t| rules(t) & r != 0)))
    }
    /// Sort : pas de puissance, banni juste après son effet.
    pub fn skill(&self) -> bool {
        rules(self.d) & rule::SKILL != 0
    }
    /// Fixe la puissance. `root` : elle devient aussi la puissance de base ; sinon changer la base ensuite n'y fait plus rien.
    pub fn set_power(&mut self, v: i64, root: bool) {
        (self.perm, self.cut) = (v, 0);
        (self.root, self.times) = (v, root as i64) // `perm - root` : tout ce qu'elle a gagné ou perdu depuis
    }
    pub fn is_ongoing(&self) -> bool {
        !self.silenced && DEFS[self.t as usize].ongoing
    }
    pub fn vanilla(&self) -> bool {
        self.silenced || !DEFS[self.t as usize].ability
    }
}

/// Qui agit en ce moment.
#[derive(Clone, Copy)]
pub enum By {
    Nobody,
    Card(Id),
    Loc(usize),
    /// Un effet qui attendait la carte suivante (Forge, Shuri…).
    Text(u16),
}
/// Les effets continus, notés un par un le temps d'un calcul : sur les cartes, puis sur les lieux (lieu, joueur, de quoi, ajouté, multiplié par).
#[derive(Clone)]
pub struct Probe {
    cards: Vec<(Id, From, i64)>,
    sides: Vec<(usize, usize, From, i64, i64)>,
    was: ([[i64; 2]; 3], [[i64; 2]; 3]),
}
/// D'où vient un changement de puissance, pour la page : une carte (son nom), un lieu, la carte elle-même, une carte cachée ou rien de précis.
#[derive(Clone, Copy, PartialEq)]
pub enum From {
    Card(u16),
    Loc(u8),
    Itself,
    Hidden,
    Else,
}
impl From {
    /// (sorte, numéro) pour la page.
    pub fn code(self) -> (usize, usize) {
        match self {
            From::Card(d) => (0, d as usize),
            From::Loc(l) => (1, l as usize),
            From::Itself => (2, 0),
            From::Hidden => (3, 0),
            From::Else => (4, 0),
        }
    }
}

/// Une étape du journal : une phrase (@3@ = nom du lieu 3) et, aux moments clés, le plateau vu par le joueur 0.
#[derive(Clone)]
pub struct Step {
    pub text: String,
    pub view: Option<String>,
}

#[derive(Clone)]
pub struct Game {
    pub rng: Rng,
    pub cards: Vec<Card>,
    pub deck: [Vec<Id>; 2],
    pub hand: [List<MAX_HAND>; 2],
    pub discarded: [Vec<Id>; 2],
    pub staged: [Vec<(Id, Plan)>; 2],
    /// 4 places, mais une carte peut être posée à la place d'une autre dont le départ est prévu : la liste est alors plus longue.
    pub board: [[List<8>; 2]; 3],
    pub locs: [u8; 3],
    pub open: [bool; 3],
    pub loc_mark: [i32; 3],
    /// Effets uniques des lieux déjà utilisés, par joueur ([0] seul pour « le premier à... ») ; Brooklyn Bridge : tour où l'on y a joué.
    pub loc_used: [[i32; 2]; 3],
    /// Sanctum Infinitum : la carte défaussée à rendre. Fractured Frontier : la carte réduite, et le tour.
    pub held: [Option<Id>; 2],
    pub bargain: [Option<Id>; 2],
    pub bargain_turn: i32,
    /// Time Theater : dernière carte piochée, et copie à la place de la prochaine pioche. Sacred Timeline : main de départ.
    pub drawn_last: [Option<Id>; 2],
    pub redraw: [bool; 2],
    pub opening: [List<3>; 2],
    /// Lemuria : tour où les cartes jouées ne se révèlent pas.
    pub doze: i32,
    /// District X : les decks sont faits de cartes que personne ne connaît.
    pub wild: bool,
    /// Arishem était dans le deck : 24 cartes, tout le monde le voit.
    pub judge: [bool; 2],
    pub turn: i32,
    pub energy: [i64; 2],
    pub next_energy: [i64; 2],
    pub passed: [bool; 2],
    pub resolving: bool,
    pub played_here: [[i32; 2]; 3],
    pub played_last_turn: [i32; 2],
    /// Énergie non dépensée au tour précédent (She-Hulk).
    pub unspent: [i64; 2],
    shield: [bool; 2],
    pub last_played: [Option<Id>; 2],
    pub next_fx: [Vec<(u16, i64)>; 2],
    pub sandman: i32,
    pub wave: i32,
    /// Snowguard Hawk : dernier tour où les lieux n'ont pas d'effet.
    pub mute: i32,
    pub cloak: (i32, i32),
    /// Incursion Event : (tour, lieu) d'où les cartes peuvent partir.
    pub loose: (i32, i32),
    pub moved_turn: i32,
    pub discard_count: [i64; 2],
    pub moved_count: [i64; 2],
    /// Énergie en plus à chaque tour (Corvus Glaive).
    pub max_energy: [i64; 2],
    /// Cartes détruites et pas revenues.
    pub grave: [Vec<Id>; 2],
    /// Thanos Fractured Frontier : tirs chargés, et joueurs qui l'avaient dans leur deck.
    pub shots: [List<32>; 2],
    pub loader: [bool; 2],
    /// Infinity Stones jouées, un bit par pierre.
    pub stones: [u8; 2],
    /// Personnages encore à marquer pour Sinister Six ; coût des cartes créées jouées (Gambit), tours sans énergie perdue (Speed),
    /// cartes qui ont volé de la puissance (Deacon Frost).
    pub evil: [u8; 2],
    pub made_cost: [i64; 2],
    /// Cartes créées jouées (The Grand Design).
    pub made_n: [i64; 2],
    /// Black Swan : dernier tour où les cartes à 1 sont gratuites. Aunt May : dernier tour où le joueur a déplacé une carte lui-même.
    pub swan: [i32; 2],
    pub glided: [i32; 2],
    /// Cartes déplaçables jouées (Spider Sense). Tours avec défausse, et le dernier (Colonel America).
    pub glides: [i64; 2],
    pub disc_turns: [i64; 2],
    pub disc_mark: [i32; 2],
    /// Lieux où l'on a perdu une carte, un bit chacun (Muse).
    pub lost_at: [u8; 2],
    /// (tour, lieu) : Hellion y attire, Web Sling en fait partir une.
    pub pull: [(i32, i32); 2],
    pub sling: [(i32, i32); 2],
    /// Dernier personnage joué au tour précédent (Triton).
    pub prev_last: [Option<Id>; 2],
    /// Tours de suite avec de l'énergie en trop, tours à 2 cartes ou plus, cartes Révélation jouées.
    pub idle: [i64; 2],
    pub multi: [i64; 2],
    pub reveals: [i64; 2],
    pub full_turns: [i64; 2],
    pub thieves: [i32; 2],
    /// Supergiant : tour où les cartes jouées restent cachées ; (carte, jouée ?) face cachée jusqu'à la fin.
    pub veil: i32,
    pub asleep: Vec<(Id, bool)>,
    /// Cartes de chaque joueur détruites, Techno-Organic Virus joués, dernière carte déplacée et son lieu de départ.
    pub own_lost: [i64; 2],
    pub viruses: [i64; 2],
    pub last_moved: [Option<(Id, u8)>; 2],
    /// Gorgon : surcoût des cartes créées.
    tax: [i64; 2],
    /// Mobius : joueurs qui l'ont en jeu.
    fixed: [bool; 2],
    /// Pour la page : (absorbeur, carte absorbée, puissance).
    pub absorbed: Vec<(Id, u16, i64)>,
    /// Invisible Woman First Steps : répétitions des fins de tour, ce tour-ci.
    pub again: [i32; 2],
    split: [bool; 2],
    pub destroyed_count: i64,
    pub destroyed_power: i64,
    pub fuel: i32,
    nest: u8,
    pub priority: usize,
    pub cubes: i64,
    pub pending: i64,
    pub snapped: [bool; 2],
    /// Journal lisible, seulement pour la page de jeu.
    pub trace: Option<Vec<Step>>,
    /// Carnet des puissances, tenu seulement avec le journal : (carte, de quoi, combien) ; `last` : (carte, puissance) à la dernière lecture.
    pub ledger: Vec<(Id, From, i64)>,
    last: Vec<(u16, i64)>,
    /// Bonus continus notés par `parts`, le temps d'un calcul.
    probe: Option<Probe>,
    /// Pour le journal : la carte ou le lieu dont l'effet est en cours.
    by: By,
    /// Pour la page seulement : ligne de `WHO`.
    pub cast: u8,
    /// Pour la page seulement (rempli quand `trace` existe) : cartes détruites (false) ou bannies (true), par propriétaire.
    pub lost: [Vec<(u16, bool)>; 2],
    pub done: bool,
    pub winner: Option<usize>,
    pub retreated: Option<usize>,
    seq: u32,
    pub dirty: bool,
    pub side: [[i64; 2]; 3],
    pub mult: [[i64; 2]; 3],
    auras: [List<24>; 2],
    aura_n: [[u8; 24]; 2],
    /// Texte de chaque aura : celui de la carte, ou celui d'un allié pour Moonstone.
    aura_t: [List<24>; 2],
}

fn own_cards(p: usize) -> std::ops::Range<Id> {
    (p * 12) as Id..(p * 12 + 12) as Id
}

impl Game {
    /// deck0/deck1 : 12 index de cartes différents, sans jeton.
    pub fn new(decks: [&[u16]; 2], seed: u64, locs: Option<[u8; 3]>) -> Result<Game, String> {
        for d in decks {
            let ok = d.len() == 12
                && d.iter().enumerate().all(|(i, x)| {
                    DEFS.get(*x as usize).is_some_and(|c| !c.token) && !d[..i].contains(x)
                });
            if !ok {
                return Err("un deck = 12 cartes différentes, sans jeton".into());
            }
        }
        let mut g = Game {
            rng: Rng(seed), cards: Vec::with_capacity(48), deck: Default::default(), hand: Default::default(),
            discarded: Default::default(), staged: Default::default(), board: Default::default(), locs: [0; 3],
            open: [false; 3], loc_mark: [0; 3], loc_used: [[0; 2]; 3], held: [None; 2], bargain: [None; 2], bargain_turn: -9, drawn_last: [None; 2], redraw: [false; 2], opening: Default::default(), doze: -9, wild: false, judge: [false; 2], turn: 0, energy: [0; 2], next_energy: [0; 2], passed: [false; 2],
            resolving: false, played_here: [[0; 2]; 3], played_last_turn: [0; 2], moved_count: [0; 2], max_energy: [0; 2], shots: Default::default(), loader: [false; 2], evil: [0; 2], made_cost: [0; 2], made_n: [0; 2], swan: [0; 2], glided: [0; 2], glides: [0; 2], disc_turns: [0; 2], disc_mark: [0; 2], lost_at: [0; 2], pull: [(0, 0); 2], sling: [(0, 0); 2], prev_last: [None; 2], idle: [0; 2], multi: [0; 2], reveals: [0; 2], mute: -9, full_turns: [0; 2], thieves: [0; 2], veil: -9, asleep: vec![], own_lost: [0; 2], viruses: [0; 2], last_moved: [None; 2], tax: [0; 2], fixed: [false; 2], stones: [0; 2], absorbed: vec![], again: [0; 2], split: [false; 2], grave: Default::default(), unspent: [0; 2], shield: [false; 2], last_played: [None; 2],
            next_fx: Default::default(), sandman: -9, wave: -9, cloak: (0, 0), loose: (0, 0), moved_turn: -9,
            discard_count: [0; 2], destroyed_count: 0, destroyed_power: 0, fuel: MAX_REVEALS, nest: 0, priority: 0,
            cubes: 1, pending: 0, snapped: [false; 2], trace: None, ledger: vec![], last: vec![], probe: None, by: By::Nobody, cast: 0, lost: Default::default(), done: false, winner: None, retreated: None, seq: 0,
            dirty: true, side: [[0; 2]; 3], mult: [[1; 2]; 3], auras: Default::default(), aura_n: [[0; 24]; 2], aura_t: Default::default(),
        };
        for p in 0..2 {
            g.deck[p] = decks[p].iter().map(|&d| g.new_card(d, p)).collect();
        }
        for p in 0..2 {
            let mut d = std::mem::take(&mut g.deck[p]);
            if d.iter().any(|&c| g.c(c).d == k::THANOS) {
                for t in crate::cards::STONES {
                    d.push(g.created(t, p))
                }
            }
            if d.iter().any(|&c| g.c(c).d == k::AGAMOTTO) {
                for t in crate::cards::ARCANA {
                    d.push(g.created(t, p))
                }
            }
            if d.iter().any(|&c| g.c(c).d == k::ARISHEM) {
                // 12 cartes différentes entre elles, parfois identiques à une carte du deck
                g.judge[p] = true;
                let mut v = POOL.clone();
                g.rng.sample(&mut v, 12);
                for &t in &v[..12] {
                    let y = g.created(t, p);
                    (g.m(y).fog, g.m(y).judged) = (true, true);
                    d.push(y)
                }
            }
            if let Some(i) = d.iter().position(|&c| g.c(c).d == k::KANG && !g.c(c).created) {
                // il sort du jeu, ses 4 versions le remplacent
                d.remove(i);
                let mut v = crate::cards::KANGS.clone();
                g.rng.sample(&mut v, 4);
                for &t in &v[..4] {
                    let y = g.created(k::KANG, p);
                    g.m(y).t = t;
                    d.push(y)
                }
            }
            g.rng.shuffle(&mut d);
            d.sort_by_key(|&c| rules(g.cards[c as usize].d) & rule::OPENING_HAND != 0); // le dessus est à la fin
            g.deck[p] = d;
        }
        for p in 0..2 {
            g.choose(p);
            g.unlock(p)
        }
        g.locs = locs.unwrap_or_else(|| g.sample_locs(DRAFT.to_vec()));
        g.priority = g.rng.below(2);
        for p in 0..2 {
            for _ in 0..3 {
                g.draw(p)
            }
            g.opening[p] = g.hand[p].iter().copied().take(3).collect()
        }
        for p in 0..2 {
            if own_cards(p).any(|c| g.c(c).d == k::DORMAMMU) {
                g.create_in_hand(k::RITUAL1, p)
            }
            if own_cards(p).any(|c| g.c(c).d == k::SHANGCHIRINGS) {
                g.create_in_hand(k::TENRINGS, p)
            }
        }
        g.start_turn();
        Ok(g)
    }

    pub(crate) fn sample_locs(&mut self, mut pool: Vec<u8>) -> [u8; 3] {
        [0; 3].map(|_| {
            let k = self.pick_loc(&pool);
            pool.retain(|&x| x != k);
            k
        })
    }
    /// Un lieu au hasard, selon sa rareté.
    fn pick_loc(&mut self, pool: &[u8]) -> u8 {
        let w = |k: u8| LOCS[k as usize].1 as usize;
        let mut x = self.rng.below(pool.iter().map(|&k| w(k)).sum());
        for &k in pool {
            if x < w(k) {
                return k;
            }
            x -= w(k)
        }
        unreachable!()
    }
    pub fn at(&self, l: usize, key: u8) -> bool {
        self.live(l) && self.locs[l] == key
    }
    pub fn anywhere_at(&self, key: u8) -> bool {
        (0..3).any(|l| self.at(l, key))
    }
    /// Places par joueur.
    pub fn cap(&self, l: usize) -> usize {
        if self.at(l, loc::SPACE_THRONE) { 1 } else { SLOTS }
    }
    /// Deep Space : la capacité est coupée tant que la carte est là.
    pub fn numb(&mut self, l: usize, c: Id) {
        if self.at(l, loc::DEEP_SPACE) && !self.c(c).silenced {
            (self.m(c).silenced, self.m(c).numbed, self.dirty) = (true, true, true)
        }
    }
    fn wake_text(&mut self, c: Id) {
        if self.c(c).numbed {
            (self.m(c).silenced, self.m(c).numbed, self.dirty) = (false, false, true)
        }
    }
    /// Après un changement de lieu ou de texte.
    pub fn numb_all(&mut self) {
        for l in 0..3 {
            let here = self.at(l, loc::DEEP_SPACE);
            for p in 0..2 {
                for i in 0..self.board[l][p].len() {
                    let c = self.board[l][p][i];
                    if here && self.c(c).revealed {
                        self.numb(l, c)
                    } else if !here {
                        self.wake_text(c)
                    }
                }
            }
        }
    }

    // ================= cartes et zones =================
    #[inline]
    pub fn c(&self, id: Id) -> &Card {
        &self.cards[id as usize]
    }
    #[inline]
    pub fn m(&mut self, id: Id) -> &mut Card {
        &mut self.cards[id as usize]
    }
    pub fn new_card(&mut self, d: u16, owner: usize) -> Id {
        self.cards.push(Card::new(d, owner));
        (self.cards.len() - 1) as Id
    }
    pub fn created(&mut self, d: u16, owner: usize) -> Id {
        let x = self.new_card(d, owner);
        self.m(x).created = true;
        x
    }
    /// Exemplaire neuf de la même carte (un Kang garde son texte).
    pub fn fresh_copy(&mut self, c: Id, owner: usize) -> Id {
        let x = *self.c(c);
        let y = self.created(x.d, owner);
        if x.d == k::KANG {
            self.m(y).t = x.t
        }
        y
    }
    /// Copie avec sa puissance et son coût actuels.
    pub fn copy_card(&mut self, c: Id, owner: usize) -> Id {
        let x = Card { owner: owner as u8, created: true, loc: -1, revealed: false, displaced: false, add: 0, neg: 0, quick: -9, surged: false, evil: 0, seq: 0, gift: false, fog: false, judged: false, shown: false, ..*self.c(c) }; // seq 0 : la copie, elle, n'a pas encore été jouée
        self.note();
        self.cards.push(x);
        let y = (self.cards.len() - 1) as Id;
        if self.trace.is_some() {
            // la copie garde l'histoire de l'original
            self.last.push((x.d, x.perm));
            let same: Vec<_> = self.ledger.iter().filter(|z| z.0 == c).map(|z| (y, z.1, z.2)).collect();
            self.ledger.extend(same)
        }
        self.wake_text(y);
        y
    }

    /// Zombie Galacti choisit 6 autres cartes de son deck au début de la partie.
    fn choose(&mut self, p: usize) {
        let own = (p * 12) as Id..(p * 12 + 12) as Id;
        if own.clone().any(|c| rules(self.c(c).d) & rule::CHOOSER != 0) {
            let mut pool: Vec<Id> = own.clone().filter(|&c| rules(self.c(c).d) & (rule::CHOOSER | rule::SKILL) == 0).collect();
            for c in own {
                self.m(c).chosen = false
            }
            let n = pool.len().min(6);
            self.rng.sample(&mut pool, n);
            for &c in &pool[..n] {
                self.m(c).chosen = true
            }
        }
    }
    /// Avant la partie : High Evolutionary donne un texte aux cartes qui n'en ont pas, Thanos Fractured Frontier prépare ses tirs.
    fn unlock(&mut self, p: usize) {
        let own = (p * 12) as Id..(p * 12 + 12) as Id;
        let all = own.clone().fold(0, |r, c| r | rules(self.c(c).d));
        self.loader[p] = all & rule::LOADER != 0;
        if all & rule::UNLOCKER != 0 {
            for c in own.clone() {
                if let (Some(t), true) = (crate::cards::evolved(self.c(c).d), self.c(c).t == self.c(c).d) {
                    self.m(c).t = t
                }
            }
        }
        self.evil[p] = 0;
        for c in own {
            if self.c(c).d == k::HULKLING && self.c(c).t == k::HULKLING {
                self.crown(c)
            }
            if self.c(c).d == k::SINISTERSIX {
                self.evil[p] = 6
            }
        }
    }
    /// Emperor Hulkling prend le texte d'une carte à 6 au hasard.
    fn crown(&mut self, c: Id) {
        self.m(c).t = self.rng.choice(&crate::cards::SIXES)
    }
    /// L'autre joueur sait combien de cartes EVIL restent dans la main de `o`, pas lesquelles.
    fn hide_evil(&mut self, o: usize, pool: &[Id]) {
        let n = pool.iter().filter(|&&c| self.c(c).evil == 1).count();
        for &c in pool {
            self.m(c).evil = 0
        }
        self.mark_evil(o, pool, n)
    }
    fn mark_evil(&mut self, o: usize, pool: &[Id], n: usize) {
        let v: Vec<Id> = self.hand[o].iter().copied()
            .filter(|&c| pool.contains(&c) && !self.c(c).created && !self.c(c).skill() && self.c(c).d != k::SINISTERSIX).take(n).collect();
        for c in v {
            self.m(c).evil = 1
        }
    }
    pub fn can_draw(&self, p: usize) -> bool {
        self.hand[p].len() < MAX_HAND && !self.hand[p].iter().any(|&c| self.c(c).has(rule::NO_DRAW))
    }
    pub fn draw(&mut self, p: usize) {
        if let (true, Some(c), true) = (self.redraw[p], self.drawn_last[p], self.can_draw(p)) {
            // Time Theater
            self.redraw[p] = false;
            let y = self.copy_card(c, p);
            return self.to_hand(y);
        }
        if self.deck[p].is_empty() || !self.can_draw(p) {
            return;
        }
        let mut i = self.deck[p].len() - 1;
        if self.turn < 2 {
            while i > 0 && rules(self.c(self.deck[p][i]).d) & rule::DRAW_TURN_2 != 0 {
                i -= 1
            }
        }
        self.draw_at(p, i)
    }
    /// Pioche la carte n° i du deck.
    pub fn draw_at(&mut self, p: usize, i: usize) {
        if self.can_draw(p) {
            let c = self.deck[p].remove(i);
            self.hand[p].push(c);
            self.drawn(c);
            self.dirty = true;
        }
    }

    /// Quickdraw : actif le tour où la carte est piochée, ou le suivant si les cartes sont en train de se révéler.
    pub fn drawn(&mut self, c: Id) {
        self.m(c).fog = false;
        self.m(c).quick = self.turn + (self.resolving || self.turn == 0) as i32;
        self.drawn_last[self.c(c).p()] = Some(c);
        let x = *self.c(c);
        if let (k::COPYCAT, Some(&o)) = (x.t, self.deck[1 - x.p()].first()) {
            self.m(c).t = self.c(o).t // la dernière carte du deck adverse
        }
        if self.evil[x.p()] > 0 && !x.created && !x.skill() && x.d != k::SINISTERSIX {
            self.m(c).evil = 1;
            self.evil[x.p()] -= 1
        }
        if self.turn > 0 && !x.skill() && x.perm >= 6 {
            for &a in self.allies(x.p()).iter() {
                if self.c(a).t == k::SHADOWDD && !self.c(a).silenced {
                    self.under(By::Card(a), |g| g.buff(a, 2))
                }
            }
        }
        if self.turn > 0 && !x.skill() {
            for &a in self.allies(x.p()).iter() {
                if self.c(a).t == k::JUBILEESS && !self.c(a).silenced {
                    let v = self.power(a);
                    self.under(By::Card(a), |g| g.gain(c, v))
                }
            }
        }
        if self.turn > 0 {
            for &a in self.allies(x.p()).iter() {
                let y = self.c(a);
                if y.t == k::NAMORITA && !y.silenced && self.board[y.l()][y.p()].len() == 1 {
                    self.m(c).cost_mod -= 1
                }
            }
        }
        if self.c(c).t == k::PUNISHERWM {
            // marque un de tes lieux vides : n = lieu + 1
            let ls: List<3> = (0..3).filter(|&l| self.turn == 0 || self.board[l][x.p()].is_empty()).map(|l| l as u16).collect();
            self.m(c).n = if ls.is_empty() { 0 } else { self.rng.choice(&ls) + 1 }
        }
        self.next_spell(c, true)
    }
    /// Nico Minoru change de sort au hasard ; aucun ne revient avant que les 7 soient passés. `fresh` : seulement si elle n'en a pas.
    pub fn next_spell(&mut self, c: Id, fresh: bool) {
        let x = *self.c(c);
        if x.t != k::NICOMINORU || x.silenced || (fresh && x.spell > 0) {
            return;
        }
        let mut past = x.past;
        if (1..8).all(|s| past >> s & 1 == 1) {
            past = 1 << x.spell
        }
        let left: List<7> = (1..8).filter(|s| past >> s & 1 == 0).collect();
        let s = self.rng.choice(&left) as u8;
        (self.m(c).spell, self.m(c).past) = (s, past | 1 << s)
    }
    pub fn surge(&mut self, p: usize) {
        if let Some(&t) = self.deck[p].last() {
            let x = self.m(t);
            (x.cost_mod, x.surged) = (x.cost_mod - 1, true);
            self.under(By::Text(k::SURGE), |g| g.gain(t, 1))
        }
    }
    pub fn take_text(&mut self, c: Id, t: u16) {
        self.m(c).t = t;
        self.draw_trio(c);
        if self.trace.is_some() {
            self.say(format!("{} copie le texte de {}", self.name(c), DEFS[t as usize].name))
        }
    }
    /// Prend le texte de `x` et joue sa Révélation. Profondeur limitée : des copies peuvent se copier entre elles.
    pub fn run_text(&mut self, c: Id, x: Card) {
        let t = x.t;
        (self.m(c).spell, self.m(c).past) = (x.spell, x.past);
        self.take_text(c, t);
        self.dirty = true;
        if DEFS[t as usize].on_reveal && self.nest < 6 {
            self.nest += 1;
            self.under(By::Card(c), |g| g.on_reveal(c));
            self.nest -= 1
        }
    }

    /// Limite les Révélations imbriquées. Faux si on est déjà trop profond.
    pub fn nest(&mut self) -> bool {
        let ok = self.nest < 6;
        self.nest += ok as u8;
        ok
    }
    pub fn unnest(&mut self) {
        self.nest -= 1
    }
    /// Red Onslaught tire ses 3 textes quand il arrive en jeu.
    fn draw_trio(&mut self, c: Id) {
        if self.c(c).t == k::REDONSLAUGHT && self.c(c).trio[0] == 0 {
            let mut v = crate::cards::ONGOINGS.clone();
            self.rng.sample(&mut v, 3);
            self.m(c).trio = [v[0], v[1], v[2]];
            self.dirty = true;
            if self.trace.is_some() {
                self.say(format!("{} a les textes de {}, {} et {}", self.name(c), DEFS[v[0] as usize].name, DEFS[v[1] as usize].name, DEFS[v[2] as usize].name))
            }
        }
    }
    fn undiscard(&mut self, c: Id) {
        let p = self.c(c).p();
        if let Some(i) = self.discarded[p].iter().position(|&x| x == c) {
            self.discarded[p].remove(i);
        }
    }

    /// Ajoute une carte qui ne vient pas de ton deck. Perdue si la main est pleine.
    pub fn to_hand(&mut self, c: Id) {
        self.undiscard(c);
        let p = self.c(c).p();
        if self.hand[p].len() >= MAX_HAND {
            return;
        }
        let x = self.m(c);
        x.gift |= x.created && x.seq == 0;
        x.fog = false;
        (x.loc, x.revealed, x.moved, x.displaced, x.used, x.roam) = (-1, false, false, false, false, 0);
        self.hand[p].push(c);
        self.next_spell(c, true);
        self.dirty = true;
        for &a in self.allies(p).iter() {
            if self.c(a).t == k::COLLECTOR && !self.c(a).silenced {
                self.under(By::Card(a), |g| g.buff(a, 1))
            }
        }
    }
    /// Reprend en main une carte en jeu. Elle reste là si la main est pleine.
    pub fn bounce(&mut self, c: Id) -> bool {
        let p = self.c(c).p();
        if self.hand[p].len() >= MAX_HAND {
            return false;
        }
        self.remove(c);
        self.to_hand(c);
        if self.trace.is_some() {
            self.say(format!("{} revient dans la main", self.name(c)))
        }
        if self.c(c).t == k::KITTYPRYDE && !self.c(c).silenced {
            self.under(By::Card(c), |g| g.gain(c, 1))
        }
        if self.c(c).t == k::BOOMERANG && !self.c(c).silenced {
            for _ in 0..4 {
                let v: Vec<Id> = self.hand[1 - p].iter().copied().filter(|&t| !self.c(t).skill()).collect();
                if !v.is_empty() {
                    let t = self.rng.choice(&v);
                    self.steal(c, &[t], 1)
                }
            }
        }
        true
    }
    pub fn create_in_hand(&mut self, d: u16, p: usize) {
        let c = self.created(d, p);
        self.to_hand(c)
    }
    pub fn shuffle_in(&mut self, d: u16, p: usize, n: usize) {
        for _ in 0..n {
            let c = self.created(d, p);
            let i = self.rng.below(self.deck[p].len() + 1);
            self.deck[p].insert(i, c);
        }
        self.dirty = true // Darkhawk compte les cartes du deck
    }

    /// Places libres, en réservant celles des déplacements prévus.
    pub fn free(&self, l: usize, p: usize) -> i32 {
        let moving = self.staged[p].iter().filter(|x| x.1 == Plan::Move(l as u8)).count();
        if self.gone(l) { 0 } else { (self.cap(l) + self.leaving(l, p).len()) as i32 - self.board[l][p].len() as i32 - moving as i32 }
    }
    /// Rang, sur le lieu, des cartes dont le départ est prévu ce tour.
    pub fn leaving(&self, l: usize, p: usize) -> List<8> {
        self.board[l][p].iter().enumerate()
            .filter(|x| self.staged[p].iter().any(|y| y.0 == *x.1 && matches!(y.1, Plan::Move(_)))).map(|x| x.0 as u16).collect()
    }
    /// L'autre joueur sait maintenant que cette carte est dans la main.
    pub fn expose(&mut self, c: Id) {
        let x = self.m(c);
        (x.seen, x.shown) = (true, true)
    }
    /// Le héraut de Galactus First Steps, tant que ce Galactus est en main ou en jeu.
    pub fn heralds(&self, c: Id) -> bool {
        (0..2).any(|p| self.hand[p].iter().chain(self.allies(p).iter()).any(|&o| self.c(o).t == k::GALACTUSFS && self.c(o).n == c + 1))
    }
    /// Carte retirée de la partie, montrée aux deux joueurs.
    pub fn banish(&mut self, c: Id) {
        self.m(c).seen = true;
        if self.trace.is_some() {
            let x = *self.c(c);
            self.say(format!("{} est bannie {}", self.name(c), WHO_DECK[self.cast as usize][x.p()]));
            self.lost[x.p()].push((x.d, true))
        }
    }
    /// Lieu détruit par Galactus : plus de cartes, plus de puissance.
    pub fn gone(&self, l: usize) -> bool {
        self.loc_is(l, loc::DESTROYED)
    }
    /// Les cartes y sont détruites, avec leurs effets ; celles qui sont indestructibles disparaissent sans effet.
    pub fn destroy_others(&mut self, l: usize) {
        let ls: Vec<usize> = (0..3).filter(|&x| x != l && !self.gone(x)).collect();
        for &x in &ls {
            if self.trace.is_some() {
                self.say(if self.open[x] { format!("@{}@ est détruit", self.locs[x]) } else { format!("Le lieu {} est détruit", x + 1) })
            }
            (self.locs[x], self.open[x], self.loc_mark[x], self.loc_used[x]) = (loc::DESTROYED, true, self.turn, [0; 2])
        }
        self.dirty = true;
        let all: Vec<Id> = ls.iter().flat_map(|&x| self.board[x][0].iter().chain(self.board[x][1].iter()).copied().collect::<Vec<_>>()).collect();
        self.destroy(&all);
        for &x in &ls {
            for p in 0..2 {
                for &c in self.board[x][p].clone().iter() {
                    self.remove(c)
                }
            }
        }
    }
    pub fn can_add(&self, l: usize, p: usize) -> bool {
        self.board[l][p].len() < self.cap(l) && self.can_swap(l, p)
    }
    /// Une carte de p sur ce lieu peut laisser sa place à une autre.
    pub fn can_swap(&self, l: usize, p: usize) -> bool {
        self.board[l][p].len() <= self.cap(l) && !(self.at(l, loc::MINIATURIZED_LAB) && (3..=5).contains(&self.turn)) && !self.gone(l) && !self.has_rule(l, rule::LOCK) && !self.no_add()
    }
    /// Stardust : on ne pose une carte qu'en la jouant ou en la déplaçant.
    pub fn no_add(&self) -> bool {
        (0..3).any(|k| self.has_rule(k, rule::NO_ADD))
    }
    /// Ajoute une carte déjà révélée, sans la « jouer » ni déclencher sa Révélation.
    pub fn place(&mut self, c: Id, l: usize) -> bool {
        let p = self.c(c).p();
        if !self.can_add(l, p) {
            return false;
        }
        self.undiscard(c);
        self.seq += 1;
        let seq = self.seq;
        let x = self.m(c);
        (x.loc, x.revealed, x.seq, x.seen) = (l as i8, true, seq, true);
        self.board[l][p].push(c);
        self.dirty = true;
        if self.trace.is_some() {
            self.say(format!("{} arrive sur @{}@ {}", self.name(c), self.locs[l], WHO_SIDE[self.cast as usize][p]))
        }
        self.draw_trio(c);
        self.numb(l, c);
        true
    }
    pub fn place_random(&mut self, c: Id) -> bool {
        let p = self.c(c).p();
        let ls: List<3> = (0..3).filter(|&l| self.can_add(l, p)).map(|l| l as u16).collect();
        !ls.is_empty() && {
            let l = self.rng.choice(&ls);
            self.place(c, l as usize)
        }
    }
    pub fn spawn(&mut self, d: u16, owner: usize, l: usize, perm: Option<i64>) {
        self.add_new(d, owner, l, perm);
    }
    /// Comme `spawn`, et renvoie la carte posée.
    pub fn add_new(&mut self, d: u16, owner: usize, l: usize, perm: Option<i64>) -> Option<Id> {
        self.can_add(l, owner).then(|| {
            let c = self.created(d, owner);
            if let Some(v) = perm {
                self.m(c).set_power(v, true)
            }
            self.place(c, l);
            c
        })
    }
    pub fn remove(&mut self, c: Id) {
        let (l, p) = (self.c(c).l(), self.c(c).p());
        self.board[l][p].remove_val(c);
        self.wake_text(c);
        (self.m(c).add, self.m(c).neg) = (0, 0);
        self.dirty = true;
    }

    // ================= requêtes =================
    pub fn on_board(&self, c: Id) -> bool {
        let x = self.c(c);
        x.loc >= 0 && self.board[x.l()][x.p()].contains(&c)
    }
    pub fn revealed(&self, l: usize, p: usize) -> List<SLOTS> {
        self.board[l][p].iter().copied().filter(|&c| self.c(c).revealed).collect()
    }
    pub fn here(&self, l: usize) -> List<8> {
        (0..2).flat_map(|p| self.board[l][p].iter().copied()).filter(|&c| self.c(c).revealed).collect()
    }
    pub fn allies(&self, p: usize) -> List<12> {
        (0..3).flat_map(|l| self.board[l][p].iter().copied()).filter(|&c| self.c(c).revealed).collect()
    }
    /// Toutes les cartes révélées, dans l'ordre d'arrivée en jeu.
    pub fn in_play(&self) -> List<24> {
        let mut v: List<24> = (0..2)
            .flat_map(|p| (0..3).flat_map(move |l| self.board[l][p].iter().copied()))
            .filter(|&c| self.c(c).revealed)
            .collect();
        v.sort_unstable_by_key(|&c| self.c(c).seq);
        v
    }
    pub fn others_here(&self, c: Id) -> List<SLOTS> {
        let x = self.c(c);
        self.board[x.l()][x.p()].iter().copied().filter(|&o| o != c && self.c(o).revealed).collect()
    }
    /// Cartes jouées ce tour, révélées ou non.
    pub fn played_cards(&self, p: usize) -> List<16> {
        self.staged[p].iter().filter(|x| x.1 == Plan::Play).map(|x| x.0).collect()
    }
    /// Pendant la planification, les cartes posées comptent encore : l'adversaire ne doit rien deviner.
    pub fn hand_size(&self, p: usize) -> i64 {
        (self.hand[p].len() + if self.resolving { 0 } else { self.played_cards(p).len() }) as i64
    }
    pub fn loc_is(&self, l: usize, key: u8) -> bool {
        self.open[l] && self.locs[l] == key
    }
    /// Lieu révélé, et pas mis en sommeil par Snowguard Hawk.
    pub fn live(&self, l: usize) -> bool {
        self.open[l] && self.mute < self.turn
    }
    pub fn front(&self, c: Id) -> bool {
        let x = self.c(c);
        x.loc >= 0 && self.board[x.l()][x.p()].iter().take(2).any(|&y| y == c)
    }
    fn shielded(&self, p: usize) -> bool {
        (0..3).any(|l| self.side_rule(l, rule::SHIELD_FRONT, p))
    }
    fn loc_mult(&self, l: usize) -> i64 {
        if self.live(l) { loc::ongoing_mult(self.locs[l]) } else { 1 }
    }
    /// Comme `Card::has`, mais Super-Skrull a aussi les règles continues d'en face, sauf les protections personnelles de Colossus.
    fn has(&self, c: Id, r: u64) -> bool {
        let x = self.c(c);
        if x.t != k::SUPERSKRULL {
            return x.has(r);
        }
        let r = r & !(rule::INDESTRUCTIBLE | rule::NO_REDUCE | rule::IMMOVABLE);
        !x.silenced && self.allies(1 - x.p()).iter().any(|&a| {
            let y = self.c(a);
            y.is_ongoing() && y.t != k::SUPERSKRULL && y.t != k::MOONSTONE && y.has(r)
        })
    }
    pub fn side_rule(&self, l: usize, r: u64, p: usize) -> bool {
        self.board[l][p].iter().any(|&c| {
            let x = self.c(c);
            self.has(c, r) && x.revealed && (!DEFS[x.t as usize].ongoing || self.loc_mult(l) > 0)
        })
    }
    pub fn has_rule(&self, l: usize, r: u64) -> bool {
        (self.live(l) && loc::rules(self.locs[l]) & r != 0) || self.side_rule(l, r, 0) || self.side_rule(l, r, 1)
    }
    /// Citadelle, puis les autres Onslaught d'ici : 1 -> 2 fois, 2 -> 6 (2 + 4, le premier double la copie mais pas
    /// l'inverse), 3 -> 18.
    fn ongoing_times(&self, c: Id) -> i64 {
        let x = self.c(c);
        let k = self.board[x.l()][x.p()].iter().filter(|&&o| o != c && self.c(o).revealed && self.has(o, rule::EXTRA_ONGOING)).count();
        self.loc_mult(x.l()) * if k > 0 { 2 * 3i64.pow(k as u32 - 1) } else { 1 }
    }

    pub fn cost(&mut self, c: Id) -> i64 {
        self.ensure();
        let x = *self.c(c);
        let mut v = x.base + x.cost_mod;
        if !x.silenced {
            v += self.cost_fn(c, &x);
        }
        for l in 0..3 {
            if self.live(l) {
                v += self.loc_cost_mod(self.locs[l], &x)
            }
        }
        if self.bargain_turn == self.turn && self.bargain[x.p()] == Some(c) {
            v -= 2 // Fractured Frontier
        }
        v = (v - (x.less as i32 == self.turn) as i64).max(0);
        if self.sandman == self.turn && v < 6 {
            v += 1
        }
        let p = x.p();
        if x.created && v < 6 {
            v = (v + self.tax[p]).min(6)
        }
        for i in 0..self.auras[p].len() {
            let t = self.aura_t[p][i];
            for _ in 0..self.aura_n[p][i] {
                v = self.cost_aura(t, &x, v)
            }
        }
        if v < x.base && x.has(rule::DOUBLE_UP) {
            v = (2 * v - x.base).max(0) // Superior Iron Man
        }
        if x.mordo && self.turn < 6 {
            v = 6
        }
        if self.wave >= self.turn {
            v = v.min(4)
        }
        if x.cheap as i32 == self.turn || (x.base == 1 && self.swan[p] >= self.turn) {
            v = 0
        }
        for q in 0..2 {
            if self.fixed[q] {
                v = if p == q { v.min(x.base) } else { v.max(x.base) } // Mobius M. Mobius a le dernier mot
            }
        }
        v
    }

    /// Recalcule les effets continus si quelque chose a changé.
    pub fn ensure(&mut self) {
        if !self.dirty {
            return;
        }
        self.dirty = false;
        self.side = [[0; 2]; 3];
        self.mult = [[1; 2]; 3];
        self.tax = [0; 2];
        self.auras = Default::default();
        self.aura_t = Default::default();
        self.shield = [self.shielded(0), self.shielded(1)];
        self.fixed = [0, 1].map(|p| (0..3).any(|l| self.side_rule(l, rule::FIXED_COSTS, p)));
        self.split = [0, 1].map(|p| (0..3).any(|l| self.side_rule(l, rule::SPLIT, p)));
        for l in 0..3 {
            for p in 0..2 {
                for c in self.board[l][p] .iter() {
                    (self.cards[*c as usize].add, self.cards[*c as usize].neg) = (0, 0)
                }
            }
        }
        for (l, p) in [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1)] {
            if self.shield[p] {
                self.heal(l, p)
            }
        }
        for l in 0..3 {
            if self.at(l, loc::HOSPICE) {
                self.twice(l)
            }
        }
        let mut late: [(Id, u16, i64); 160] = [(0, 0, 0); 160];
        let mut n_late = 0;
        let mut worst = [0i64; 2];
        for l in 0..3 {
            if self.live(l) {
                if self.probe.is_some() {
                    self.sense(By::Loc(l))
                }
                self.loc_ongoing(l)
            }
            for p in 0..2 {
                let b = self.board[l][p];
                for &c in b.iter() {
                    let x = *self.c(c);
                    if !x.revealed || !x.is_ongoing() {
                        continue;
                    }
                    if self.probe.is_some() {
                        self.sense(By::Card(c))
                    }
                    let n = self.ongoing_times(c);
                    let mut texts = List::<36>::default();
                    if x.t == k::MOONSTONE {
                        for &a in b.iter() {
                            let y = self.c(a);
                            if a != c && y.revealed && y.is_ongoing() && y.base <= 3 && y.t != k::MOONSTONE {
                                texts.push(y.t)
                            }
                        }
                    } else if x.t == k::SUPERSKRULL {
                        for &a in self.allies(1 - p).iter() {
                            let y = self.c(a);
                            if y.is_ongoing() && y.t == k::REDONSLAUGHT {
                                y.trio.iter().for_each(|&t| texts.push(t))
                            } else if y.is_ongoing() && y.t != k::SUPERSKRULL && y.t != k::MOONSTONE {
                                texts.push(y.t)
                            }
                        }
                    } else if x.t == k::REDONSLAUGHT {
                        x.trio.iter().for_each(|&t| texts.push(t))
                    } else {
                        texts.push(x.t)
                    }
                    for &t in texts.iter() {
                        if t == k::IRONMAN && n > 0 {
                            // un effet « double » répété n fois : x 2n
                            self.mult[l][p] = (self.mult[l][p] * 2 * n).min(1 << 16)
                        } else {
                            for _ in 0..n {
                                self.ongoing(c, t)
                            }
                        }
                        if t == k::GORGON {
                            self.tax[1 - p] += n
                        }
                        if matches!(t, k::CEREBRO | k::SCORPIONBND | k::LANCELOT | k::OMEGARED | k::AJAX | k::CAPTAINCARTER | k::JACKFLAG | k::DIAMONDBACK) {
                            // par joueur et par texte : le même effet s'additionne
                            if t == k::SCORPIONBND {
                                worst[p] = worst[p].max(n)
                            }
                            match late[..n_late].iter_mut().find(|y| y.1 == t && self.cards[y.0 as usize].owner == x.owner && (!matches!(t, k::OMEGARED | k::AJAX | k::CAPTAINCARTER | k::JACKFLAG | k::DIAMONDBACK) || y.0 == c)) {
                                Some(y) => y.2 += n,
                                None => {
                                    late[n_late] = (c, t, n);
                                    n_late += 1
                                }
                            }
                        } else if matches!(t, k::SERA | k::QUINJET | k::RAVONNA) && n > 0 {
                            match self.aura_t[p].iter().position(|&y| y == t) {
                                Some(i) => self.aura_n[p][i] = self.aura_n[p][i].saturating_add(n as u8),
                                None => {
                                    self.aura_n[p][self.auras[p].len()] = n as u8;
                                    self.auras[p].push(c);
                                    self.aura_t[p].push(t)
                                }
                            }
                        }
                    }
                }
            }
        }
        for &(c, t, n) in &late[..n_late] {
            if self.probe.is_some() {
                self.sense(By::Card(c))
            }
            if t == k::SCORPIONBND {
                // les Scorpion s'additionnent : x2 seul, x3 à deux, le tout fois n avec Onslaught (x4, x6)
                let p = self.c(c).p();
                if n > 0 {
                    self.worsen(1 - p, n + worst[p])
                }
                continue;
            }
            for _ in 0..n {
                self.ongoing_late(c, t)
            }
        }
        for l in 0..3 {
            if self.live(l) {
                if self.probe.is_some() {
                    self.sense(By::Loc(l))
                }
                self.loc_ongoing_late(l)
            }
        }
    }
    /// Bonus continu, depuis `ongoing` seulement.
    #[inline]
    pub fn acc(&mut self, c: Id, v: i64) {
        if v < 0 && (self.c(c).has(rule::NO_REDUCE) || (self.shield[self.c(c).p()] && self.front(c))) {
            return;
        }
        let v = if v > 0 && self.c(c).has(rule::DOUBLE_UP) { 2 * v } else { v };
        self.m(c).add += v;
        if self.probe.is_some() {
            let from = self.from(c);
            self.probe.as_mut().unwrap().cards.push((c, from, v))
        }
        self.m(c).neg += (-v).max(0);
        if self.hospice(c) {
            self.again_at_hospice(c, v, (-v).max(0))
        }
    }
    /// Luke Cage : tant qu'il agit, les pertes des cartes du premier rang, passées ou à venir, sont en pause.
    fn heal(&mut self, l: usize, p: usize) {
        let b = self.board[l][p];
        for &c in b.iter().take(2) {
            let x = *self.c(c);
            if x.revealed && !x.skill() && x.cut > 0 {
                self.m(c).add += x.cut;
                self.m(c).neg -= x.cut;
                if let Some(q) = self.probe.as_mut() {
                    q.cards.push((c, From::Card(k::LUKECAGE), x.cut))
                }
            }
        }
    }
    /// Au premier rang, sous la protection de Luke Cage.
    pub fn sheltered(&self, c: Id) -> bool {
        self.front(c) && self.shielded(self.c(c).p())
    }
    /// Hospice : tant qu'une carte y est, tout ce que sa puissance a gagné ou perdu compte double, même reçu avant d'y arriver.
    #[inline]
    pub fn hospice(&self, c: Id) -> bool {
        let x = self.c(c);
        x.loc >= 0 && x.revealed && self.at(x.l(), loc::HOSPICE)
    }
    fn twice(&mut self, l: usize) {
        for p in 0..2 {
            let b = self.board[l][p];
            for &c in b.iter() {
                let x = *self.c(c);
                let safe = self.shield[p] && self.front(c);
                let v = x.perm - x.root + if safe { x.cut } else { 0 };
                if x.revealed && !x.skill() && (v > 0 || v < 0 && !x.has(rule::NO_REDUCE) && !safe) {
                    self.again_at_hospice(c, v, if safe { 0 } else { x.cut })
                }
            }
        }
    }
    fn again_at_hospice(&mut self, c: Id, v: i64, lost: i64) {
        self.m(c).add += v;
        self.m(c).neg += lost;
        if let Some(x) = self.probe.as_mut() {
            x.cards.push((c, From::Loc(loc::HOSPICE), v))
        }
    }
    /// Total d'un camp avec le cache actuel (utilisable pendant `ensure`).
    pub fn raw_total(&self, l: usize, p: usize) -> i64 {
        let s: i64 = self.board[l][p].iter().map(|&c| self.c(c)).filter(|x| x.revealed).map(|x| x.perm + x.add).sum();
        (s + self.side[l][p]) * self.mult[l][p]
    }
    pub fn power(&mut self, c: Id) -> i64 {
        self.ensure();
        let x = self.c(c);
        x.perm + if x.loc >= 0 { x.add } else { 0 }
    }
    pub fn loc_power(&mut self, l: usize, p: usize) -> i64 {
        if self.gone(l) {
            return 0;
        }
        self.ensure();
        if self.split[p] {
            let n = (0..3).filter(|&s| !self.gone(s)).count() as i64;
            return (0..3).filter(|&s| !self.gone(s)).map(|s| self.raw_total(s, p)).sum::<i64>().div_euclid(n);
        }
        self.raw_total(l, p)
    }
    /// Avance de p sur le lieu (> 0 = il le gagne).
    pub fn margin(&mut self, l: usize, p: usize) -> i64 {
        let d = self.loc_power(l, p) - self.loc_power(l, 1 - p);
        if self.has_rule(l, rule::INVERTED) { -d } else { d }
    }
    /// 2 lieux sur 3, puis puissance totale, sinon None.
    pub fn leader(&mut self) -> Option<usize> {
        let (mut w, mut tot) = (0, 0);
        for l in 0..3 {
            if self.at(l, loc::CANCUN) {
                continue;
            }
            w += self.margin(l, 0).signum();
            tot += self.loc_power(l, 0) - self.loc_power(l, 1);
        }
        match if w != 0 { w } else { tot }.signum() {
            1 => Some(0),
            -1 => Some(1),
            _ => None,
        }
    }

    // ================= effets =================
    pub fn buff(&mut self, c: Id, v: i64) {
        if v < 0 && self.c(c).has(rule::NO_REDUCE) {
            return;
        }
        let old = self.c(c).perm;
        self.gain(c, v);
        let x = self.c(c);
        let v = x.perm - old;
        if self.trace.is_some() && x.revealed && x.loc >= 0 && v != 0 {
            let twice = if v < 0 && self.sheltered(c) { ", annulé tant que Luke Cage protège cette carte".into() } else if self.hospice(c) { format!(", doublé par @{}@", loc::HOSPICE) } else { String::new() };
            self.say(format!("{} : {v:+}{}{twice}", self.name(c), self.cause(c)))
        }
    }
    /// Change la puissance de base, où que soit la carte. Les sorts n'en ont pas.
    pub fn gain(&mut self, c: Id, v: i64) {
        let mut more = 0;
        if v > 0 {
            let x = self.c(c);
            more = 2 * x.has(rule::EMPOWERED) as i64;
            if x.revealed && self.on_board(c) {
                more += self.allies(x.p()).iter().filter(|&&a| self.c(a).t == k::VENUS && !self.c(a).silenced).count() as i64;
                if x.has(rule::DOUBLE_UP) {
                    more += v + more // Superior Iron Man
                }
            }
        }
        let x = self.m(c);
        if !x.skill() {
            x.perm = (x.perm + v + more).clamp(-CAP, CAP);
            x.cut += (-v).max(0);
            self.dirty = true;
            let x = *self.c(c);
            if v > 0 && x.t == k::CLEA && !x.silenced && (self.on_board(c) || self.hand[x.p()].contains(&c)) {
                self.create_in_hand(k::FLAMESFALTINE, x.p())
            }
            if v > 0 && x.t == k::SUBMARINER && !x.silenced && (self.on_board(c) || self.hand[x.p()].contains(&c)) {
                let pool: Vec<u16> = POOL.iter().copied().filter(|&d| DEFS[d as usize].cost == 1 && d != k::SUBMARINER && rules(d) & rule::SKILL == 0).collect();
                let d = self.rng.choice(&pool);
                let y = self.created(d, x.p());
                self.to_hand(y);
                if self.hand[x.p()].contains(&y) {
                    self.under(By::Card(c), |g| g.gain(y, v + more))
                }
            }
        }
    }
    /// Double la puissance de `c`, base et bonus déjà reçus.
    pub fn double(&mut self, c: Id) {
        let x = self.m(c);
        if !x.skill() {
            x.times = (x.times * 2).min(CAP)
        }
        let v = x.perm;
        self.buff(c, v)
    }
    /// Change la puissance de base : les bonus, les pertes et les doublements déjà reçus s'appliquent de nouveau.
    pub fn set_root(&mut self, c: Id, v: i64) {
        let x = self.m(c);
        x.perm = (x.perm + x.times * (v - x.root)).clamp(-CAP, CAP);
        if x.times > 0 {
            x.root = v
        }
        self.dirty = true;
        if self.trace.is_some() {
            self.say(format!("{} : puissance de base à {v}{}", self.name(c), self.cause(c)))
        }
    }
    /// `c` vole `v` à chaque cible : il gagne ce qu'elles ont vraiment perdu.
    pub fn steal(&mut self, c: Id, targets: &[Id], v: i64) {
        let mut got = 0;
        for &t in targets {
            if self.sheltered(t) {
                continue;
            }
            let old = self.c(t).perm;
            self.buff(t, -v);
            got += old - self.c(t).perm
        }
        if got > 0 {
            if self.trace.is_some() {
                self.say(format!("{} vole {got}", self.name(c)))
            }
            self.thief(c);
            self.buff(c, got)
        }
    }
    pub fn thief(&mut self, c: Id) {
        if !self.c(c).stole {
            self.m(c).stole = true;
            self.thieves[self.c(c).p()] += 1
        }
    }
    /// `x` vient de fusionner dans `c`, qui a déjà gagné sa puissance.
    pub fn merged(&mut self, c: Id, x: Id) {
        for y in [c, x] {
            if self.c(y).t == k::PENIPARKER && !self.c(y).silenced {
                self.next_energy[self.c(y).p()] += 1
            }
        }
        let y = *self.c(c);
        if y.t == k::STRANGESUPREME && !y.silenced {
            self.under(By::Card(c), |g| g.buff(c, 2))
        }
        if y.t == k::MANSPIDER && !y.silenced {
            self.under(By::Card(c), |g| g.double(c))
        }
    }
    /// Échange une carte en jeu contre un personnage au hasard du deck, qui fait sa Révélation (Lockjaw, Apocalypse).
    pub fn swap_deck(&mut self, c: Id, by: &str, least: i64) {
        let (p, l) = (self.c(c).p(), self.c(c).l());
        let pool: Vec<Id> = self.deck[p].iter().copied().filter(|&t| !self.c(t).skill() && self.c(t).base >= least).collect();
        // Professor X et Stardust : rien n'entre
        if !pool.is_empty() && self.can_swap(l, p) {
            let t = self.rng.choice(&pool);
            self.deck[p].retain(|&y| y != t);
            if self.trace.is_some() {
                self.say(format!("{by} échange {} contre {}", self.name(c), self.name(t)))
            }
            self.remove(c);
            let y = self.m(c);
            (y.loc, y.revealed, y.shown) = (-1, false, false);
            let i = self.rng.below(self.deck[p].len() + 1);
            self.deck[p].insert(i, c);
            self.place(t, l);
            self.trigger_reveal(t)
        }
    }
    /// Sinister Six : les 6 personnages EVIL sont joués, elle les absorbe et arrive sur le lieu du dernier.
    fn muster(&mut self, p: usize, l: usize) {
        let Some(six) = ((p * 12) as Id..(p * 12 + 12) as Id).find(|&c| self.c(c).d == k::SINISTERSIX) else { return };
        let s = *self.c(six);
        let up = self.on_board(six);
        if s.silenced || s.p() != p || !(up || self.hand[p].contains(&six) || self.deck[p].contains(&six)) {
            return;
        }
        let band: Vec<Id> = self.allies(p).iter().copied().filter(|&c| c != six && self.c(c).evil == 2).collect(); // Morph peut être devenu Sinister Six
        if self.board[l][p].iter().filter(|&x| !band.contains(x) && *x != six).count() >= SLOTS || self.gone(l) || self.has_rule(l, rule::LOCK) || self.no_add() {
            return;
        }
        if let Some(i) = self.hand[p].iter().position(|&x| x == six) {
            self.hand[p].remove(i);
        }
        self.deck[p].retain(|&x| x != six);
        for &c in &band {
            self.remove(c)
        }
        if up {
            self.remove(six)
        }
        self.m(six).loc = -1;
        self.place(six, l);
        let mut v = 0;
        for &c in &band {
            v += self.c(c).perm;
            self.absorb(six, c)
        }
        self.under(By::Card(six), |g| g.buff(six, v));
        for &c in &band {
            self.merged(six, c)
        }
    }
    pub fn transform(&mut self, c: Id, d: u16) {
        if self.trace.is_some() {
            self.say(format!("{} devient {}", self.name(c), DEFS[d as usize].name))
        }
        let (cost, power) = (DEFS[d as usize].cost, DEFS[d as usize].power);
        let x = self.m(c);
        (x.d, x.t, x.base, x.cost_mod, x.silenced, x.numbed) = (d, d, cost, 0, false, false);
        x.set_power(power, true);
        self.dirty = true;
        if self.c(c).revealed && self.on_board(c) {
            self.numb(self.c(c).l(), c)
        }
    }

    /// Destruction simultanée, puis déclencheurs dans l'ordre. Renvoie les cartes détruites.
    pub fn destroy(&mut self, targets: &[Id]) -> List<24> {
        let mut hit = List::<24>::default();
        let mut pw = [0i64; 24];
        let mut was = [(0, 0); 24]; // lieu et camp
        for &c in targets {
            if self.on_board(c) && !self.c(c).has(rule::INDESTRUCTIBLE) && !self.guarded(c)
                && !(matches!(self.c(c).base, 1 | 6) && (0..3).any(|l| self.side_rule(l, rule::GUARD_ENDS, self.c(c).p())))
                && !self.has_rule(self.c(c).l(), rule::PROTECT | rule::LOCK) {
                pw[hit.len()] = self.power(c);
                was[hit.len()] = (self.c(c).l(), self.c(c).p());
                hit.push(c)
            }
        }
        let mut dull = List::<24>::default();
        for (i, &c) in hit.iter().enumerate() {
            if self.trace.is_some() {
                self.say(format!("{} est détruit{}", self.name(c), self.cause(c)))
            }
            if self.c(c).silenced {
                dull.push(c) // sans capacité au moment d'être détruite (Deep Space)
            }
            self.remove(c);
            self.m(c).died = self.turn as i8;
            let q = self.c(c).p();
            self.lost_at[q] |= 1 << self.c(c).l();
            self.own_lost[q] += 1;
            self.destroyed_count += 1;
            self.destroyed_power = (self.destroyed_power + pw[i]).clamp(-CAP, CAP);
        }
        for &c in hit.iter() {
            if self.c(c).revealed && !self.c(c).silenced && !dull.contains(&c) {
                self.under(By::Card(c), |g| g.on_destroy(c))
            }
            let x = *self.c(c);
            if DEFS[x.t as usize].on_reveal && x.revealed && !x.silenced && !dull.contains(&c) {
                for &o in self.allies(x.p()).iter() {
                    if o != c && self.c(o).t == k::FIREHAIR && !self.c(o).silenced {
                        self.echo(o, x)
                    }
                }
            }
        }
        for &c in hit.iter() {
            let p = self.c(c).p();
            if !self.on_board(c) && !self.hand[p].contains(&c) {
                self.grave[p].push(c)
            }
        }
        for (i, &c) in hit.iter().enumerate() {
            let (l, p) = was[i];
            for &a in self.allies(p).iter() {
                if a != c && self.c(a).t == k::ZOMBIEVENOM && !self.c(a).silenced {
                    {
                        let at = self.c(a).l();
                        self.horde(p, 3, at)
                    };
                } else if a != c && self.c(a).t == k::WEAPONX && !self.c(a).silenced {
                    self.m(a).n += 1;
                    let v = 1 + (self.c(a).n as i64 - 1) / 3;
                    self.under(By::Card(a), |g| g.buff(a, v))
                }
            }
            let angel = self.hand[p].iter().chain(self.deck[p].iter()).copied().find(|&a| self.c(a).t == k::ANGEL && !self.c(a).silenced);
            if let Some(a) = angel.filter(|_| self.can_add(l, p)) {
                // Angel la remplace, sans être jouée
                if self.hand[p].contains(&a) { self.hand[p].remove_val(a) } else { self.deck[p].retain(|&x| x != a) }
                self.place(a, l);
            }
        }
        hit
    }

    /// Soul Stone : Thanos ne peut être ni défaussé ni détruit.
    fn guarded(&self, c: Id) -> bool {
        let x = self.c(c);
        x.d == k::THANOS && (0..3).any(|l| self.side_rule(l, rule::GUARD_THANOS, x.p()))
    }
    /// Firehair utilise la Révélation de `x`, puis retrouve son texte. Cosmo bloque, Wong répète.
    fn echo(&mut self, c: Id, x: Card) {
        let t = x.t;
        if self.nest < 6 && self.on_board(c) && !self.has_rule(self.c(c).l(), rule::NO_REVEAL) {
            let n = self.repeats(self.c(c));
            let old = self.c(c).t;
            (self.m(c).t, self.m(c).spell, self.m(c).past) = (t, x.spell, x.past);
            self.dirty = true;
            self.nest += 1;
            if self.trace.is_some() {
                self.say(format!("{} utilise la Révélation de {}", self.name(c), DEFS[t as usize].name))
            }
            for _ in 0..n {
                if self.fuel <= 0 || !self.on_board(c) || self.c(c).t != t {
                    break;
                }
                self.fuel -= 1;
                self.under(By::Card(c), |g| g.on_reveal(c))
            }
            self.nest -= 1;
            if self.c(c).t == t {
                self.m(c).t = old
            }
            self.dirty = true
        }
    }
    /// La carte `t` disparaît dans `c` : ce n'est pas une destruction, et tout le monde la voit.
    pub fn absorb(&mut self, c: Id, t: Id) {
        self.m(t).seen = true;
        if self.trace.is_some() {
            let x = *self.c(t);
            self.say(format!("{} absorbe {}", self.name(c), self.name(t)));
            self.absorbed.push((c, x.d, x.perm))
        }
    }

    /// Défausse simultanée, puis déclencheurs.
    pub fn discard(&mut self, p: usize, cards: &[Id]) {
        let kept = self.anywhere_at(loc::TOKYO);
        let cards: &Vec<Id> = &cards.iter().copied().filter(|&c| !kept && !self.guarded(c)).collect();
        for &c in cards {
            self.hand[p].remove_val(c);
            self.discarded[p].push(c);
            self.discard_count[p] += 1;
            self.m(c).seen = true;
            if self.trace.is_some() {
                self.say(format!("{} : {} est défaussé{}", WHO[self.cast as usize][p], self.name(c), self.cause(c)))
            }
        }
        if !cards.is_empty() && self.disc_mark[p] != self.turn {
            self.disc_mark[p] = self.turn;
            self.disc_turns[p] += 1
        }
        self.dirty = true;
        for &c in cards {
            if !self.c(c).silenced {
                self.under(By::Card(c), |g| g.on_discard(c))
            }
            for &o in self.allies(p).iter() {
                if o != c && self.c(o).t == k::MIEK && !self.c(o).silenced {
                    self.m(o).mark = self.turn as i8;
                    self.under(By::Card(o), |g| g.buff(o, 1))
                }
                if self.c(o).t == k::BLACKKNIGHT && !self.c(o).silenced && !self.c(o).used {
                    self.m(o).used = true;
                    let (y, v) = (self.created(k::EBONYBLADE, p), self.c(c).perm);
                    self.m(y).set_power(v, true);
                    self.to_hand(y)
                }
            }
        }
    }

    pub fn shift(&mut self, c: Id, l: usize, quiet: bool) -> bool {
        let x = *self.c(c);
        if !self.on_board(c) || l == x.l() || self.gone(l) || self.board[l][x.p()].len() >= self.cap(l) || x.has(rule::IMMOVABLE) || self.at(x.l(), loc::ISLAND_PRISON) || self.side_rule(x.l(), rule::PIN, 1 - x.p()) {
            return false; // absente : son propre effet a pu la faire partir (Zombie Captain Marvel)
        }
        self.remove(c);
        self.m(c).loc = l as i8;
        self.board[l][x.p()].push(c);
        if quiet {
            return true;
        }
        if self.trace.is_some() {
            self.say(format!("{} se déplace vers @{}@", if x.revealed || x.owner == 0 { self.name(c) } else { "Une carte cachée" }, self.locs[l]))
        }
        self.moved_turn = self.turn;
        self.m(c).went = self.turn as i8;
        self.moved_count[x.p()] += 1;
        self.last_moved[x.p()] = Some((c, x.loc as u8));
        if self.resolving && self.sling[x.p()] == (self.turn, x.loc as i32) {
            self.sling[x.p()] = (0, 0); // Web Sling : la première qui part d'ici
            self.under(By::Text(k::WEBSLING), |g| g.buff(c, 1))
        }
        if x.revealed {
            self.numb(l, c);
            if !self.c(c).silenced {
                self.under(By::Card(c), |g| g.on_move(c, x.l()))
            }
            for p in 0..2 {
                for &o in self.revealed(l, p).iter() {
                    if o != c && self.c(o).t == k::KRAVEN && !self.c(o).silenced {
                        self.under(By::Card(o), |g| g.buff(o, 2))
                    }
                    if o != c && self.c(o).t == k::KINGPIN && !self.c(o).silenced && self.c(o).owner != self.c(c).owner {
                        self.under(By::Card(o), |g| g.buff(c, -2))
                    }
                }
            }
            for &o in self.in_play().iter() {
                if o != c && !self.c(o).silenced && self.on_board(o) && self.on_board(c) {
                    self.under(By::Card(o), |g| g.on_any_move(o, c))
                }
            }
        }
        if self.c(c).loc == l as i8 && self.live(l) && self.on_board(c) {
            self.under(By::Loc(l), |g| g.loc_arrival(l, c))
        }
        true
    }
    pub fn move_to(&mut self, c: Id, l: usize) -> bool {
        self.shift(c, l, false)
    }
    /// Carte « déplaçable ».
    pub fn mobile(&self, c: Id) -> bool {
        self.c(c).has(rule::MOVE_ONCE | rule::MOVE_ALWAYS | rule::MOVE_TWICE)
    }
    /// Énergie bonus de p, en début de tour : tout ce qui dépasse le numéro du tour.
    pub fn bonus(&self, p: usize) -> i64 {
        (self.energy[p] - self.turn as i64).max(0)
    }
    /// Rama-Tut utilise la Révélation du texte `t`, puis retrouve le sien.
    pub fn borrow(&mut self, c: Id, t: u16) {
        if self.fuel > 0 && self.on_board(c) && self.nest < 6 {
            let old = self.c(c).t;
            self.m(c).t = t;
            self.fuel -= 1;
            self.nest += 1;
            self.dirty = true;
            if self.trace.is_some() {
                self.say(format!("{} utilise la Révélation de {}", self.name(c), DEFS[t as usize].name))
            }
            self.under(By::Card(c), |g| g.on_reveal(c));
            self.nest -= 1;
            if self.c(c).t == t {
                self.m(c).t = old
            }
            self.dirty = true
        }
    }
    pub fn move_random(&mut self, c: Id) -> bool {
        let x = *self.c(c);
        let ls: List<3> = (0..3).filter(|&l| l != x.l() && !self.gone(l) && self.board[l][x.p()].len() < self.cap(l)).map(|l| l as u16).collect();
        self.any(&ls).is_some_and(|l| self.move_to(c, l as usize))
    }
    pub fn switch_side(&mut self, c: Id) -> bool {
        let (l, o) = (self.c(c).l(), 1 - self.c(c).p());
        let free = self.board[l][o].len() < self.cap(l);
        if free {
            self.remove(c);
            self.m(c).owner = o as u8;
            self.board[l][o].push(c);
            if self.c(c).revealed {
                self.numb(l, c)
            }
            if self.trace.is_some() {
                self.say(format!("{} change de camp", self.name(c)))
            }
        }
        free
    }

    pub fn set_location(&mut self, l: usize, key: u8) {
        (self.locs[l], self.open[l], self.loc_mark[l], self.loc_used[l]) = (key, true, self.turn, [0; 2]);
        self.dirty = true;
        if self.trace.is_some() {
            self.say(format!("Lieu révélé : @{key}@"))
        }
        self.numb_all();
        if self.live(l) {
            self.under(By::Loc(l), |g| g.loc_open(l))
        }
    }
    pub fn random_location(&mut self, l: usize) {
        let pool: Vec<u8> = DRAFT.iter().copied().filter(|x| !self.locs.contains(x)).collect();
        let key = self.pick_loc(&pool);
        self.set_location(l, key)
    }

    pub fn trigger_reveal(&mut self, c: Id) {
        self.trigger(c);
        if self.c(c).skill() && self.on_board(c) {
            self.dispel(c) // après son effet, avant ce qui réagit aux cartes jouées
        }
    }
    /// Un sort est banni une fois lancé.
    pub fn dispel(&mut self, c: Id) {
        self.remove(c);
        if self.trace.is_some() {
            let x = *self.c(c);
            self.lost[x.p()].push((x.d, true))
        }
    }
    /// Wong, ses copies et Kamar-Taj s'additionnent : 1 -> 2 fois, 2 -> 4, 3 -> 6.
    fn repeats(&self, x: &Card) -> i64 {
        let mut n = (self.live(x.l()) && loc::rules(self.locs[x.l()]) & rule::REPEAT_REVEAL != 0) as i64;
        for &w in self.board[x.l()][x.p()].iter() {
            if self.c(w).revealed && self.has(w, rule::REPEAT_REVEAL) {
                n += self.ongoing_times(w)
            }
        }
        if x.base == 1 {
            // Joaquin Torres
            for &w in self.board[x.l()][x.p()].iter() {
                if self.c(w).revealed && self.c(w).seq != x.seq && self.has(w, rule::REPEAT_ONES) {
                    n += self.ongoing_times(w)
                }
            }
        }
        (2 * n).max(1)
    }
    /// Le journal dit qui empêche la Révélation de `c` : Cosmo, une carte qui a son texte, ou le lieu.
    fn say_blocked(&mut self, c: Id, l: usize) {
        if self.trace.is_none() {
            return;
        }
        let by = self.here(l).iter().copied().find(|&o| self.has(o, rule::NO_REVEAL));
        let by = by.map_or_else(|| format!("@{}@", self.locs[l]), |o| self.name(o).to_string());
        self.say(format!("La Révélation de {} est bloquée par {by}", self.name(c)))
    }
    fn trigger(&mut self, c: Id) {
        let x = *self.c(c);
        if !DEFS[x.t as usize].on_reveal || x.silenced || !self.on_board(c) {
            return;
        }
        if self.has_rule(x.l(), rule::NO_REVEAL) {
            return self.say_blocked(c, x.l());
        }
        // le nombre est fixé ici
        for _ in 0..self.repeats(&x) {
            if self.fuel <= 0 || !self.on_board(c) || !DEFS[self.c(c).t as usize].on_reveal {
                return;
            }
            self.fuel -= 1;
            self.under(By::Card(c), |g| g.on_reveal(c))
        }
    }

    // ================= déroulement =================
    pub fn last_turn(&self) -> i32 {
        if self.turn <= 4 && (0..3).any(|l| self.loc_is(l, loc::TVA)) {
            4
        } else if self.turn <= 5 && (0..3).any(|l| self.loc_is(l, loc::SANDCASTLE)) {
            5
        } else if (0..3).any(|l| self.loc_is(l, loc::LIMBO)) {
            7
        } else {
            6
        }
    }

    pub fn start_turn(&mut self) {
        self.turn += 1;
        self.cubes <<= self.pending;
        self.pending = 0;
        for p in 0..2 {
            if self.turn == 3 && self.judge[p] {
                self.max_energy[p] += 1 // Arishem
            }
            self.energy[p] = (self.turn as i64 + self.max_energy[p] + self.next_energy[p]).max(0)
        }
        self.next_energy = [0; 2];
        self.passed = [false; 2];
        self.played_here = [[0; 2]; 3];
        self.fuel = MAX_REVEALS;
        self.dirty = true;
        // La priorité est fixée avant la révélation du lieu et la pioche.
        self.priority = match self.leader() {
            Some(p) => p,
            None => self.rng.below(2),
        };
        self.numb_all();
        for l in 0..3 {
            if self.live(l) {
                self.under(By::Loc(l), |g| g.loc_start_turn(l))
            }
        }
        let mut l = (self.turn - 1) as usize;
        if l < 3 && self.open[l] && self.open.iter().filter(|&&x| x).count() <= l {
            l = self.open.iter().position(|&x| !x).unwrap() // Quake a échangé un lieu révélé et un lieu caché
        }
        if l < 3 && !self.open[l] {
            self.set_location(l, self.locs[l])
        }
        for p in 0..2 {
            for c in self.hand[p].iter().chain(&self.deck[p]).copied().collect::<Vec<_>>() {
                self.next_spell(c, false)
            }
        }
        for p in 0..2 {
            if self.turn == 2 {
                let cards = &self.cards;
                self.deck[p].sort_by_key(|&c| rules(cards[c as usize].d) & rule::DRAW_TURN_2 != 0)
            }
            self.draw(p)
        }
        if (0..3).any(|l| self.at(l, loc::FRACTURED_FRONTIER) && self.loc_mark[l] == self.turn) {
            (self.bargain_turn, self.bargain) = (self.turn, [0, 1].map(|p| self.hand[p].last().copied()))
        }
        for &c in self.in_play().iter() {
            if !self.c(c).silenced {
                self.under(By::Card(c), |g| g.on_start_turn(c))
            }
        }
        self.dirty = true;
    }

    /// Avec l'aide d'une Madame Web du lieu (une carte par tour chacune).
    fn web_move(&self, c: Id) -> bool {
        let x = *self.c(c);
        let (p, row) = (x.p(), &self.board[x.l()][x.p()]);
        let webs = row.iter().filter(|&&y| y != c && self.c(y).revealed && self.has(y, rule::WEB)).count() + (self.sling[p] == (self.turn, x.loc as i32)) as usize;
        webs > 0 && webs > self.staged[p].iter().filter(|y| match y.1 {
            Plan::Move(l) => row.contains(&y.0) && !self.can_move_to(self.c(y.0), l as usize),
            _ => false,
        }).count()
    }
    fn can_move_to(&self, x: &Card, l: usize) -> bool {
        l != x.l()
            && (x.has(rule::MOVE_ALWAYS)
                || (x.has(rule::MOVE_ONCE) && !x.moved)
                || (x.has(rule::MOVE_TWICE) && x.n < 2)
                || (self.turn == 5 && self.at(x.l(), loc::JEAN_GREY_SCHOOL))
                || x.roam == -1 || x.roam as i32 == self.turn || self.loose == (self.turn, x.loc as i32)
                || (matches!(x.t, k::MIEK | k::THANOSFF) && !x.silenced && x.mark as i32 == self.turn - 1)
                || (x.d == k::CAPSSHIELD && self.allies(x.p()).iter().any(|&a| self.c(a).t == k::SAMWILSON && !self.c(a).silenced))
                || (self.live(l) && self.locs[l] == loc::NEW_YORK && self.turn == 6)
                || self.cloak == (self.turn, l as i32) || self.pull[x.p()] == (self.turn, l as i32))
    }

    /// War Machine : aucun interdit de lieu.
    fn anywhere(&self, p: usize) -> bool {
        (0..3).any(|l| self.side_rule(l, rule::PLAY_ANYWHERE, p))
    }
    /// Invisible Woman & Namor Doomsday au premier rang : l'adversaire ne joue que 2 cartes par tour.
    fn limited(&self, p: usize) -> bool {
        (0..3).any(|l| self.loc_mult(l) > 0 && self.board[l][1 - p].iter().take(2).any(|&c| self.c(c).revealed && self.has(c, rule::LIMIT_TWO)))
    }
    /// Widow's Kiss se détruit dès que son côté est plein.
    fn sweep(&mut self) {
        for l in 0..3 {
            for p in 0..2 {
                if self.board[l][p].len() >= SLOTS && self.board[l][p].iter().any(|&c| self.c(c).t == k::WIDOWSKISS) {
                    let r = self.revealed_all(l, p);
                    if r.len() >= SLOTS {
                        let v: Vec<Id> = r.into_iter().filter(|&c| self.c(c).t == k::WIDOWSKISS && !self.c(c).silenced).collect();
                        self.destroy(&v);
                    }
                }
            }
        }
        self.numb_all();
        self.fill()
    }
    pub fn revealed_all(&self, l: usize, p: usize) -> Vec<Id> {
        self.board[l][p].iter().copied().filter(|&c| self.c(c).revealed).collect()
    }

    pub fn can_play(&mut self, p: usize, c: Id, l: usize) -> bool {
        let x = *self.c(c);
        if self.free(l, p) <= 0 {
            return false;
        }
        if self.anywhere(p) {
            return true;
        }
        if !x.silenced && !self.card_can_play(&x, l) {
            return false;
        }
        if x.has(rule::FREE_ENTRY) || (x.d == k::THANOS && (0..3).any(|s| self.side_rule(s, rule::THANOS_FREE, p))) {
            return true;
        }
        // tout doit être joué sur ce lieu
        if (0..3).any(|s| s != l && ((self.at(s, loc::AVENGERS_COMPOUND) && self.turn == 5) || (self.at(s, loc::PET_MANSION) && self.loc_mark[s] == self.turn))) {
            return false;
        }
        let cost = self.cost(c);
        if self.live(l) && !self.loc_can_play(self.locs[l], cost, l, p, x.perm) {
            return false;
        }
        !(self.has_rule(l, rule::LOCK) || self.side_rule(l, rule::NO_OWN_PLAY, p) || (cost >= 4 && self.has_rule(l, rule::NO_BIG)))
    }

    pub fn may_flee(&self) -> bool {
        !(self.turn > 5 && self.anywhere_at(loc::MOUNT_VESUVIUS))
    }
    pub fn legal(&mut self, p: usize, snap: bool) -> [bool; N_ACTIONS] {
        if !self.done && !self.passed[p] && self.anywhere_at(loc::EGO) {
            // Ego joue à la place des joueurs
            let mut out = [false; N_ACTIONS];
            (out[END_TURN], out[SNAP], out[RETREAT]) = (true, snap && !self.snapped[p], snap && self.may_flee());
            return out;
        }
        self.options(p, snap)
    }
    /// Ego pose des cartes au hasard tant qu'il en reste une jouable.
    fn ego(&mut self, p: usize) {
        while self.anywhere_at(loc::EGO) {
            let m = self.options(p, false);
            let plays: Vec<usize> = (0..END_TURN).filter(|&a| m[a]).collect();
            if plays.is_empty() {
                break;
            }
            let a = self.rng.choice(&plays);
            self.play(p, a)
        }
    }
    fn options(&mut self, p: usize, snap: bool) -> [bool; N_ACTIONS] {
        let mut out = [false; N_ACTIONS];
        if self.done || self.passed[p] {
            return out;
        }
        let first = self.played_cards(p).is_empty();
        let single = !self.anywhere(p) && ((!first && (0..3).any(|l| self.side_rule(l, rule::ONE_CARD, p))) // Electro
            || (!first && (0..3).any(|l| self.at(l, loc::PARKER_INDUSTRIES) && self.loc_mark[l] == self.turn))
            || (self.played_cards(p).len() >= 2 && self.limited(p)));
        let here = [0, 1, 2].map(|l| first && self.has_rule(l, rule::FIRST_HERE) && !self.anywhere(p)); // Jean Grey
        for i in 0..if single { 0 } else { self.hand[p].len() } {
            let c = self.hand[p][i];
            if self.c(c).ban as i32 != self.turn && self.cost(c) <= self.energy[p] {
                let ok = [0, 1, 2].map(|l| self.can_play(p, c, l));
                let only = (0..3).any(|l| ok[l] && here[l]);
                for l in 0..3 {
                    out[i * 3 + l] = ok[l] && (here[l] || !only)
                }
            }
        }
        out[END_TURN] = true;
        out[SNAP] = snap && !self.snapped[p];
        out[RETREAT] = snap && self.may_flee();
        let free = [self.free(0, p), self.free(1, p), self.free(2, p)];
        for s in 0..3 {
            for (i, &c) in self.board[s][p].iter().enumerate() {
                let x = self.c(c);
                if !x.revealed {
                    continue;
                }
                if !x.has(rule::IMMOVABLE) && !self.at(s, loc::ISLAND_PRISON) && !self.side_rule(s, rule::PIN, 1 - p) && !self.staged[p].iter().any(|y| y.0 == c && matches!(y.1, Plan::Move(_))) {
                    let web = self.web_move(c);
                    for l in 0..3 {
                        out[MOVE0 + (s * 4 + i) * 3 + l] = free[l] > 0 && (self.can_move_to(x, l) || (web && l != s))
                    }
                }
                out[ACTIVATE0 + s * 4 + i] = DEFS[x.t as usize].activate && !x.silenced && !x.used
                    && !self.staged[p].contains(&(c, Plan::Activate));
            }
        }
        out
    }

    /// Chacun planifie de son côté ; tout se résout quand les deux ont fini. L'action doit être légale.
    pub fn act(&mut self, p: usize, a: usize) {
        match a {
            END_TURN => {
                self.ego(p);
                self.passed[p] = true;
                if self.passed[1 - p] {
                    self.resolve();
                    self.advance()
                }
            }
            SNAP => {
                self.snapped[p] = true;
                self.pending += 1
            }
            RETREAT => {
                self.done = true;
                self.winner = Some(1 - p);
                self.retreated = Some(p)
            }
            _ if a >= ACTIVATE0 => {
                let i = a - ACTIVATE0;
                self.staged[p].push((self.board[i / 4][p][i % 4], Plan::Activate))
            }
            _ if a >= MOVE0 => {
                let (i, l) = ((a - MOVE0) / 3, (a - MOVE0) % 3);
                self.staged[p].push((self.board[i / 4][p][i % 4], Plan::Move(l as u8)))
            }
            _ => self.play(p, a),
        }
    }
    fn play(&mut self, p: usize, a: usize) {
        let (i, l) = (a / 3, a % 3);
        let c = self.hand[p][i];
        self.energy[p] -= self.cost(c);
        self.hand[p].remove(i);
        let x = self.m(c);
        (x.loc, x.displaced) = (l as i8, false);
        self.board[l][p].push(c);
        self.staged[p].push((c, Plan::Play));
    }

    /// Cartes face cachée jusqu'à la fin de la partie, de ce côté du lieu.
    pub fn sleeping(&self, l: usize, p: usize) -> usize {
        self.asleep.iter().filter(|x| !self.c(x.0).revealed && self.board[l][p].contains(&x.0)).count()
    }
    /// Supergiant : la carte jouée ne se révèle pas ce tour-ci.
    fn hide(&mut self, p: usize, c: Id) {
        if self.board[self.c(c).l()][p].len() > SLOTS {
            self.remove(c);
            self.to_hand(c)
        } else {
            self.asleep.push((c, true));
            if self.trace.is_some() {
                let until = if self.doze == self.turn { "au prochain tour" } else { "à la fin" };
                self.say(format!("{} pose une carte cachée jusqu'{until} sur @{}@", WHO[self.cast as usize][p], self.locs[self.c(c).l()]))
            }
        }
    }
    /// Fin de partie : les cartes endormies se révèlent, celles du joueur prioritaire d'abord, dans l'ordre où elles ont été posées.
    /// `all` = false : après Lemuria, celles de Dark Dimension et de Malekith dorment encore.
    fn wake(&mut self, all: bool) {
        while !self.asleep.is_empty() {
            let mut z = std::mem::take(&mut self.asleep);
            if !all {
                let (keep, go) = z.into_iter().partition(|x| !x.1 || self.at(self.c(x.0).l(), loc::DARK_DIMENSION));
                (self.asleep, z) = (keep, go)
            }
            z.sort_by_key(|x| self.c(x.0).p() != self.priority);
            for (c, played) in z {
                if self.c(c).revealed || !self.on_board(c) {
                    continue;
                }
                if played {
                    self.reveal(self.c(c).p(), c)
                } else {
                    // Malekith : posée, pas « jouée »
                    self.seq += 1;
                    let seq = self.seq;
                    let y = self.m(c);
                    (y.revealed, y.seq, y.seen) = (true, seq, true);
                    self.dirty = true;
                    self.draw_trio(c);
                    if self.trace.is_some() {
                        self.say(format!("{} se révèle sur @{}@", self.name(c), self.locs[self.c(c).l()]))
                    }
                    self.numb(self.c(c).l(), c);
                    self.trigger_reveal(c)
                }
                self.snap_view()
            }
            if !all {
                break;
            }
        }
    }
    /// Horde +v : la Zombie Horde de p, posée à 0 sur un autre lieu que `from` la première fois.
    pub fn horde(&mut self, p: usize, v: i64, from: usize) -> Option<Id> {
        let find = |g: &Game| g.allies(p).iter().copied().find(|&a| g.c(a).d == k::ZOMBIEHORDE);
        if find(self).is_none() {
            let ls: Vec<usize> = (0..3).filter(|&l| l != from && self.can_add(l, p)).collect();
            if !ls.is_empty() {
                let l = self.rng.choice(&ls);
                self.spawn(k::ZOMBIEHORDE, p, l, None)
            }
        }
        let x = find(self)?;
        if v != 0 {
            self.buff(x, v)
        }
        Some(x)
    }
    fn reveal(&mut self, p: usize, c: Id) {
        let place = self.c(c).l();
        if self.board[place][p].len() > SLOTS {
            // la carte qui devait lui laisser sa place n'est pas partie
            self.remove(c);
            return self.to_hand(c);
        }
        let mut fx = std::mem::take(&mut self.next_fx[p]);
        if self.c(c).skill() {
            // Lockjaw attend le prochain personnage
            self.next_fx[p] = fx.iter().copied().filter(|x| x.0 == k::LOCKJAW).collect();
            fx.retain(|x| x.0 != k::LOCKJAW)
        }
        for &(key, v) in &fx {
            self.under(By::Text(key), |g| g.next_before(key, c, v))
        }
        self.seq += 1;
        let seq = self.seq;
        let x = self.m(c);
        (x.revealed, x.seq, x.seen) = (true, seq, true);
        self.dirty = true;
        if self.trace.is_some() {
            self.say(format!("{} {} sur @{}@", WHO_PLAYS[self.cast as usize][p], self.name(c), self.locs[place]))
        }
        self.draw_trio(c);
        for &o in self.allies(p).iter() {
            if o != c && !self.c(o).silenced {
                self.under(By::Card(o), |g| g.before_reveal(o, c))
            }
        }
        self.numb(place, c);
        if self.at(place, loc::PROSCENIUM) || (self.at(place, loc::JOSIES) && self.played_here[place][p] >= 2) {
            self.under(By::Loc(place), |g| g.buff(c, 2))
        }
        if let Some(i) = crate::cards::STONES.iter().position(|&t| t == self.c(c).d) {
            self.stones[p] |= 1 << i
        }
        if self.loader[p] && self.c(c).quick == self.turn && !self.c(c).created {
            self.load_shot(p); // Quickdraw : Thanos charge un tir
        }
        self.reveals[p] += (DEFS[self.c(c).d as usize].on_reveal || (self.c(c).d == k::KANG && DEFS[self.c(c).t as usize].on_reveal)) as i64;
        self.glides[p] += self.mobile(c) as i64;
        if self.c(c).d == k::VIRUS {
            self.viruses[p] += 1;
            self.dirty = true
        }
        self.trigger_reveal(c);
        for &(key, v) in &fx {
            if self.on_board(c) {
                self.under(By::Text(key), |g| g.next_after(key, c, v))
            }
        }
        if !self.c(c).displaced {
            for &o in self.in_play().iter() {
                if o != c && !self.c(o).silenced && self.on_board(o) {
                    self.under(By::Card(o), |g| g.after_play(o, c, p, place))
                }
            }
            if self.at(place, loc::BAR_SINISTER) || self.at(place, loc::SINISTER_LONDON) {
                self.under(By::Loc(place), |g| g.clones(place, c, p))
            } else if self.live(place) && self.on_board(c) && self.c(c).l() == place {
                self.under(By::Loc(place), |g| g.loc_after_play(place, c))
            }
            for l in 0..3 {
                // Asteroid M attire les cartes à 3 et 4
                if self.at(l, loc::ASTEROID_M) && matches!(self.c(c).base, 3 | 4) && self.on_board(c) && self.c(c).l() != l {
                    self.under(By::Loc(l), |g| g.move_to(c, l));
                }
            }
        }
        if self.c(c).surged {
            self.m(c).surged = false;
            self.surge(p)
        }
        for o in self.hand[p].iter().copied().chain(self.allies(p).iter().copied()).collect::<List<24>>().iter().copied() {
            let y = *self.c(o);
            if y.t == k::GALACTUSFS && !y.silenced && o != c && y.n == 0 && !self.c(c).skill() {
                self.m(o).n = c + 1; // son héraut : un personnage, et les deux joueurs le voient
                if y.loc < 0 {
                    self.expose(o)
                }
                if self.trace.is_some() {
                    self.say(format!("{} devient le héraut de {}{}", self.name(c), self.name(o), if y.loc < 0 { format!(", qui est dans {}", WHO_HAND[self.cast as usize][p]) } else { String::new() }))
                }
            }
        }
        self.last_played[p] = Some(c);
        if self.c(c).created {
            self.made_cost[p] += self.c(c).cost();
            self.made_n[p] += 1
        }
        if self.c(c).evil == 1 {
            self.m(c).evil = 2;
            let n = (0..12).filter(|i| self.cards[p * 12 + i].evil == 2).count();
            if self.trace.is_some() && (p == 0 || self.cast == WATCHED) {
                self.say(format!("Carte EVIL jouée : {} ({n} sur 6)", self.name(c)))
            }
            if n == 6 {
                self.muster(p, if self.on_board(c) && self.c(c).p() == p { self.c(c).l() } else { place })
            }
        }
    }

    pub fn resolve(&mut self) {
        self.resolving = true;
        self.dirty = true;
        for p in 0..2 {
            for &c in self.played_cards(p).iter() {
                let l = self.c(c).l();
                self.played_here[l][p] += 1;
                if self.at(l, loc::BROOKLYN_BRIDGE) {
                    self.loc_used[l][p] = self.turn
                }
            }
        }
        if self.doze == self.turn - 1 {
            self.wake(false) // Lemuria : les cartes du tour précédent d'abord
        }
        for p in [self.priority, 1 - self.priority] {
            for i in 0..self.staged[p].len() {
                let (c, plan) = self.staged[p][i];
                if plan == Plan::Play {
                    if self.on_board(c) {
                        // sauf si son lieu vient d'être détruit
                        if self.veil == self.turn || self.doze == self.turn || self.at(self.c(c).l(), loc::DARK_DIMENSION) || self.side_rule(self.c(c).l(), rule::HIDE_HERE, p) { self.hide(p, c) } else { self.reveal(p, c) }
                        self.sweep();
                        self.snap_view()
                    }
                    continue;
                }
                if !self.on_board(c) || self.c(c).p() != p {
                    continue;
                }
                match plan {
                    Plan::Move(l) => {
                        if self.move_to(c, l as usize) {
                            self.m(c).moved = true;
                            self.glided[p] = self.turn;
                            self.m(c).n += self.c(c).has(rule::MOVE_TWICE) as u16
                        }
                    }
                    _ => {
                        // ni Cosmo ni Wong n'agissent sur Activate
                        if DEFS[self.c(c).t as usize].activate && !self.c(c).silenced {
                            self.m(c).used = true;
                            if self.trace.is_some() {
                                self.say(format!("{} active {}", WHO[self.cast as usize][p], self.name(c)))
                            }
                            self.under(By::Card(c), |g| g.on_activate(c))
                        }
                    }
                }
                self.sweep();
                self.snap_view();
            }
        }
        for &c in self.in_play().iter() {
            if self.c(c).skill() {
                self.dispel(c) // posé sans être révélé (ressuscité, par exemple)
            }
        }
        for p in 0..2 {
            self.full_turns[p] += (self.energy[p] == 0) as i64;
            self.idle[p] = if self.energy[p] > 0 { self.idle[p] + 1 } else { 0 };
            self.multi[p] += (self.played_cards(p).len() >= 2) as i64
        }
        self.dirty = true;
        for l in 0..3 {
            if self.live(l) {
                self.under(By::Loc(l), |g| g.loc_end_turn(l))
            }
        }
        for &c in self.in_play().iter() {
            for _ in 0..1 + self.again[self.c(c).p()] {
                if !self.c(c).silenced && self.on_board(c) {
                    self.under(By::Card(c), |g| g.end_turn(c))
                }
            }
        }
        for p in [self.priority, 1 - self.priority] {
            for &c in self.hand[p].clone().iter() {
                if matches!(self.c(c).t, k::GALACTUSFS | k::REDHULK | k::EVOHULK | k::BLACKCAT | k::MAKKARI) && !self.c(c).silenced {
                    for _ in 0..1 + self.again[p] {
                        if self.hand[p].contains(&c) {
                            let old = self.c(c).perm;
                            self.under(By::Card(c), |g| g.end_turn(c)); // grandit aussi en main
                            let v = self.c(c).perm - old;
                            if v != 0 && matches!(self.c(c).t, k::GALACTUSFS | k::REDHULK) {
                                // l'autre joueur le voit grandir
                                self.expose(c);
                                if self.trace.is_some() {
                                    self.say(format!("{} grandit dans {} : {v:+}", self.name(c), WHO_HAND[self.cast as usize][p]))
                                }
                            }
                        }
                    }
                }
            }
        }
        // les Objectifs se vérifient après les fins de tour, une fois par carte
        for &c in self.in_play().iter() {
            let x = *self.c(c);
            if DEFS[x.t as usize].objective && !x.silenced && !x.used && self.on_board(c) && self.under(By::Card(c), |g| g.objective(c)) {
                self.m(c).used = true
            }
        }
        for p in 0..2 {
            // Iron Patriot
            for c in self.hand[p].to_vec() {
                let x = *self.c(c);
                if x.due as i32 == self.turn && self.margin(x.spot as usize, p) > 0 {
                    self.m(c).cost_mod -= 3
                }
            }
        }
        self.sweep();
        for p in 0..2 {
            self.played_last_turn[p] = self.played_cards(p).len() as i32;
            self.next_fx[p].retain(|x| x.0 != k::KIDOMEGA); // « ce tour-ci »
            self.prev_last[p] = self.played_cards(p).iter().rev().copied().find(|&c| !self.c(c).skill());
            self.staged[p].clear()
        }
        self.unspent = self.energy;
        self.again = [0; 2];
        self.resolving = false;
        self.dirty = true;
        self.snap_view();
    }

    pub fn name(&self, c: Id) -> &'static str {
        DEFS[self.c(c).d as usize].name
    }
    /// Fait agir une carte ou un lieu, en retenant qui agit pour que le journal nomme la cause.
    pub fn under<T>(&mut self, by: By, f: impl FnOnce(&mut Self) -> T) -> T {
        self.note();
        let old = std::mem::replace(&mut self.by, by);
        let x = f(self);
        self.note();
        self.by = old;
        x
    }
    fn from(&self, c: Id) -> From {
        match self.by {
            By::Nobody => From::Else,
            By::Loc(l) => From::Loc(self.locs[l]),
            By::Text(t) => From::Card(t),
            By::Card(b) if b == c => From::Itself,
            By::Card(b) if self.c(b).p() != 0 && self.cast != WATCHED && !self.c(b).revealed && !self.c(b).seen => From::Hidden,
            By::Card(b) => From::Card(self.c(b).d),
        }
    }
    /// Écrit dans le carnet ce qui a changé depuis la dernière lecture, au nom de qui agit.
    pub fn note(&mut self) {
        if self.trace.is_none() {
            return;
        }
        let first = self.last.is_empty() && self.turn == 1;
        for c in 0..self.cards.len() {
            let (d, perm) = (self.cards[c].d, self.cards[c].perm);
            if c >= self.last.len() {
                self.last.push((d, DEFS[d as usize].power));
                if first && perm != DEFS[d as usize].power && self.open[0] {
                    // avant le tour 1, seul le premier lieu a pu agir
                    self.ledger.push((c as Id, From::Loc(self.locs[0]), perm - DEFS[d as usize].power));
                    self.last[c].1 = perm
                }
            }
            let (was, old) = self.last[c];
            if was != d {
                // devenue une autre carte : le carnet repart de sa nouvelle puissance de base
                self.ledger.retain(|x| x.0 != c as Id);
                if perm != DEFS[d as usize].power {
                    let from = self.from(c as Id);
                    self.ledger.push((c as Id, from, perm - DEFS[d as usize].power))
                }
            } else if perm != old {
                let from = self.from(c as Id);
                self.ledger.push((c as Id, from, perm - old))
            }
            self.last[c] = (d, perm)
        }
    }
    /// Au tour d'un autre effet : note ce que le précédent a changé aux totaux des lieux.
    fn sense(&mut self, next: By) {
        let from = self.from(Id::MAX);
        let (side, mult) = (self.side, self.mult);
        let x = self.probe.as_mut().unwrap();
        for l in 0..3 {
            for p in 0..2 {
                let (a, m) = (side[l][p] - x.was.0[l][p], mult[l][p] / x.was.1[l][p]);
                if a != 0 || m != 1 {
                    x.sides.push((l, p, from, a, m))
                }
            }
        }
        x.was = (side, mult);
        self.by = next
    }
    /// Refait le calcul des effets continus en notant qui fait quoi.
    fn probe(&mut self) -> Probe {
        let by = self.by;
        (self.probe, self.dirty) = (Some(Probe { cards: vec![], sides: vec![], was: ([[0; 2]; 3], [[1; 2]; 3]) }), true);
        self.ensure();
        self.sense(by);
        self.probe.take().unwrap()
    }
    /// Ce qui s'ajoute au total d'un lieu, en plus de ses cartes : (lieu, joueur, de quoi, ajouté, multiplié par, combien de fois), même source réunie.
    /// Et pour chaque joueur, si The Living Tribunal partage ses totaux.
    #[allow(clippy::type_complexity)]
    pub fn extras(&mut self) -> (Vec<(usize, usize, From, i64, i64, usize)>, [bool; 2]) {
        let mut out: Vec<(usize, usize, From, i64, i64, usize)> = vec![];
        for (l, p, from, a, m) in self.probe().sides {
            match out.iter_mut().find(|x| (x.0, x.1, x.2) == (l, p, from)) {
                Some(x) => (x.3, x.4, x.5) = (x.3 + a, x.4 * m, x.5 + 1),
                None => out.push((l, p, from, a, m, 1)),
            }
        }
        (out, self.split)
    }
    /// Le détail de la puissance d'une carte en jeu : ce qu'elle a reçu pour de bon, puis ce qui dure tant que l'effet est là. Même source, même ligne.
    pub fn parts(&mut self, c: Id) -> [Vec<(From, i64, usize)>; 2] {
        self.note();
        let now = self.probe().cards;
        [&self.ledger, &now].map(|v| {
            let mut out: Vec<(From, i64, usize)> = vec![];
            for &(_, from, v) in v.iter().filter(|x| x.0 == c) {
                match out.iter_mut().find(|x| x.0 == from) {
                    Some(x) => (x.1, x.2) = (x.1 + v, x.2 + 1),
                    None => out.push((from, v, 1)),
                }
            }
            out
        })
    }
    /// « (effet de Gambit) », sauf si la carte touchée agit elle-même ou si la cause est encore cachée.
    fn cause(&self, c: Id) -> String {
        match self.by {
            By::Card(b) if b != c && (self.c(b).revealed || self.c(b).seen) => format!(" (effet de {})", self.name(b)),
            By::Loc(l) => format!(" (effet du lieu @{}@)", self.locs[l]),
            By::Text(t) => format!(" (effet de {})", DEFS[t as usize].name),
            _ => String::new(),
        }
    }
    pub fn say(&mut self, text: String) {
        if let Some(t) = &mut self.trace {
            t.push(Step { text, view: None })
        }
    }
    /// Attache le plateau actuel à la dernière phrase du journal.
    fn snap_view(&mut self) {
        if self.trace.is_some() {
            let v = crate::search::view(self);
            let t = self.trace.as_mut().unwrap();
            match t.last_mut() {
                Some(s) if s.view.is_none() => s.view = Some(v),
                _ => t.push(Step { text: String::new(), view: Some(v) }),
            }
        }
    }

    pub fn advance(&mut self) {
        if self.turn < self.last_turn() {
            return self.start_turn();
        }
        self.resolving = true;
        (self.mute, self.dirty) = (-9, true);
        self.numb_all(); // les lieux reprennent leur effet pour le résultat final
        self.wake(true);
        for p in [self.priority, 1 - self.priority] {
            for c in self.deck[p].clone() {
                if self.c(c).t == k::MBAKU && !self.c(c).silenced {
                    let ls: Vec<usize> = (0..3).filter(|&l| self.can_add(l, p)).collect();
                    if let Some(low) = ls.iter().map(|&l| self.loc_power(l, p)).min() {
                        let ls: Vec<usize> = ls.into_iter().filter(|&l| self.loc_power(l, p) == low).collect();
                        let l = self.rng.choice(&ls);
                        self.deck[p].retain(|&y| y != c);
                        self.place(c, l);
                    }
                }
            }
        }
        let all = self.in_play();
        for p in [self.priority, 1 - self.priority] {
            let mine: List<24> = all.iter().copied().filter(|&c| self.c(c).p() == p).collect();
            for &c in mine.iter() {
                if !self.c(c).silenced && self.on_board(c) {
                    self.under(By::Card(c), |g| g.game_end(c))
                }
            }
        }
        self.cubes <<= self.pending + 1; // la mise double au dernier tour
        self.pending = 0;
        self.done = true;
        self.winner = self.leader();
    }

    // ================= recherche =================
    /// Copie où tout ce que p ne voit pas est retiré ou rebattu : pas de triche en recherche.
    /// Suppose que p connaît la liste du deck adverse, pas sa main.
    pub fn determinize(&self, p: usize, seed: u64) -> Game {
        let mut g = self.clone();
        (g.trace, g.ledger, g.last) = (None, vec![], vec![]);
        g.rng = Rng(seed);
        let o = 1 - p;
        let played = g.played_cards(o);
        for &c in played.iter() {
            let l = g.c(c).l();
            g.board[l][o].remove_val(c);
            g.m(c).loc = -1
        }
        // p sait que Widow's Bite et les Sentinel ajoutés sont là
        let known: Vec<Id> = g.hand[o].iter().chain(played.iter()).copied().filter(|&c| g.c(c).shown || g.c(c).d == k::WIDOWSBITE || (g.c(c).d == k::SENTINEL && g.c(c).created)).collect();
        let n = g.hand[o].len() + played.len() - known.len();
        let mut pool: Vec<Id> = g.hand[o].iter().chain(played.iter()).chain(g.deck[o].iter()).copied().filter(|c| !known.contains(c)).collect();
        // cartes endormies : p voit leur place, pas ce que c'est
        let z: Vec<(usize, Id, usize, usize)> = (0..g.asleep.len()).filter_map(|i| {
            let c = g.asleep[i].0;
            let x = g.c(c);
            (x.p() == o && !x.revealed && g.on_board(c)).then(|| (i, c, x.l(), g.board[x.l()][o].iter().position(|&y| y == c).unwrap()))
        }).collect();
        pool.extend(z.iter().map(|x| x.1));
        g.rng.shuffle(&mut pool);
        g.hand[o] = known.iter().chain(pool[..n].iter()).copied().collect();
        g.deck[o] = pool[n + z.len()..].to_vec();
        for x in &z {
            g.m(x.1).loc = -1
        }
        for (&c, &(i, _, l, j)) in pool[n..].iter().zip(&z) {
            g.m(c).loc = l as i8;
            g.board[l][o][j] = c;
            g.asleep[i].0 = c
        }
        g.staged[o].clear();
        g.hide_evil(o, &pool);
        for c in pool.iter().chain(&known).chain(&self.deck[p]).copied() {
            // p ne sait pas quel sort Nico Minoru a dans une main ou un deck cachés
            (g.m(c).spell, g.m(c).past) = (0, 0)
        }
        let rng = std::mem::replace(&mut g.rng, Rng(seed ^ 0x5DEECE66D)); // un tirage à part : la suite ne dépend pas du nombre de ces cartes
        for c in pool.iter().copied() {
            // une carte créée dans une main ou un deck cachés : p sait qu'elle existe, pas laquelle
            let x = *g.c(c);
            if x.created && !x.seen && !DEFS[x.d as usize].token && !matches!(x.d, k::SENTINEL | k::KANG) {
                let d = g.random_card(None);
                g.redo(c, d)
            }
        }
        g.rng = rng;
        if pool.iter().any(|&c| rules(g.c(c).d) & rule::CHOOSER != 0) {
            g.choose(o) // p ne sait pas quelles cartes sont choisies
        }
        g.energy[o] = (g.turn as i64 + g.max_energy[o]).max(0);
        g.passed[o] = false;
        let mut d = std::mem::take(&mut g.deck[p]);
        let top = d.last().map(|&c| g.c(c).cost()).filter(|_| g.hand[p].iter().any(|&c| g.c(c).t == k::MONSTRO));
        let shown = d.last().copied().filter(|_| g.sees_top(p));
        g.rng.shuffle(&mut d);
        if let Some(c) = shown {
            // Howard the Duck la montre
            let (i, n) = (d.iter().position(|&y| y == c).unwrap(), d.len());
            d.swap(i, n - 1)
        } else if let Some(top) = top {
            // le coût de Monstro révèle celui de la carte du dessus
            let same: Vec<usize> = (0..d.len()).filter(|&i| g.c(d[i]).cost() == top).collect();
            let (i, n) = (g.rng.choice(&same), d.len());
            d.swap(i, n - 1)
        }
        for i in 0..d.len() {
            // ses propres cartes tirées au hasard, pas encore piochées, sauf celle que Howard montre ; Monstro donne le coût de celle du dessus
            if g.c(d[i]).fog && shown != Some(d[i]) {
                let cost = top.filter(|_| i + 1 == d.len()).map(|_| DEFS[g.c(d[i]).d as usize].cost);
                let t = g.random_card(cost);
                g.redo(d[i], t)
            }
        }
        g.deck[p] = d;
        for &c in &pool {
            // p ne sait pas quel texte Copycat a pris
            if let (true, Some(&b)) = (g.c(c).d == k::COPYCAT && g.c(c).t != k::COPYCAT, g.deck[p].first()) {
                g.m(c).t = g.c(b).t
            }
            if g.c(c).d == k::HULKLING {
                g.crown(c)
            }
            if g.c(c).d == k::KANG && !g.c(c).seen {
                // ni les textes des Kang adverses jamais vus, ni le lieu marqué par Punisher War Machine
                g.m(c).t = g.rng.choice(&crate::cards::KANGS)
            }
            if g.c(c).t == k::PUNISHERWM && !g.c(c).seen {
                g.m(c).n = 1 + g.rng.below(3) as u16
            }
        }
        let seen: Vec<u8> = (0..3).filter(|&l| g.open[l]).map(|l| g.locs[l]).collect();
        let sees = g.sees_locs(p); // Uatu les montre
        let rest = g.sample_locs(DRAFT.iter().copied().filter(|x| !seen.contains(x)).collect());
        for l in 0..3 {
            if !g.open[l] && !sees {
                g.locs[l] = rest[l]
            }
        }
        g.dirty = true;
        g
    }

    /// Toujours un tir différent de ceux déjà chargés, donc 6 au plus.
    fn load_shot(&mut self, p: usize) {
        let left: Vec<u16> = (0..6).filter(|s| !self.shots[p].contains(s)).collect();
        if !left.is_empty() {
            let s = self.rng.choice(&left);
            self.shots[p].push(s);
            if p == 0 || self.cast == WATCHED {
                self.say(format!("Thanos charge le tir {} ({} sur 6)", crate::cards::SHOTS[s as usize], self.shots[p].len()))
            }
        }
    }
    pub fn sees_locs(&self, p: usize) -> bool {
        own_cards(p).any(|c| rules(self.c(c).d) & rule::SEE_LOCS != 0)
    }
    pub fn sees_top(&self, p: usize) -> bool {
        self.allies(p).iter().any(|&c| self.c(c).has(rule::SEE_TOP))
    }
    /// La carte cachée `c` devient une autre carte ; ce qui lui est arrivé (bonus, coût, capacité retirée) reste.
    fn redo(&mut self, c: Id, d: u16) {
        let x = *self.c(c);
        let y = Card::new(d, x.p());
        let gain = if x.times == 1 { x.perm - x.root } else { 0 };
        *self.m(c) = Card { created: true, fog: x.fog, judged: x.judged, gift: x.gift, loc: x.loc, perm: y.perm + gain, cost_mod: x.cost_mod, silenced: x.silenced, ..y }
    }
    /// Un monde possible pour p. `known` : None = il connaît la liste du deck adverse ; sinon il la devine parmi ces decks.
    pub fn imagine(&self, p: usize, seed: u64, known: Option<&[Vec<u16>]>) -> Game {
        match known {
            None => self.determinize(p, seed),
            Some(k) => self.guess(p, seed, k),
        }
    }
    /// Comme `determinize`, mais sans connaître le deck adverse. On suppose qu'il ressemble à un deck de `known`, avec
    /// quelques cartes changées : plus un deck contient de cartes déjà vues, plus il a de chances d'être tiré. Si rien ne
    /// ressemble, les cartes cachées sont tirées au hasard. Rien ne dépend des vraies cartes cachées.
    pub fn guess(&self, p: usize, seed: u64, known: &[Vec<u16>]) -> Game {
        const KEPT: f64 = 0.8; // part supposée de cartes gardées telles quelles dans un deck connu
        const UNKNOWN: f64 = 0.05; // chance de départ que le deck ne ressemble à rien de connu
        let mut g = self.determinize(p, seed);
        let o = 1 - p;
        let own = own_cards(o); // les 24 premières cartes sont les deux decks
        let mut seen: Vec<u16> = own.clone().filter(|&c| g.c(c).seen).map(|c| g.c(c).d).collect();
        let judge = g.judge[o] && !seen.contains(&k::ARISHEM);
        if judge {
            seen.push(k::ARISHEM) // un deck de 24 cartes se voit
        }
        let slots: Vec<Id> = own.filter(|&c| !g.c(c).seen && (g.hand[o].contains(&c) || g.deck[o].contains(&c) || (g.on_board(c) && !g.c(c).revealed))).collect();
        let n = POOL.len() as f64;
        let (hit, miss, any) = (KEPT / 12.0 + (1.0 - KEPT) / n, (1.0 - KEPT) / n, 1.0 / n);
        // vraisemblance de chaque deck par rapport à « deck inconnu »
        let w: Vec<f64> = known.iter().map(|d| {
            let k = seen.iter().filter(|s| d.contains(s)).count() as i32;
            (1.0 - UNKNOWN) / known.len() as f64 * (hit / any).powi(k) * (miss / any).powi(seen.len() as i32 - k)
        }).collect();
        let mut x = g.rng.random() * (w.iter().sum::<f64>() + UNKNOWN);
        let pick = w.iter().position(|v| { x -= v; x < 0.0 });
        let mut rest: Vec<u16> = pick.map_or_else(|| POOL.clone(), |i| known[i].clone());
        rest.retain(|d| !seen.contains(d));
        if judge {
            seen.pop();
        }
        rest.retain(|&d| !matches!(d, k::ARISHEM | k::THANOS | k::DORMAMMU | k::AGAMOTTO | k::KANG | k::SHANGCHIRINGS));
        g.rng.shuffle(&mut rest);
        // un deck de 18 cartes se voit : c'est celui de Thanos
        if !seen.contains(&k::THANOS) && g.cards.iter().any(|x| x.owner as usize == o && x.created && crate::cards::STONES.contains(&x.d)) {
            rest.push(k::THANOS)
        }
        if judge {
            rest.push(k::ARISHEM)
        }
        // de même, 4 cartes de plus dans le deck ou une de plus en main trahissent Agamotto et Dormammu
        let has = |t: &[u16]| g.cards.iter().any(|x| x.owner as usize == o && x.created && t.contains(&x.d));
        for (d, t) in [(k::AGAMOTTO, &[k::TEMPORAL][..]), (k::DORMAMMU, &[k::RITUAL1, k::RITUAL2, k::RITUAL3][..]), (k::SHANGCHIRINGS, &[k::TENRINGS][..])] {
            if !seen.contains(&d) && has(t) {
                rest.push(d)
            }
        }
        for &c in &slots {
            let d = rest.pop().unwrap_or_else(|| g.random_card(None));
            let l = g.c(c).loc;
            *g.m(c) = Card::new(d, o);
            g.m(c).loc = l;
            if d == k::PUNISHERWM {
                g.m(c).n = 1 + g.rng.below(3) as u16
            }
        }
        if slots.iter().any(|&c| rules(g.c(c).d) & rule::CHOOSER != 0) {
            g.choose(o)
        }
        // Sinister Six : même calcul, mais avec le deck deviné
        let played = own_cards(o).filter(|&c| g.c(c).evil == 2).count();
        g.unlock(o);
        if g.evil[o] > 0 {
            g.evil[o] = 0;
            for &c in &slots {
                g.m(c).evil = 0
            }
            g.mark_evil(o, &slots, 6usize.saturating_sub(played))
        }
        g.shots[o] = Default::default(); // p ne sait pas combien de tirs sont chargés : un tous les 2 tours, au hasard
        if g.loader[o] {
            for _ in 0..g.turn / 2 {
                g.load_shot(o)
            }
        }
        g.dirty = true;
        g
    }

    pub fn random_card(&mut self, cost: Option<i64>) -> u16 {
        match cost {
            None => self.rng.choice(&POOL),
            Some(v) => {
                let pool: Vec<u16> = POOL.iter().copied().filter(|&d| DEFS[d as usize].cost == v).collect();
                self.rng.choice(&pool)
            }
        }
    }

    /// Même format que Game.state() du moteur de référence.
    pub fn state(&mut self) -> Vec<Vec<i64>> {
        let mut h: Vec<i64> = vec![self.turn as i64, self.last_turn() as i64];
        h.extend(self.energy.iter().chain(&self.next_energy));
        h.extend([self.priority as i64, self.cubes, self.pending, self.destroyed_count, self.destroyed_power]);
        h.extend(self.discard_count);
        h.extend([self.fuel as i64, self.done as i64, self.winner.map_or(-1, |w| w as i64)]);
        h.extend(self.locs.map(|x| x as i64));
        h.extend(self.open.map(|x| x as i64));
        for l in 0..3 {
            for p in 0..2 {
                h.push(self.loc_power(l, p))
            }
        }
        for l in 0..3 {
            h.push(self.margin(l, 0))
        }
        h.extend([self.next_fx[0].len() as i64, self.next_fx[1].len() as i64, (self.rng.0 >> 1) as i64]);
        let mut zones: Vec<Vec<Id>> = vec![self.hand[0].to_vec(), self.hand[1].to_vec()];
        zones.extend(self.deck.iter().chain(&self.discarded).cloned());
        zones.extend(self.board.iter().flatten().map(|s| s.to_vec()));
        let mut out = vec![h];
        for z in zones {
            let mut v = vec![];
            for c in z {
                let (pw, cost, x) = (self.power(c), self.cost(c), *self.c(c));
                let f = [x.revealed, x.silenced, x.created, x.moved, x.displaced, x.mordo, x.used];
                let bits = f.iter().enumerate().map(|(i, &b)| (b as i64) << i).sum();
                v.extend([x.d as i64, x.t as i64, x.owner as i64, x.loc as i64, x.perm, x.base, x.cost_mod, pw, cost, bits, x.root, x.times, x.spell as i64, x.past as i64])
            }
            out.push(v)
        }
        out
    }
}

pub fn loc_index(key: &str) -> Option<u8> {
    LOCS.iter().position(|x| x.0 == key).map(|i| i as u8)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Le journal nomme la carte qui défausse ou détruit.
    #[test]
    fn log_names_the_cause() {
        let i = |k: &str| DEFS.iter().position(|d| d.key == k).unwrap() as u16;
        let deck: Vec<u16> = "antman armor lizard colossus mrfantastic captain cosmo warpath ironman klaw onslaught spectrum".split(' ').map(i).collect();
        let mut g = Game::new([&deck, &deck], 1, Some([1; 3])).unwrap();
        g.trace = Some(vec![]);
        g.spawn(i("gambit"), 0, 0, None);
        g.spawn(i("wasp"), 1, 0, None);
        let c = g.board[0][0][0];
        g.under(By::Card(c), |g| g.on_reveal(c));
        let t: Vec<&str> = g.trace.as_ref().unwrap().iter().map(|s| s.text.as_str()).collect();
        assert!(t.iter().any(|x| x.starts_with("Toi : ") && x.ends_with("est défaussé (effet de Gambit)")), "{t:?}");
        assert!(t.contains(&"Wasp est détruit (effet de Gambit)"), "{t:?}");
    }
}
