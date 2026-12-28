//! Effets des cartes. Pour en ajouter une : une ligne à la fin de cards.json, puis un bras `k::MA_CARTE => ...`
//! dans la ou les fonctions concernées. Le début du texte (Révélation, Continu, Activation) dit au moteur quoi appeler.
use crate::engine::{By, Card, Game, Id, CAP};
use crate::locations as loc;
use crate::util::List;
use std::sync::LazyLock;

pub struct CardDef {
    pub key: &'static str,
    pub name: &'static str,
    pub cost: i64,
    pub power: i64,
    pub token: bool,
    pub ongoing: bool,
    pub on_reveal: bool,
    pub activate: bool,
    pub ability: bool,
    /// Capacité de fin de tour (Fantasticar).
    pub end_turn: bool,
    pub objective: bool,
    /// Capacité de début de partie.
    pub opening: bool,
}
include!(concat!(env!("OUT_DIR"), "/cards_gen.rs"));

/// Cartes jouables, pour les effets « une carte au hasard ».
pub static POOL: LazyLock<Vec<u16>> = LazyLock::new(|| (1..DEFS.len() as u16).filter(|&i| !DEFS[i as usize].token).collect());

/// Textes possibles d'Emperor Hulkling.
pub static SIXES: LazyLock<Vec<u16>> =
    LazyLock::new(|| POOL.iter().copied().filter(|&i| DEFS[i as usize].cost == 6 && i != k::HULKLING && i != k::SINISTERSIX).collect());
/// Sorts possibles de Scarlet Witch Queen of Chaos : tous ceux qui sont codés, sauf ceux qui ne font rien sans une carte précise.
static SKILLS: LazyLock<Vec<u16>> =
    LazyLock::new(|| (1..DEFS.len() as u16).filter(|&i| rules(i) & rule::SKILL != 0 && !matches!(i, k::VAMPSPEAR | k::RITUAL1 | k::RITUAL2 | k::RITUAL3 | k::TEMPORAL)).collect());

/// Textes possibles de Red Onslaught : les Continu des cartes jouables, sauf ceux qui en copient d'autres.
pub static ONGOINGS: LazyLock<Vec<u16>> = LazyLock::new(|| {
    POOL.iter().copied().filter(|&i| DEFS[i as usize].ongoing && !matches!(i, k::REDONSLAUGHT | k::MOONSTONE | k::SUPERSKRULL | k::JONAH)).collect()
});

/// Textes qu'une autre carte peut porter (Nightmare, Kang) : ni sorts, ni capacités de début de partie. KANGS : à 3 ou plus.
pub static TEXTS: LazyLock<Vec<u16>> = LazyLock::new(|| {
    POOL.iter().copied().filter(|&i| DEFS[i as usize].ability && !DEFS[i as usize].opening && rules(i) & rule::SKILL == 0).collect()
});
pub static KANGS: LazyLock<Vec<u16>> = LazyLock::new(|| TEXTS.iter().copied().filter(|&i| DEFS[i as usize].cost >= 3).collect());
/// Révélations possibles de Rama-Tut.
static REVEALS: LazyLock<Vec<u16>> = LazyLock::new(|| TEXTS.iter().copied().filter(|&i| DEFS[i as usize].on_reveal && i != k::RAMATUT).collect());
/// Cartes « Défaussé » (Zombie Black Cat).
fn when_discarded(t: u16) -> bool {
    matches!(t, k::X23 | k::WOLVERINE | k::APOCALYPSE | k::SWARM | k::SCORN | k::PROXIMAMIDNIGHT | k::KHONSHU | k::KHONSHUWAXING
        | k::MARROW | k::SHARD | k::HELICARRIER | k::WEAPONH | k::ZOMBIEBLACKCAT)
}

/// Règles passives, lues par le moteur au bon moment (cartes et lieux).
pub mod rule {
    pub const PROTECT: u64 = 1; // personne n'est détruit ici
    pub const NO_REVEAL: u64 = 1 << 1;
    pub const REPEAT_REVEAL: u64 = 1 << 2;
    pub const EXTRA_ONGOING: u64 = 1 << 3;
    pub const INDESTRUCTIBLE: u64 = 1 << 4;
    pub const NO_REDUCE: u64 = 1 << 5;
    pub const IMMOVABLE: u64 = 1 << 6;
    pub const LOCK: u64 = 1 << 7; // ni ajout ni destruction ; le déplacement reste possible
    pub const NO_BIG: u64 = 1 << 8;
    pub const NO_OWN_PLAY: u64 = 1 << 9;
    pub const MOVE_ONCE: u64 = 1 << 10;
    pub const MOVE_ALWAYS: u64 = 1 << 11;
    pub const FREE_ENTRY: u64 = 1 << 12;
    pub const OPENING_HAND: u64 = 1 << 13;
    pub const DRAW_TURN_2: u64 = 1 << 14;
    pub const INVERTED: u64 = 1 << 15;
    pub const SKILL: u64 = 1 << 18;
    pub const NO_DRAW: u64 = 1 << 19;
    pub const EMPOWERED: u64 = 1 << 20;
    pub const MOVE_TWICE: u64 = 1 << 21;
    pub const CHOOSER: u64 = 1 << 22;
    pub const UNLOCKER: u64 = 1 << 23;
    pub const LOADER: u64 = 1 << 24;
    pub const SPLIT: u64 = 1 << 25; // puissance totale répartie entre les lieux
    pub const NO_ADD: u64 = 1 << 26; // on ne pose une carte qu'en la jouant ou en la déplaçant
    pub const SEE_TOP: u64 = 1 << 27;
    pub const THANOS_FREE: u64 = 1 << 28;
    pub const GUARD_THANOS: u64 = 1 << 29;
    pub const REPEAT_ONES: u64 = 1 << 34; // Joaquin Torres
    pub const WEB: u64 = 1 << 30; // une autre carte d'ici peut se déplacer
    pub const ONE_CARD: u64 = 1 << 31;
    pub const FIRST_HERE: u64 = 1 << 32;
    pub const FIXED_COSTS: u64 = 1 << 33;
    pub const HIDE_HERE: u64 = 1 << 35; // Invisible Woman
    pub const PLAY_ANYWHERE: u64 = 1 << 36;
    pub const LIMIT_TWO: u64 = 1 << 37;
    pub const DOUBLE_UP: u64 = 1 << 38;
    pub const SEE_LOCS: u64 = 1 << 39;
    pub const GUARD_ENDS: u64 = 1 << 40; // Caiera
    pub const PIN: u64 = 1 << 41; // Mercury : les cartes d'en face ne se déplacent pas
    pub const QUICKDRAW: u64 = 1 << 17;
    pub const SHIELD_FRONT: u64 = 1 << 16; // les 2 premières places de chaque lieu ne perdent pas de puissance
}

#[inline]
pub fn rules(t: u16) -> u64 {
    use rule::*;
    match t {
        k::ARMOR => PROTECT,
        k::COSMO => NO_REVEAL,
        k::WONG | k::UMIND => REPEAT_REVEAL,
        k::CAIERA => GUARD_ENDS,
        k::MERCURY => MOVE_ONCE | PIN,
        k::ONSLAUGHT => EXTRA_ONGOING,
        k::COLOSSUS => INDESTRUCTIBLE | NO_REDUCE | IMMOVABLE,
        k::PROFESSORX => LOCK,
        k::GOOSE => NO_BIG,
        k::EBONYMAW => NO_OWN_PLAY,
        k::NIGHTCRAWLER | k::NOCTURNE | k::SPIDERMAN2099 | k::DOLPHIN | k::ROCKETGROOT | k::SPIDERPUNK => MOVE_ONCE,
        k::INVISIBLEWOMAN => HIDE_HERE,
        k::WARMACHINE => PLAY_ANYWHERE,
        k::IWNAMOR => LIMIT_TWO,
        k::SUPERIORIRONMAN => DOUBLE_UP,
        k::UATU => SEE_LOCS,
        k::JEFF => MOVE_ONCE | FREE_ENTRY,
        k::VISION => MOVE_ALWAYS,
        k::QUICKSILVER => OPENING_HAND,
        k::DOMINO => DRAW_TURN_2,
        k::LUKECAGE => SHIELD_FRONT,
        k::PSYLOCKEFF | k::JANEFOSTERFF | k::REDWOLFFF | k::REDHULKFF => QUICKDRAW,
        k::OMNIVERSAL | k::ONCEANDFUTURE | k::POLYMORPH | k::FLIGHTHARNESS | k::REMOTEMINES | k::VIBROSHOCK
        | k::FASTBALL | k::ADAMANTIUM | k::WINGBEAT | k::FLAMESFALTINE | k::KNIGHTSVOW | k::INCURSION | k::VAMPSPEAR | k::THEHUNGER | k::VIRUS | k::DEAFENING | k::GRANDDESIGN | k::SANDSTORM
        | k::RITUAL1 | k::RITUAL2 | k::RITUAL3 | k::TEMPORAL | k::WINDS | k::BOLTS | k::IMAGES
        | k::ASTRAL | k::SPIDERSENSE | k::INVERSION | k::WEBSLING | k::TAOMANDALA => SKILL,
        k::JOAQUIN => REPEAT_ONES,
        k::MADAMEWEB => WEB,
        k::ELECTRO => ONE_CARD,
        k::JEANGREY => FIRST_HERE,
        k::MOBIUS => FIXED_COSTS,
        k::SPIDERMANBND => MOVE_TWICE,
        k::CAPSSHIELD | k::EBONYBLADE | k::VIBRANIUM => INDESTRUCTIBLE,
        k::HIGHEVO => UNLOCKER,
        k::SPACESTONE => THANOS_FREE,
        k::SOULSTONE => GUARD_THANOS,
        k::THANOSFF => LOADER,
        k::TRIBUNAL => SPLIT,
        k::STARDUST => NO_ADD,
        k::HOWARD => SEE_TOP,
        k::ZOMBIEGALACTI => CHOOSER,
        k::WIDOWSBITE => NO_DRAW,
        k::SEBASTIANSHAW => EMPOWERED,
        _ => 0,
    }
}

/// Dans l'ordre des bits de `Game::stones`.
pub const ARCANA: [u16; 4] = [k::TEMPORAL, k::WINDS, k::BOLTS, k::IMAGES];
/// Les Infinity Shots de Thanos Fractured Frontier, dans l'ordre de leurs numéros (`SHOTS` dans index.html dit leur effet).
pub const SHOTS: [&str; 6] = ["de l'Espace", "de l'Esprit", "de la Réalité", "du Pouvoir", "du Temps", "de l'Âme"];
pub const STONES: [u16; 6] = [k::SPACESTONE, k::MINDSTONE, k::REALITYSTONE, k::POWERSTONE, k::TIMESTONE, k::SOULSTONE];

/// Texte donné par High Evolutionary aux cartes sans capacité.
pub fn evolved(d: u16) -> Option<u16> {
    Some(match d {
        k::WASP => k::EVOWASP,
        k::MISTYKNIGHT => k::EVOMISTY,
        k::SHOCKER => k::EVOSHOCKER,
        k::CYCLOPS => k::EVOCYCLOPS,
        k::THING => k::EVOTHING,
        k::ABOMINATION => k::EVOABOMINATION,
        k::HULK => k::EVOHULK,
        _ => return None,
    })
}

/// Sorts de Nico Minoru : sur la carte, et en entier.
pub const SPELLS: [(&str, &str); 7] = [
    ("Demon", "ta prochaine carte devient un Demon"),
    ("pioche 2", "ta prochaine carte est détruite, et tu pioches 2 cartes"),
    ("à droite", "ta prochaine carte se déplace d'un lieu à droite"),
    ("+2", "ta prochaine carte gagne +2"),
    ("change lieu", "le lieu de ta prochaine carte est remplacé"),
    ("copie", "tu ajoutes à ta main une copie de ta prochaine carte"),
    ("double Nico", "après ta prochaine carte, la puissance de Nico Minoru double"),
];

impl Game {
    // ---------- petits outils ----------
    /// Carte au plus petit (ou plus grand) critère, égalité au hasard.
    pub fn pick(&mut self, xs: &[Id], key: fn(&mut Game, Id) -> i64, top: bool) -> Option<Id> {
        let v: Vec<i64> = xs.iter().map(|&c| if top { -key(self, c) } else { key(self, c) }).collect();
        let best = *v.iter().min()?;
        let pool: Vec<Id> = xs.iter().zip(&v).filter(|x| *x.1 == best).map(|x| *x.0).collect();
        Some(self.rng.choice(&pool))
    }
    fn pick_discard(&mut self, p: usize, key: fn(&mut Game, Id) -> i64, top: bool) {
        let h = self.hand[p];
        if let Some(c) = self.pick(&h, key, top) {
            self.discard(p, &[c])
        }
    }
    pub fn any(&mut self, xs: &[Id]) -> Option<Id> {
        (!xs.is_empty()).then(|| self.rng.choice(xs))
    }
    fn foes_here(&self, c: Id) -> List<4> {
        self.revealed(self.c(c).l(), 1 - self.c(c).p())
    }
    fn elsewhere(l: usize) -> impl Iterator<Item = usize> {
        (0..3).filter(move |&x| x != l)
    }
    fn last_in_play(&self, p: usize) -> Option<Id> {
        self.last_played[p].filter(|&x| self.on_board(x))
    }

    // ---------- Révélation ----------
    /// `a` a-t-elle une Révélation que `c` peut relancer ? Si oui, le journal le dit.
    fn replays(&mut self, c: Id, a: Id) -> bool {
        let x = *self.c(a);
        let ok = self.on_board(a) && !x.silenced && DEFS[x.t as usize].on_reveal;
        if ok && self.trace.is_some() {
            self.say(format!("{} relance l'effet de {}", self.name(c), self.name(a)))
        }
        ok
    }
    pub fn on_reveal(&mut self, c: Id) {
        let x = *self.c(c);
        let (p, o, l) = (x.p(), 1 - x.p(), x.l());
        match x.t {
            // destruction
            k::CARNAGE => {
                let n = self.destroy(&self.others_here(c)).len();
                self.buff(c, 2 * n as i64)
            }
            k::VENOM => {
                let targets = self.others_here(c);
                let pw: Vec<i64> = targets.iter().map(|&t| self.power(t)).collect();
                let hit = self.destroy(&targets);
                let sum = targets.iter().zip(&pw).filter(|x| hit.contains(x.0)).map(|x| x.1).sum();
                self.buff(c, sum)
            }
            k::DEATHLOK => {
                self.destroy(&self.others_here(c));
            }
            k::KILLMONGER => {
                let t: List<24> = self.in_play().iter().copied().filter(|&t| self.c(t).base == 1).collect();
                self.destroy(&t);
            }
            k::ZOLA => {
                if let Some(t) = self.any(&self.others_here(c)) {
                    let was = *self.c(t);
                    if !self.destroy(&[t]).is_empty() {
                        for l in Self::elsewhere(self.c(c).l()) {
                            if let Some(y) = self.add_new(was.d, p, l, Some(was.perm)) {
                                (self.m(y).root, self.m(y).times) = (was.root, was.times);
                                if was.silenced && !was.numbed {
                                    // une capacité retirée l'est aussi sur les copies ; coupée par Deep Space, non
                                    (self.m(y).silenced, self.m(y).numbed, self.dirty) = (true, false, true)
                                }
                                (self.m(y).t, self.m(y).trio, self.dirty) = (was.t, was.trio, true) // un texte copié reste
                            }
                        }
                    }
                }
            }
            k::ELEKTRA => {
                let t: List<4> = self.foes_here(c).iter().copied().filter(|&t| self.c(t).base == 1).collect();
                if let Some(t) = self.any(&t) {
                    self.destroy(&[t]);
                }
            }
            k::SHANGCHI => {
                let mut t = List::<4>::default();
                for &f in self.foes_here(c).iter() {
                    if self.power(f) >= 10 {
                        t.push(f)
                    }
                }
                if let Some(t) = self.any(&t) {
                    self.destroy(&[t]);
                }
            }
            k::DEATHSTRIKE => {
                let mut t = List::<8>::default();
                for &f in self.here(l).iter() {
                    if f != c && self.power(f) <= 3 {
                        t.push(f)
                    }
                }
                self.destroy(&t);
            }
            // puissance
            k::SPECTRUM => {
                for &a in self.allies(p).iter() {
                    if self.c(a).is_ongoing() {
                        self.buff(a, 2)
                    }
                }
            }
            k::MEDUSA => {
                if l == 1 {
                    self.buff(c, 3)
                }
            }
            k::STARLORD | k::GAMORA | k::GROOT | k::ROCKET | k::DRAX => {
                if self.played_here[l][o] > 0 {
                    self.buff(c, 4)
                }
            }
            k::IRONHEART => {
                let mut pool: List<12> = self.allies(p).iter().copied().filter(|&a| a != c).collect();
                let n = pool.len().min(2);
                self.rng.sample(&mut pool, n);
                for &a in &pool[..n] {
                    self.buff(a, 3)
                }
            }
            k::HAZMAT => {
                for &a in self.in_play().iter() {
                    if a != c {
                        self.buff(a, -1)
                    }
                }
            }
            k::SPIDERWOMAN => {
                for &a in self.foes_here(c).iter() {
                    self.buff(a, -1)
                }
            }
            k::SILVERSURFER => {
                for &a in self.allies(p).iter() {
                    if a != c && self.c(a).base == 3 {
                        self.buff(a, 2)
                    }
                }
            }
            k::WOLFSBANE => self.buff(c, 2 * self.others_here(c).len() as i64),
            k::BLACKPANTHER => self.double(c),
            k::TASKMASTER => {
                if let Some(t) = self.last_in_play(p) {
                    let v = self.power(t);
                    self.m(c).set_power(v, false);
                    self.dirty = true
                }
            }
            k::ENCHANTRESS => {
                for &a in self.here(l).iter() {
                    if self.c(a).is_ongoing() {
                        self.m(a).silenced = true
                    }
                }
                self.dirty = true
            }
            k::ODIN => {
                for &a in self.others_here(c).iter() {
                    if self.c(a).t != k::ODIN && self.replays(c, a) {
                        self.trigger_reveal(a)
                    }
                }
            }
            // cartes ajoutées
            k::SENTINEL => self.create_in_hand(k::SENTINEL, p),
            k::WHITETIGER => {
                let ls: List<3> = Self::elsewhere(l).filter(|&l| self.can_add(l, p)).map(|l| l as u16).collect();
                if let Some(l) = self.any(&ls) {
                    self.spawn(k::TIGER, p, l as usize, None)
                }
            }
            k::SQUIRRELGIRL => {
                for l in Self::elsewhere(l) {
                    self.spawn(k::SQUIRREL, p, l, None)
                }
            }
            k::DOCTORDOOM => {
                for l in Self::elsewhere(l) {
                    self.spawn(k::DOOMBOT, p, l, None)
                }
            }
            k::ULTRON => {
                for l in Self::elsewhere(l) {
                    for _ in 0..4 {
                        self.spawn(k::DRONE, p, l, None)
                    }
                }
            }
            k::DEBRII => {
                for l in Self::elsewhere(l) {
                    self.spawn(k::ROCK, p, l, None)
                }
            }
            k::BROOD => {
                for _ in 0..2 {
                    self.spawn(k::BROODLING, p, l, Some(self.c(c).perm))
                }
            }
            k::MRSINISTER => self.spawn(k::SINISTERCLONE, p, l, Some(x.perm)),
            k::JUBILEE => {
                if !self.deck[p].is_empty() && self.can_add(l, p) {
                    let t = self.deck[p].pop().unwrap();
                    self.place(t, l);
                    self.trigger_reveal(t) // révélée, mais pas « jouée »
                }
            }
            // défausse
            k::BLADE => {
                if let Some(&t) = self.hand[p].last() {
                    self.discard(p, &[t])
                }
            }
            k::COLLEENWING => self.pick_discard(p, Game::cost, false),
            k::LADYSIF => self.pick_discard(p, Game::cost, true),
            k::SWORDMASTER => {
                let h: List<7> = self.hand[p].iter().copied().filter(|&t| !self.c(t).skill()).collect();
                if let Some(t) = self.pick(&h, |g, c| g.c(c).perm, true) {
                    self.discard(p, &[t])
                }
            }
            k::BLACKBOLT => self.pick_discard(o, Game::cost, false),
            k::MODOK => {
                let h = self.hand[p];
                self.discard(p, &h)
            }
            k::MOONKNIGHT => {
                for q in [p, o] {
                    let mut t = List::<7>::default();
                    for &h in self.hand[q].clone().iter() {
                        if self.cost(h) % 2 == 0 {
                            t.push(h)
                        }
                    }
                    if let Some(t) = self.any(&t) {
                        self.discard(q, &[t])
                    }
                }
            }
            k::GAMBIT => {
                let h = self.hand[p];
                if let Some(t) = self.any(&h) {
                    self.discard(p, &[t]);
                    if let Some(f) = self.any(&self.allies(o)) {
                        self.destroy(&[f]);
                    }
                }
            }
            k::GHOSTRIDER => {
                let pile = self.discarded[p].clone();
                if let Some(t) = self.any(&pile) {
                    self.place(t, l);
                }
            }
            k::HELA => {
                let mut costs: Vec<i64> = self.allies(p).iter().filter(|&&a| a != c).map(|&a| self.c(a).base).collect();
                costs.sort_unstable();
                costs.dedup();
                for _ in costs {
                    let pile = self.discarded[p].clone();
                    if let Some(t) = self.any(&pile) {
                        self.place_random(t);
                    }
                }
            }
            // déplacement
            k::CLOAK => self.cloak = (self.turn + 1, l as i32),
            k::GHOSTSPIDER => {
                if let Some(t) = self.last_in_play(p) {
                    self.move_to(t, l);
                }
            }
            k::AERO => {
                if let Some(t) = self.last_in_play(o) {
                    self.move_to(t, l);
                }
            }
            k::DRSTRANGE => {
                let pool: Vec<Id> = self.in_play().iter().copied().filter(|&a| self.c(a).p() == p && self.c(a).l() != l).collect();
                let pw: Vec<i64> = pool.iter().map(|&a| self.power(a)).collect();
                if let Some(&top) = pw.iter().max() {
                    for (i, &a) in pool.iter().enumerate() {
                        if pw[i] == top {
                            self.move_to(a, l);
                        }
                    }
                }
            }
            k::HEIMDALL => {
                for s in 1..3 {
                    for &a in self.revealed(s, p).iter() {
                        if a != c {
                            self.move_to(a, s - 1);
                        }
                    }
                }
            }
            k::MAGNETO => {
                let mut t: List<12> = self.allies(o).iter().copied().filter(|&a| matches!(self.c(a).base, 3 | 4) && self.c(a).l() != l).collect();
                self.rng.shuffle(&mut t);
                for &a in t.iter() {
                    self.move_to(a, l);
                }
            }
            k::POLARIS => {
                let t: List<12> = self.allies(o).iter().copied().filter(|&a| matches!(self.c(a).base, 1 | 2) && self.c(a).l() != l).collect();
                if let Some(t) = self.any(&t) {
                    self.move_to(t, l);
                }
            }
            k::JUGGERNAUT => {
                for &t in self.played_cards(o).iter() {
                    if self.c(t).loc == x.loc && self.on_board(t) {
                        self.m(t).displaced = !self.c(t).revealed; // ne compte plus comme « jouée ici »
                        self.move_random(t);
                    }
                }
            }
            k::GREENGOBLIN | k::HOBGOBLIN => {
                self.switch_side(c);
            }
            k::VIPER => {
                let t = self.others_here(c);
                if let Some(t) = self.pick(&t, Game::power, false) {
                    self.switch_side(t);
                }
            }
            k::HULKBUSTER => {
                if let Some(t) = self.any(&self.others_here(c)) {
                    self.buff(t, x.perm);
                    self.remove(c); // fusion : pas une destruction
                    self.absorb(t, c);
                    self.merged(t, c)
                }
            }
            // effets différés
            k::HAWKEYE | k::JESSICAJONES | k::RESCUE | k::ARROW => {
                let turn = self.turn as i8;
                let y = self.m(c);
                y.n = if y.mark == turn { y.n + 1 } else { 1 };
                y.mark = turn
            }
            k::GRAPPLEARROW | k::FORGE | k::SHURI | k::ZERO | k::IRONFIST => self.next_fx[p].push((x.t, l as i64)),
            k::PSYLOCKE => self.next_energy[p] += 1,
            k::SANDMAN => self.sandman = self.turn + 1,
            k::WAVE => self.wave = self.turn + 1,
            k::STORM => self.set_location(l, loc::FLOODING),
            k::MAGIK => {
                if self.turn <= 5 {
                    self.set_location(l, loc::LIMBO)
                }
            }
            k::SCARLETWITCH => self.random_location(l),
            // main et deck
            k::YONDU => {
                if let Some(low) = self.deck[o].iter().map(|&t| self.c(t).cost()).min() {
                    let pool: Vec<Id> = self.deck[o].iter().copied().filter(|&t| self.c(t).cost() == low).collect();
                    let t = self.rng.choice(&pool);
                    self.deck[o].retain(|&y| y != t);
                    self.banish(t)
                }
            }
            k::AGENT13 => {
                let d = self.random_card(None);
                self.create_in_hand(d, p)
            }
            k::AMERICACHAVEZ => {
                if let Some(&t) = self.deck[p].last() {
                    self.gain(t, 3)
                }
            }
            k::MORDO => {
                if let Some(&t) = self.deck[o].last() {
                    self.m(t).mordo = true
                }
            }
            k::CABLE => {
                if !self.deck[o].is_empty() && self.can_draw(p) {
                    let t = self.deck[o].pop().unwrap();
                    let y = self.m(t);
                    (y.owner, y.created) = (p as u8, true);
                    self.drawn(t);
                    self.to_hand(t)
                }
            }
            k::MANTIS => {
                let t: List<16> = self.played_cards(o).iter().copied().filter(|&t| self.c(t).loc == x.loc).collect();
                if let Some(t) = self.any(&t) {
                    {
                        let y = self.fresh_copy(t, p);
                        self.to_hand(y)
                    }
                }
            }
            k::WHITEQUEEN => {
                let h = self.hand[o];
                if let Some(t) = self.pick(&h, Game::cost, true) {
                    let y = self.copy_card(t, p);
                    self.to_hand(y)
                }
            }
            k::MOONGIRL => {
                for &t in self.hand[p].clone().iter() {
                    let y = self.copy_card(t, p);
                    self.to_hand(y)
                }
            }
            k::NAKIA => {
                for i in 0..self.hand[p].len() {
                    self.gain(self.hand[p][i], 1)
                }
            }
            k::BAST => {
                for i in 0..self.hand[p].len() {
                    if !self.c(self.hand[p][i]).skill() {
                        let y = self.m(self.hand[p][i]);
                        y.set_power(3, false)
                    }
                }
            }
            k::OKOYE => {
                for i in 0..self.deck[p].len() {
                    self.gain(self.deck[p][i], 1)
                }
            }
            k::SCORPION => {
                for &t in self.hand[o].clone().iter() {
                    self.buff(t, -1)
                }
            }
            k::ICEMAN => {
                let t: List<7> = self.hand[o].iter().copied().filter(|&t| self.c(t).cost() < 6).collect();
                if let Some(t) = self.any(&t) {
                    self.m(t).cost_mod += 1;
                    self.expose(t); // l'autre joueur, IA comprise, sait qu'elle est en main
                    let hand = [["ta main", "la main adverse"], ["la main du joueur 1", "la main du joueur 2"]][(self.cast == crate::engine::WATCHED) as usize][o];
                    self.say(format!("Iceman dévoile {} dans {hand} : +1 à son coût", self.name(t)))
                }
            }
            k::LEECH => {
                for i in 0..self.hand[o].len() {
                    let y = self.m(self.hand[o][i]);
                    y.silenced |= y.cost() >= 6
                }
            }
            k::SAURON => {
                for i in 0..self.deck[p].len() {
                    let y = self.m(self.deck[p][i]);
                    y.silenced |= y.is_ongoing()
                }
            }
            k::ZABU => {
                for i in 0..self.deck[p].len() {
                    let y = self.m(self.deck[p][i]);
                    y.cost_mod -= (y.base == 4) as i64
                }
            }
            k::MRNEGATIVE => {
                for i in 0..self.deck[p].len() {
                    let y = self.m(self.deck[p][i]);
                    let cost = y.cost();
                    (y.base, y.cost_mod) = (y.perm.max(0), 0);
                    y.set_power(cost, true)
                }
            }
            k::CRYSTAL => {
                self.draw(p);
                self.draw(o)
            }
            k::KORG => self.shuffle_in(k::ROCK, o, 1),
            k::ROCKSLIDE => self.shuffle_in(k::ROCK, o, 2),
            k::NICOMINORU => {
                self.next_spell(c, true);
                let s = self.c(c).spell;
                if self.trace.is_some() {
                    self.say(format!("{} prépare son sort : {}", self.name(c), SPELLS[s as usize - 1].1))
                }
                self.next_fx[p].push((x.t, s as i64 + 8 * c as i64))
            }
            k::CASSANDRANOVA => {
                let mut n = 0;
                for i in 0..self.deck[o].len() {
                    let y = self.m(self.deck[o][i]);
                    if !y.has(rule::NO_REDUCE) && !y.skill() {
                        y.perm -= 1;
                        y.cut += 1;
                        n += 1
                    }
                }
                if n > 0 {
                    self.thief(c)
                }
                self.buff(c, n)
            }
            k::JANEFOSTER => {
                let mut zero = vec![];
                for t in self.deck[p].clone() {
                    if self.cost(t) == 0 {
                        zero.push(t)
                    }
                }
                for t in zero {
                    if self.can_draw(p) {
                        self.deck[p].retain(|&y| y != t);
                        self.hand[p].push(t);
                        self.drawn(t)
                    }
                }
                self.dirty = true
            }
            // cartes du moment
            k::DOCTORDOOMDOOMSDAY => {
                let before = self.allies(p); // il ne peut pas copier une carte ajoutée par cette Révélation
                let v: List<12> = self.allies(p).iter().copied().filter(|&a| {
                    let y = self.c(a);
                    a != c && !y.silenced && y.t != x.t && DEFS[y.t as usize].on_reveal
                }).collect();
                if let Some(a) = self.pick(&v, |g, c| g.c(c).base, true) {
                    self.run_text(c, *self.c(a))
                }
                let v: List<12> = self.allies(self.c(c).p()).iter().copied().filter(|&a| a != c && self.c(a).is_ongoing() && before.contains(&a)).collect();
                if self.on_board(c) {
                    if let Some(a) = self.pick(&v, |g, c| g.c(c).base, true) {
                        self.take_text(c, self.c(a).t);
                        self.dirty = true
                    }
                }
            }
            k::IRONLAD => {
                if let Some(y) = self.deck[p].last().map(|&t| *self.c(t)) {
                    if !y.silenced && y.t != x.t {
                        self.run_text(c, y)
                    }
                }
            }
            k::SURGE => self.surge(p),
            k::ARTHURPENDRAGON => self.spawn(k::EXCALIBUR, p, l, None),
            k::ANTIPOLARMAGNETO => {
                for s in Self::elsewhere(l) {
                    self.from_hand(p, s, |x| matches!(x.base, 3 | 4))
                }
            }
            k::DRAGONLORD => self.from_hand(p, l, |_| true),
            k::SHADOWKING => {
                for &a in self.here(l).iter() {
                    let v = DEFS[self.c(a).d as usize].power;
                    self.m(a).set_power(v, true)
                }
                self.dirty = true
            }
            k::GRANDMASTER => {
                let t: List<4> = self.others_here(c).iter().copied().filter(|&a| {
                    let y = self.c(a);
                    !y.silenced && y.t != k::GRANDMASTER && DEFS[y.t as usize].on_reveal
                }).collect();
                if let Some(t) = self.any(&t) {
                    if self.c(t).loc == 1 || self.move_to(t, 1) {
                        self.replays(c, t);
                        self.trigger_reveal(t)
                    }
                }
            }
            k::PSYLOCKEFF => {
                for &t in self.hand[p].clone().iter() {
                    if x.quick == self.turn || self.cost(t) >= 5 {
                        self.m(t).cost_mod -= 1
                    }
                }
            }
            k::COSMICGHOSTRIDER => {
                for &t in self.front_foes(l, o).iter() {
                    self.m(t).silenced = true
                }
                self.dirty = true
            }
            k::FINFANGFOOM => {
                if let Some(t) = self.any(&self.front_foes(l, o)) {
                    let v = self.power(t);
                    self.buff(c, v)
                }
            }
            k::JANEFOSTERFF => {
                let mut pool: List<24> = self.in_play().iter().copied().filter(|&a| a != c).collect();
                let n = pool.len().min(4);
                self.rng.sample(&mut pool, n);
                for &a in &pool[..n] {
                    self.buff(a, if self.c(a).p() == p { 1 } else { -1 })
                }
                if x.quick == self.turn {
                    for &a in &pool[..n] {
                        if self.c(a).p() == p {
                            self.buff(a, 1)
                        }
                    }
                }
            }
            k::REDWOLFFF => {
                self.buff(c, self.hand[p].len() as i64);
                if x.quick == self.turn {
                    for i in 0..self.hand[p].len() {
                        self.gain(self.hand[p][i], 1)
                    }
                }
            }
            k::SAGE => {
                let mut v: Vec<i64> = self.here(l).iter().copied().filter(|&a| a != c).map(|a| self.power(a)).collect();
                v.sort_unstable();
                v.dedup();
                self.buff(c, 2 * v.len() as i64)
            }
            k::GWENPOOL => {
                for _ in 0..3 {
                    let h = self.hand[p];
                    if let Some(t) = self.any(&h) {
                        self.gain(t, 2)
                    }
                }
            }
            k::GALACTUS => {
                if self.board[l][p].len() == 1 && self.margin(l, p) > 0 {
                    self.destroy_others(l)
                }
            }
            k::SPIDERMAN => {
                if self.move_random(c) {
                    let t = self.revealed(l, o);
                    if let Some(t) = self.any(&t) {
                        self.move_to(t, self.c(c).l());
                    }
                }
            }
            k::REDGUARDIAN => {
                let t = self.revealed(l, o);
                if let Some(t) = self.pick(&t, |g, c| g.power(c), false) {
                    self.buff(t, -2);
                    self.m(t).silenced = true;
                    self.dirty = true
                }
            }
            k::BARONZEMO => {
                if self.can_add(l, p) {
                    let d = self.deck[o].clone();
                    if let Some(t) = self.pick(&d, |g, c| g.c(c).cost(), false) {
                        self.deck[o].retain(|&y| y != t);
                        self.m(t).owner = p as u8;
                        self.place(t, l);
                        self.trigger_reveal(t)
                    }
                }
            }
            // cartes des decks de décembre 2026
            k::FASTBALL => {
                if let Some(t) = self.ally(c, true) {
                    let v = self.power(t).max(0);
                    if !self.destroy(&[t]).is_empty() {
                        let f: List<4> = self.revealed(l, o).iter().copied().filter(|&a| !self.c(a).skill()).collect();
                        if let Some(t) = self.any(&f) {
                            self.buff(t, -v)
                        }
                    }
                }
            }
            k::ADAMANTIUM => {
                let pile: Vec<Id> = self.grave[p].iter().copied().filter(|&t| !self.c(t).skill()).collect();
                if self.c(c).skill() {
                    self.dispel(c) // banni d'abord : libère sa place, et Wong ne le répète pas
                }
                if let Some(t) = self.pick(&pile, |g, c| g.c(c).perm, true) {
                    if self.can_add(l, p) {
                        self.grave[p].retain(|&y| y != t);
                        let y = self.m(t);
                        (y.perm, y.times) = ((y.perm * 2).min(CAP), (y.times * 2).min(CAP));
                        self.place(t, l);
                    }
                }
            }
            k::WINGBEAT => {
                if let Some(&t) = self.hand[p].first() {
                    if self.cost(t) >= 5 {
                        self.m(t).cost_mod -= 1
                    }
                    self.gain(t, 2)
                }
            }
            k::ZOMBIEGALACTI => {
                let me = *self.c(c);
                for t in (p * 12) as Id..(p * 12 + 12) as Id {
                    let y = *self.c(t);
                    if y.chosen && t != c && y.p() == p && (self.hand[p].contains(&t) || self.deck[p].contains(&t) || self.on_board(t)) {
                        let y = self.m(t);
                        (y.d, y.t, y.perm, y.base, y.cost_mod, y.silenced, y.cut) = (me.d, me.d, me.perm, me.base, me.cost_mod, false, 0);
                        (y.root, y.times) = (me.root, me.times)
                    }
                }
                self.dirty = true
            }
            k::CORVUSGLAIVE => {
                let mut h: Vec<Id> = self.hand[p].iter().copied().collect();
                let n = h.len().min(2);
                self.rng.sample(&mut h, n);
                self.discard(p, &h[..n]);
                if n == 2 {
                    self.max_energy[p] += 1
                }
            }
            k::KHONSHU | k::KHONSHUWAXING | k::KHONSHUFULL => {
                let pile: Vec<Id> = self.discarded[p].iter().copied().filter(|&t| !self.c(t).skill()).collect();
                let ls: List<3> = Self::elsewhere(l).filter(|&s| self.can_add(s, p)).map(|s| s as u16).collect();
                if !pile.is_empty() && !ls.is_empty() {
                    let t = self.rng.choice(&pile);
                    let s = self.rng.choice(&ls);
                    if self.place(t, s as usize) {
                        let v = match x.t { k::KHONSHU => 5, k::KHONSHUWAXING => 8, _ => 12 };
                        self.m(t).set_power(v, false)
                    }
                }
            }
            k::PHASTOS => {
                for i in 0..self.deck[p].len() {
                    let t = self.deck[p][i];
                    if self.rng.below(2) == 1 {
                        self.gain(t, 2)
                    } else {
                        self.m(t).cost_mod -= 1
                    }
                }
            }
            k::MASTERMOLD => {
                self.create_in_hand(k::SENTINEL, o);
                self.create_in_hand(k::SENTINEL, o)
            }
            k::SAMWILSON => {
                let ls: List<3> = Self::elsewhere(l).filter(|&s| self.can_add(s, p)).map(|s| s as u16).collect();
                if let Some(s) = self.any(&ls) {
                    self.spawn(k::CAPSSHIELD, p, s as usize, None)
                }
            }
            k::STEGRON => {
                let f = self.revealed(l, o);
                if l < 2 {
                    if let Some(t) = self.any(&f) {
                        self.move_to(t, l + 1);
                    }
                }
            }
            k::FNCARNAGE => {
                if l < 2 {
                    for &t in self.others_here(c).iter() {
                        if self.move_to(t, l + 1) {
                            self.buff(c, 2)
                        }
                    }
                }
            }
            k::PRODIGY => {
                let side = self.board[l][p];
                let i = side.iter().position(|&a| a == c).unwrap();
                if i >= 2 {
                    let y = *self.c(side[i - 2]);
                    if y.revealed && !y.silenced && y.t != x.t {
                        self.run_text(c, y)
                    }
                }
            }
            k::LADYBULLSEYE => self.afflict(o, 1 + self.energy[p].max(0) as usize),
            k::LUNASNOW => {
                self.spawn(k::ICECUBE, 0, l, None);
                self.spawn(k::ICECUBE, 1, l, None)
            }
            k::EVOWASP => self.some(&self.foes_here(c), 1, -1),
            k::EVOTHING => self.some(&self.foes_here(c), 3, -1),
            k::EVOSHOCKER => {
                if !self.hand[p].is_empty() {
                    let t = self.hand[p][0];
                    self.m(t).cost_mod -= 1;
                    self.dirty = true
                }
            }
            k::LEGION => {
                let key = self.locs[l];
                for s in 0..3 {
                    if s != l && !self.gone(s) {
                        self.set_location(s, key)
                    }
                }
            }
            k::GAMBITSHANG => {
                let side = self.board[l][p];
                let i = side.iter().position(|&a| a == c).unwrap();
                if i >= 2 {
                    let f = side[i - 2];
                    if self.c(f).revealed {
                        let v = (self.power(f) - self.power(c)).max(0);
                        self.buff(c, v)
                    }
                    return;
                }
                for _ in 0..6 {
                    let pool: Vec<Id> = self.deck[p].iter().copied().filter(|&t| self.c(t).cost() > 0).collect();
                    if let Some(t) = self.any(&pool) {
                        self.m(t).cost_mod -= 1
                    }
                }
            }
            k::THANOSFF => {
                let shots = std::mem::take(&mut self.shots[p]);
                for &s in shots.iter() {
                    if self.trace.is_some() {
                        self.say(format!("Thanos utilise le tir {}", SHOTS[s as usize]))
                    }
                    match s {
                        0 => {
                            self.buff(c, 1);
                            self.m(c).mark = self.turn as i8
                        }
                        1 => self.draw(p),
                        2 => {
                            if let Some(t) = self.pick(&self.others_here(c), |g, c| g.c(c).cost(), false) {
                                if self.can_add(l, p) {
                                    let y = self.copy_card(t, p);
                                    self.place(y, l);
                                }
                            }
                        }
                        3 => self.buff(c, 3),
                        4 => {
                            for &t in self.hand[p].clone().iter() {
                                self.m(t).cost_mod -= 1
                            }
                        }
                        _ => {
                            if let Some(t) = self.pick(&self.foes_here(c), |g, c| g.power(c), false) {
                                self.destroy(&[t]);
                            }
                        }
                    }
                }
            }
            k::SPACESTONE => {
                if let Some(i) = self.deck[p].iter().rposition(|&t| self.c(t).d == k::THANOS) {
                    self.draw_at(p, i)
                }
            }
            k::MINDSTONE => {
                for _ in 0..2 {
                    if let Some(i) = self.deck[p].iter().rposition(|&t| STONES.contains(&self.c(t).d)) {
                        self.draw_at(p, i)
                    }
                }
            }
            k::REALITYSTONE => self.random_location(l),
            k::TIMESTONE => {
                self.draw(p);
                for t in (p * 12) as Id..(p * 12 + 12) as Id {
                    if self.c(t).d == k::THANOS {
                        self.m(t).cost_mod -= 1;
                        self.dirty = true
                    }
                }
            }
            k::SOULSTONE => self.draw(p),
            k::BLOB => {
                let mut v = 0;
                while v < 13 {
                    let Some(t) = self.deck[p].pop() else { break }; // depuis le dessus du deck
                    v += self.c(t).perm;
                    self.absorb(c, t)
                }
                self.buff(c, v)
            }
            k::KAHHORI => {
                let v: List<12> = self.allies(p).iter().copied().filter(|&a| a != c).collect();
                if !v.is_empty() {
                    for _ in 0..self.hand[p].len() {
                        let t = self.rng.choice(&v);
                        self.buff(t, 1)
                    }
                }
            }
            // sorts
            k::FLAMESFALTINE => self.some(&self.foes_here(c), 1, -3),
            k::OMNIVERSAL => {
                self.random_location(l);
                for &a in self.allies(p).iter() {
                    if self.c(a).d == k::MERLIN {
                        self.buff(a, 1)
                    }
                }
            }
            k::ONCEANDFUTURE => {
                if let Some(t) = self.ally(c, false) {
                    self.remove(t);
                    let y = self.m(t);
                    (y.loc, y.revealed, y.moved, y.displaced, y.used, y.shown) = (-1, false, false, false, false, false);
                    let i = self.rng.below(self.deck[p].len() + 1);
                    self.deck[p].insert(i, t);
                    self.next_energy[p] += 2
                }
            }
            k::POLYMORPH => {
                if let Some(t) = self.ally(c, false) {
                    let pool: Vec<u16> = POOL.iter().copied().filter(|&d| DEFS[d as usize].cost == self.c(t).base + 1 && rules(d) & rule::SKILL == 0).collect();
                    if !pool.is_empty() {
                        let d = self.rng.choice(&pool);
                        self.transform(t, d)
                    }
                }
            }
            k::FLIGHTHARNESS => {
                if let Some(t) = self.ally(c, true) {
                    self.buff(t, 1);
                    if self.c(t).loc < 2 {
                        self.move_to(t, self.c(t).l() + 1);
                    }
                }
            }
            k::REMOTEMINES => {
                let f: List<4> = self.revealed(l, o).iter().copied().filter(|&a| !self.c(a).skill()).collect();
                if let Some(a) = self.pick(&f, |g, c| g.power(c), true) {
                    let f: List<4> = f.iter().copied().filter(|&t| t != a).collect();
                    let b = self.pick(&f, |g, c| g.power(c), true);
                    self.buff(a, -2);
                    if let Some(b) = b {
                        self.buff(b, -2)
                    }
                }
            }
            k::VIBROSHOCK => {
                if let Some(t) = self.ally(c, true) {
                    self.buff(t, 2)
                }
                self.next_energy[p] += 1
            }
            k::PROWLER => {
                let mut v = [k::FLIGHTHARNESS, k::REMOTEMINES, k::VIBROSHOCK];
                self.rng.sample(&mut v, 2);
                for &d in &v[..2] {
                    let y = self.created(d, p);
                    if self.moved_turn == self.turn - 1 {
                        self.m(y).cost_mod = -self.c(y).base
                    }
                    self.to_hand(y)
                }
            }
            k::TERRAX => {
                for l in 0..3 {
                    let m = self.margin(l, 0);
                    if m != 0 {
                        self.shuffle_in(k::ROCK, (m > 0) as usize, 1)
                    }
                }
            }
            // copie de texte
            k::MYSTIQUE => {
                if let Some(t) = self.last_in_play(p).filter(|&t| self.c(t).is_ongoing()) {
                    self.take_text(c, self.c(t).t);
                    self.dirty = true
                }
            }
            k::ABSORBINGMAN => {
                if let Some(t) = self.last_in_play(p).map(|t| *self.c(t)) {
                    if !t.silenced && DEFS[t.t as usize].on_reveal && t.t != x.t {
                        self.run_text(c, t)
                    }
                }
            }
            k::ROGUE => {
                let t: List<4> = self.foes_here(c).iter().copied().filter(|&t| self.c(t).is_ongoing()).collect();
                if let Some(t) = self.any(&t) {
                    self.take_text(c, self.c(t).t);
                    self.m(t).silenced = true;
                    self.dirty = true
                }
            }
            // objectifs, vol de puissance, fusions, cartes créées
            k::CELESTIAL => {
                let v: List<12> = (0..3).flat_map(|s| self.board[s][p].iter().copied().take(2)).filter(|&t| t != c && self.c(t).revealed && !self.c(t).skill()).collect();
                if let Some(t) = self.pick(&v, |g, c| g.power(c), false) {
                    self.swap_deck(t, "Apocalypse", -99)
                }
            }
            k::BEHEMOTH => {
                if let Some(t) = self.any(&self.front_foes(l, o)) {
                    let v = self.power(t).max(0);
                    self.steal(c, &[t], v)
                }
            }
            k::SILVERSABLE => {
                if let Some(&t) = self.people(&self.deck[o]).last() {
                    self.steal(c, &[t], 2)
                }
            }
            k::LAUFEY => {
                let v: Vec<Id> = self.here(l).iter().copied().filter(|&t| t != c).collect();
                self.steal(c, &v, 1)
            }
            k::DRAGONMOON => {
                let mut v = vec![];
                for q in 0..2 {
                    for t in self.people(&self.hand[q]) {
                        if self.cost(t) % 2 == 0 {
                            v.push(t)
                        }
                    }
                }
                self.steal(c, &v, 1)
            }
            k::VAMPENCHANTRESS => {
                let f = self.foes_here(c);
                if !f.is_empty() {
                    let mut costs: Vec<i64> = self.allies(p).iter().filter(|&&a| a != c).map(|&a| self.c(a).base).collect();
                    costs.sort_unstable();
                    costs.dedup();
                    let v: Vec<Id> = costs.iter().map(|_| self.rng.choice(&f)).collect();
                    self.steal(c, &v, 1)
                }
            }
            k::VAMPSPEAR => {
                let pool = self.people(&self.hand[o]);
                let a = self.allies(p).iter().copied().find(|&a| self.c(a).d == k::VAMPKILLMONGER);
                if let (Some(a), false) = (a, pool.is_empty()) {
                    let t = self.rng.choice(&pool);
                    self.steal(a, &[t], 2)
                }
            }
            k::MANSPIDER => {
                if let Some(t) = self.last_in_play(p).filter(|&t| t != c && self.c(t).p() == p) {
                    self.swallow(c, t)
                }
            }
            k::PENIPARKER => self.create_in_hand(k::SPDR, p),
            k::DJINN => self.next_energy[p] += 2,
            k::PIZZASLICE | k::CHIMICHANGA => {
                if let Some(t) = self.any(&self.others_here(c)) {
                    self.remove(c);
                    self.absorb(t, c);
                    self.buff(t, x.perm);
                    self.merged(t, c)
                }
            }
            k::SPDR => {
                if let Some(t) = self.any(&self.others_here(c)) {
                    self.remove(c);
                    self.absorb(t, c);
                    self.buff(t, x.perm);
                    if self.c(t).roam >= 0 {
                        self.m(t).roam = self.turn as i8 + 1
                    }
                    self.merged(t, c)
                }
            }
            k::PHOENIXFORCE => {
                let pile = self.people(&self.grave[p]);
                if !pile.is_empty() && self.can_swap(l, p) {
                    let t = self.rng.choice(&pile);
                    self.remove(c); // libère sa place, et Wong ne la répète pas
                    self.grave[p].retain(|&y| y != t);
                    self.place(t, l);
                    self.m(t).roam = -1;
                    self.absorb(t, c);
                    self.buff(t, x.perm);
                    self.merged(t, c)
                }
            }
            k::THOR => self.shuffle_in(k::MJOLNIR, p, 1),
            k::BETARAY => self.shuffle_in(k::STORMBREAKER, p, 1),
            k::MJOLNIR | k::STORMBREAKER => {
                for &a in self.allies(p).iter() {
                    if x.t == k::MJOLNIR && self.c(a).d == k::THOR {
                        self.buff(a, 7)
                    }
                    if x.t == k::STORMBREAKER && self.c(a).d == k::BETARAY {
                        self.double(a)
                    }
                }
            }
            k::KARENPAGE => {
                for cost in 1..4 {
                    let v: List<12> = self.allies(p).iter().copied().filter(|&a| a != c && self.c(a).base == cost).collect();
                    if let Some(t) = self.any(&v) {
                        self.buff(t, 2)
                    }
                }
            }
            k::ROGUESCION => {
                let h = self.people(&self.hand[o]);
                if let Some(t) = self.pick(&h, Game::cost, true) {
                    if !self.c(t).silenced {
                        self.m(t).silenced = true;
                        self.run_text(c, *self.c(t))
                    }
                }
            }
            k::KNIGHTSVOW => {
                let h = self.people(&self.hand[p]);
                let costs: Vec<i64> = h.iter().map(|&t| self.cost(t)).collect();
                let part = |big: bool| h.iter().zip(&costs).filter(|y| (*y.1 >= 4) == big).map(|y| *y.0).collect::<Vec<Id>>();
                if let Some(t) = self.any(&part(true)) {
                    self.m(t).cost_mod -= 1;
                    self.dirty = true
                }
                if let Some(t) = self.any(&part(false)) {
                    self.gain(t, 3)
                }
            }
            k::INCURSION => {
                self.random_location(l);
                self.loose = (self.turn + 1, l as i32)
            }
            k::ELECTRO => self.max_energy[p] += 1,
            k::DESTROYER => {
                let v: Vec<Id> = self.allies(p).iter().copied().filter(|&a| self.c(a).loc != x.loc).collect();
                self.destroy(&v);
            }
            k::SELENE => {
                for q in [p, o] {
                    let h = self.people(&self.hand[q]);
                    if let Some(t) = self.pick(&h, |g, c| g.c(c).perm, false) {
                        self.buff(t, -3)
                    }
                }
            }
            k::VALKYRIE => {
                for &a in self.here(l).iter() {
                    let y = self.m(a);
                    if y.perm < 3 || !y.has(rule::NO_REDUCE) {
                        y.set_power(3, false)
                    }
                }
                self.dirty = true
            }
            k::BEAST => {
                for &a in self.others_here(c).iter() {
                    if self.bounce(a) {
                        self.m(a).less = self.turn as i8 + 1
                    }
                }
            }
            k::FALCON => {
                for &a in self.allies(p).iter() {
                    if a != c && self.c(a).base == 1 {
                        self.bounce(a);
                    }
                }
            }
            k::HITMONKEY => {
                let n = self.played_cards(p).iter().filter(|&&t| t != c).count();
                self.buff(c, 2 * n as i64)
            }
            k::HOOD => self.create_in_hand(k::DEMON, p),
            k::ANNIHILUS => {
                let mut v = vec![];
                for &a in self.allies(p).iter() {
                    if a != c && self.power(a) < 0 && !self.switch_side(a) {
                        v.push(a)
                    }
                }
                self.destroy(&v);
            }
            k::SENTRY => self.spawn(k::VOID, p, 2, None),
            k::GLADIATOR => {
                let pool = self.people(&self.deck[o]);
                if !pool.is_empty() && self.can_add(l, o) {
                    let t = self.rng.choice(&pool);
                    self.deck[o].retain(|&y| y != t);
                    self.place(t, l);
                    if self.power(t) < self.power(c) {
                        self.destroy(&[t]);
                    }
                }
            }
            k::MISERY => {
                // seules les cartes dont elle rejoue l'effet sont détruites
                let mut v: List<4> = List::default();
                for &a in self.others_here(c).iter() {
                    if self.c(a).t != k::MISERY && self.replays(c, a) {
                        v.push(a);
                        self.trigger_reveal(a)
                    }
                }
                let v: Vec<Id> = v.iter().copied().filter(|&a| self.on_board(a) && self.c(a).p() == p).collect();
                self.destroy(&v);
            }
            k::MAXIMUS => {
                self.draw(o);
                self.draw(o)
            }
            k::ALIOTH => {
                for t in self.people(&self.board[l][o]) {
                    if !self.c(t).revealed {
                        self.m(t).silenced = true
                    }
                }
            }
            // cartes endormies, Horde, défausse et destruction
            k::SUPERGIANT => self.veil = self.turn + 1,
            k::IRONPATRIOT => {
                let v: Vec<u16> = POOL.iter().copied().filter(|&d| DEFS[d as usize].cost >= 4).collect();
                let d = self.rng.choice(&v);
                let t = self.created(d, p);
                (self.m(t).due, self.m(t).spot) = (self.turn as i8 + 1, l as u8);
                self.to_hand(t)
            }
            k::MARIAHILL => {
                let d = self.random_card(Some(2));
                self.create_in_hand(d, p)
            }
            k::MALEKITH => {
                let pool: Vec<Id> = self.deck[p].iter().copied().filter(|&t| self.c(t).base <= 3).collect();
                if !pool.is_empty() && self.can_add(l, p) {
                    let t = self.rng.choice(&pool);
                    self.deck[p].retain(|&y| y != t);
                    self.m(t).loc = l as i8;
                    self.board[l][p].push(t);
                    self.asleep.push((t, false));
                    self.dirty = true;
                    self.say(format!("Malekith pose une carte cachée jusqu'à la fin sur @{}@", self.locs[l]))
                }
            }
            k::THEHUNGER => {
                self.horde(p, 3, x.l());
            }
            k::ZOMBIEGIANT => {
                if let Some(t) = self.horde(p, 2, x.l()) {
                    let v = self.power(t).max(0);
                    self.buff(c, v)
                }
            }
            k::ZOMBIEREED => {
                self.horde(p, 2, x.l());
            }
            k::BLINK => {
                // relancée alors qu'elle est la dernière carte jouée, elle s'échange elle-même
                if let Some(t) = self.last_in_play(p).filter(|&t| self.c(t).p() == p) {
                    self.swap_deck(t, "Blink", self.c(t).base)
                }
            }
            k::DAKEN => self.create_in_hand(k::SHARD, p),
            k::TOXIN => {
                let mut n = 0;
                for &a in self.others_here(c).iter() {
                    n += self.bounce(a) as i64
                }
                self.buff(c, 2 * n)
            }
            k::FRIGGA => {
                // relancée (Misery, Odin), elle est elle-même la dernière carte jouée : elle se copie
                if let Some(t) = self.last_in_play(p) {
                    let y = self.copy_card(t, p);
                    self.to_hand(y)
                }
            }
            k::LINLIE => {
                let ls: List<3> = Self::elsewhere(l).filter(|&s| self.can_add(s, p)).map(|s| s as u16).collect();
                if let Some(s) = self.any(&ls) {
                    self.spawn(k::FUXI, p, s as usize, None)
                }
            }
            k::SHANNA => {
                let v: Vec<u16> = POOL.iter().copied().filter(|&d| DEFS[d as usize].cost == 1 && rules(d) & rule::SKILL == 0).collect();
                let mut new = vec![];
                for s in 0..3 {
                    let d = self.rng.choice(&v);
                    new.extend(self.add_new(d, p, s, None))
                }
                for t in new {
                    self.trigger_reveal(t) // de gauche à droite
                }
            }
            k::GILGAMESH => {
                let mut n = 0;
                for &a in self.allies(p).iter() {
                    n += (a != c && self.power(a) > DEFS[self.c(a).d as usize].power) as i64
                }
                self.buff(c, n)
            }
            k::VIRUS => {
                for &a in self.others_here(c).iter() {
                    let y = self.m(a);
                    (y.t, y.silenced) = (k::INFECTION, false)
                }
                self.dirty = true;
                self.create_in_hand(x.d, p)
            }
            k::SHADOWDD => self.shuffle_in(k::DEMON, p, 3),
            k::DEAFENING => {
                let v: Vec<Id> = self.foes_here(c).iter().copied().filter(|&t| self.c(t).base <= 3).collect();
                if let Some(t) = self.any(&v) {
                    self.m(t).silenced = true;
                    self.dirty = true
                }
            }
            // classiques, flèches, lieux, cartes créées
            k::LEADER => {
                let mut v = vec![];
                for &t in self.played_cards(o).iter() {
                    if self.on_board(t) && !self.c(t).skill() {
                        v.push((t, self.power(t)))
                    }
                }
                let top = v.iter().map(|x| x.1).max().unwrap_or(0);
                for (t, _) in v.into_iter().filter(|x| x.1 == top) {
                    let y = self.copy_card(t, p);
                    if self.on_board(t) && self.place(y, self.c(t).l()) {
                        self.trigger_reveal(y)
                    }
                }
            }
            k::MORPH => {
                let h = self.people(&self.hand[o]);
                if let Some(t) = self.any(&h) {
                    let y = *self.c(t);
                    self.become_copy(c, t);
                    if DEFS[y.t as usize].on_reveal && !y.silenced && self.nest() {
                        self.on_reveal(c); // puis fait la Révélation de la carte copiée
                        self.unnest()
                    }
                }
            }
            k::MYSTERIO => {
                let ls: List<3> = Self::elsewhere(l).filter(|&s| self.can_add(s, p)).map(|s| s as u16).collect();
                if let Some(s) = self.any(&ls) {
                    self.spawn(k::ILLUSION, p, s as usize, None)
                }
            }
            k::NICKFURY => {
                for _ in 0..3 {
                    let d = self.random_card(Some(6));
                    self.create_in_hand(d, p)
                }
            }
            k::QUAKE => {
                let (a, b) = ([1, 0, 0][l], [2, 2, 1][l]);
                if !self.gone(a) && !self.gone(b) {
                    // seuls les lieux bougent, pas les cartes
                    self.locs.swap(a, b);
                    self.open.swap(a, b);
                    self.loc_mark.swap(a, b);
                    self.loc_used.swap(a, b);
                    self.dirty = true;
                    self.say("Les deux autres lieux échangent leur place".into())
                }
            }
            k::RHINO => self.spawn(k::ROCK, p, l, None),
            k::SILVERSAMURAI => {
                for q in [p, o] {
                    let h = self.people(&self.hand[q]);
                    if let Some(t) = self.pick(&h, |g, c| g.c(c).perm, false) {
                        self.discard(q, &[t])
                    }
                }
            }
            k::YELLOWJACKET => {
                for &a in self.others_here(c).iter() {
                    self.buff(a, -1)
                }
            }
            k::ARES => {
                let [mine, theirs] = [p, o].map(|q| self.deck[q].iter().rev().take(3).map(|&t| self.c(t).perm).sum::<i64>());
                if mine > theirs {
                    self.buff(c, 6)
                }
            }
            k::NAMORA => {
                for s in Self::elsewhere(l) {
                    if let [a] = self.board[s][p][..] {
                        if self.c(a).revealed {
                            self.buff(a, 5)
                        }
                    }
                }
            }
            k::WICCAN => {
                if self.full_turns[p] >= self.turn as i64 - 1 {
                    self.max_energy[p] += 2
                }
            }
            k::COULSON => {
                for cost in [4, 5] {
                    let d = self.random_card(Some(cost));
                    self.create_in_hand(d, p)
                }
            }
            k::KATEBISHOP => {
                let mut v = [k::ARROW, k::ACIDARROW, k::GRAPPLEARROW, k::PYMARROW];
                self.rng.sample(&mut v, 2);
                self.create_in_hand(v[0], p);
                self.create_in_hand(v[1], p)
            }
            k::ACIDARROW => {
                self.switch_side(c);
            }
            k::LOKI => {
                let start = o * 12;
                let mut new: Vec<Id> = (start..start + 12).map(|i| {
                    let y = self.created(self.cards[i].d, p);
                    self.m(y).cost_mod = -1;
                    y
                }).collect();
                self.rng.shuffle(&mut new);
                self.deck[p] = new;
                self.dirty = true
            }
            k::MIRAGE => {
                let h = self.people(&self.hand[o]);
                if let Some(t) = self.pick(&h, Game::cost, false) {
                    let y = self.copy_card(t, p);
                    self.to_hand(y);
                    if self.hand[p].contains(&y) {
                        self.gain(y, 2)
                    }
                }
            }
            k::PIXIE => {
                let v: Vec<Id> = self.deck[p].iter().copied().filter(|&t| !self.c(t).created).collect();
                let mut costs: Vec<i64> = v.iter().map(|&t| self.c(t).base).collect();
                self.rng.shuffle(&mut costs);
                for (&t, &x) in v.iter().zip(&costs) {
                    self.m(t).base = x
                }
                self.dirty = true
            }
            k::SERSI => {
                for &a in self.others_here(c).iter() {
                    let cost = self.c(a).base + 1;
                    let pool: Vec<u16> = POOL.iter().copied().filter(|&d| DEFS[d as usize].cost == cost && rules(d) & rule::SKILL == 0).collect();
                    if !pool.is_empty() {
                        let d = self.rng.choice(&pool);
                        self.transform(a, d)
                    }
                }
            }
            k::VALENTINA => {
                let d = self.random_card(Some(6));
                let y = self.created(d, p);
                self.m(y).cost_mod = -2;
                self.to_hand(y);
                if self.hand[p].contains(&y) {
                    self.buff(y, -2)
                }
            }
            k::ANTIVENOM => {
                if let Some(&t) = self.deck[p].last() {
                    let y = self.m(t);
                    y.cost_mod = -y.base;
                    y.set_power(0, true);
                    self.dirty = true
                }
            }
            k::CANNONBALL => {
                if let Some(t) = self.pick(&self.revealed(l, o), |g, c| g.power(c), true) {
                    if !self.move_random(t) && !self.destroy(&[t]).is_empty() {
                        self.spawn(k::ROCK, o, l, None)
                    }
                }
            }
            k::SNOWGUARD => {
                self.create_in_hand(k::SNOWHAWK, p);
                self.create_in_hand(k::SNOWBEAR, p)
            }
            k::SNOWHAWK => {
                self.mute = self.turn + 1;
                self.dirty = true
            }
            k::SNOWBEAR => {
                if self.live(l) {
                    self.under(By::Loc(l), |g| g.loc_open(l)) // seulement l'effet d'arrivée du lieu
                }
            }
            k::WHITEWIDOW => self.spawn(k::WIDOWSKISS, o, l, None),
            k::MERLINAVALON => self.create_in_hand(k::GRANDDESIGN, p),
            k::GRANDDESIGN => {
                for s in Self::elsewhere(l) {
                    let v = self.people(&self.revealed(s, p));
                    if let Some(t) = self.any(&v) {
                        self.buff(t, 5)
                    }
                }
            }
            k::REEDBEAST => {
                if self.front(c) {
                    let v: Vec<u16> = POOL.iter().copied().filter(|&d| rules(d) & rule::SKILL == 0).collect();
                    let d = self.rng.choice(&v);
                    let y = self.created(d, p);
                    self.to_hand(y);
                    if self.hand[p].contains(&y) {
                        self.gain(y, 3)
                    }
                }
            }
            k::VAMPCHAVEZ => {
                let n = (0..3).filter(|&s| self.margin(s, p) > 0).count() as i64;
                if let (true, Some(&t)) = (n > 0, self.people(&self.deck[o]).last()) {
                    self.steal(c, &[t], n)
                }
            }
            k::ZOMBIENOVA => {
                self.horde(p, 3, x.l());
            }
            k::ZOMBIEVENOM => {
                if let Some(&t) = self.others_here(c).first() {
                    self.destroy(&[t]);
                }
            }
            k::KLUH => {
                for q in [p, o] {
                    let mut v: Vec<i64> = self.allies(q).iter().map(|&a| self.c(a).base).collect();
                    v.sort_unstable();
                    v.dedup();
                    for _ in 0..v.len() {
                        let h = self.hand[q];
                        if let Some(t) = self.any(&h) {
                            self.m(t).cost_mod -= 1
                        }
                    }
                }
                self.dirty = true
            }
            // Dormammu, Agamotto, renforts de la main
            k::TOMBSTONE => {
                let mut v = vec![];
                for s in Self::elsewhere(l) {
                    let r = self.revealed(s, p);
                    v.extend(self.pick(&r, |g, c| g.power(c), false))
                }
                self.destroy(&v);
            }
            k::RITUAL1 => {
                let (pile, d) = (self.people(&self.grave[p]), self.own(p, k::DORMAMMU));
                if let (Some(t), Some(d)) = (self.pick(&pile, |g, c| g.c(c).perm, true), d) {
                    if d != t {
                        self.grave[p].retain(|&y| y != t);
                        let v = self.c(t).perm;
                        self.buff(d, v);
                        self.absorb(d, t);
                        self.merged(d, t);
                        self.create_in_hand(k::RITUAL2, p)
                    }
                }
            }
            k::RITUAL2 => {
                if let Some(d) = self.own(p, k::DORMAMMU) {
                    let v: Vec<Id> = self.here(l).iter().copied().filter(|&t| t != c && t != d).collect();
                    self.steal(d, &v, 1);
                    self.create_in_hand(k::RITUAL3, p)
                }
            }
            k::RITUAL3 => {
                let mut v = self.people(&self.others_here(c));
                if let Some(d) = self.own(p, k::DORMAMMU).filter(|d| v.len() >= 2 && (self.hand[p].contains(d) || self.deck[p].contains(d))) {
                    self.rng.sample(&mut v, 2);
                    self.destroy(&v[..2]);
                    if self.can_add(l, p) {
                        self.take_out(p, d);
                        self.place(d, l);
                    }
                }
            }
            k::MORGANLEFAY => {
                let v: Vec<Id> = self.people(&self.discarded[p]).into_iter().chain(self.people(&self.grave[p])).collect();
                for t in v {
                    if self.hand[p].len() < 7 {
                        self.grave[p].retain(|&y| y != t);
                        self.to_hand(t);
                        self.gain(t, 3)
                    }
                }
            }
            k::DEATHFF => {
                for t in self.people(&self.grave[p]) {
                    if self.place_random(t) {
                        self.grave[p].retain(|&y| y != t)
                    }
                }
            }
            k::STICK => {
                let v = self.power(c);
                self.next_fx[p].push((x.t, v))
            }
            k::BASTION => {
                for &a in self.others_here(c).iter() {
                    let y = self.copy_card(a, p);
                    let z = self.m(y);
                    z.cost_mod = 2 - z.base;
                    z.set_power(3, false);
                    self.to_hand(y)
                }
            }
            k::MOTHERASKANI => {
                if let Some(&t) = self.hand[p].first() {
                    let y = self.copy_card(t, p);
                    self.m(y).cost_mod -= 1;
                    self.to_hand(y);
                    if self.hand[p].contains(&y) {
                        self.gain(y, 2)
                    }
                }
            }
            k::MAJORVICTORY => {
                let mut v = [k::STARLORD, k::GAMORA, k::DRAX, k::GROOT, k::ROCKET, k::MANTIS];
                self.rng.sample(&mut v, 2);
                self.create_in_hand(v[0], p);
                self.create_in_hand(v[1], p)
            }
            k::SHOULAO => {
                let n = self.multi[p] + (self.played_cards(p).len() >= 2) as i64;
                if let Some(t) = self.last_in_play(p).filter(|&t| n > 0 && t != c && self.c(t).p() == p) {
                    self.buff(t, 2 * n)
                }
            }
            k::FIRSTGHOSTRIDER => {
                let h = self.people(&self.hand[p]);
                if let Some(t) = self.pick(&h, |g, c| g.c(c).perm, false) {
                    self.discard(p, &[t]);
                    let v = self.c(t).perm;
                    self.buff(c, -v)
                }
            }
            k::MOLEMAN => {
                if let Some(t) = self.deck[p].pop() {
                    let v = self.c(t).cost();
                    self.banish(t);
                    for _ in 0..2 {
                        let y = self.created(k::ROCK, p);
                        self.m(y).set_power(v, true);
                        self.to_hand(y)
                    }
                }
            }
            k::SANDSTORM => {
                let n = (0..3).flat_map(|s| self.board[s][p].iter().copied().take(2)).filter(|&t| self.c(t).revealed && !self.c(t).skill()).count();
                for _ in 0..2 {
                    let y = self.created(k::ROCK, p);
                    self.to_hand(y);
                    if n > 0 && self.hand[p].contains(&y) {
                        self.gain(y, n as i64)
                    }
                }
            }
            k::TOXIEDOXIE => {
                let mut v = self.people(&self.hand[p]);
                let n = v.len().min(2);
                self.rng.sample(&mut v, n);
                for &t in &v[..n] {
                    self.gain(t, 2);
                    self.m(t).ban = self.turn as i8 + 1
                }
            }
            k::TEMPORAL => {
                if let Some(a) = self.own(p, k::AGAMOTTO) {
                    self.buff(a, 3);
                    if self.deck[p].contains(&a) && self.hand[p].len() < 7 {
                        self.deck[p].retain(|&y| y != a);
                        self.to_hand(a)
                    }
                }
            }
            k::WINDS => {
                if let Some(t) = self.any(&self.revealed(l, o)) {
                    self.buff(t, -5);
                    if l < 2 {
                        self.move_to(t, l + 1);
                    }
                }
            }
            k::BOLTS => self.next_energy[p] += 4,
            k::IMAGES => {
                let v = self.people(&self.others_here(c));
                if let Some(t) = self.pick(&v, |g, c| g.power(c), true) {
                    for &a in v.iter().filter(|&&a| a != t) {
                        self.become_copy(a, t)
                    }
                }
            }
            // toutes les cartes qui manquaient
            k::RAMATUT => {
                let mut v = REVEALS.clone();
                self.rng.sample(&mut v, 3);
                for &t in &v[..3] {
                    self.borrow(c, t)
                }
            }
            k::DOOMGUARD => self.create_in_hand(k::DOCTORDOOM, p),
            k::AGENTVENOM => {
                for t in self.people(&self.deck[p]) {
                    self.m(t).set_power(3, false)
                }
                self.dirty = true
            }
            k::ASTRAL => {
                let v: Vec<Id> = self.hand[p].iter().copied().filter(|&t| DEFS[self.c(t).t as usize].on_reveal && !self.c(t).silenced && self.c(t).t != k::ASTRAL).collect();
                if let Some(t) = self.any(&v) {
                    self.run_text(c, *self.c(t))
                }
            }
            k::AURORA => {
                let kinds: [fn(&CardDef) -> bool; 4] = [|d| d.on_reveal, |d| d.ongoing, |d| d.activate, |d| d.end_turn];
                for kind in kinds {
                    for s in 0..3 {
                        let v: Vec<Id> = self.revealed(s, p).iter().copied().filter(|&t| t != c && !self.c(t).silenced && kind(&DEFS[self.c(t).t as usize])).collect();
                        if let Some(t) = self.any(&v) {
                            self.buff(t, 2)
                        }
                    }
                }
            }
            k::CHAMELEON => {
                let now = self.played_cards(p);
                let v: Vec<Id> = self.others_here(c).iter().copied().filter(|&t| now.contains(&t) && !self.c(t).silenced && self.c(t).t != k::CHAMELEON).collect();
                if let Some(t) = self.any(&v) {
                    self.run_text(c, *self.c(t))
                }
            }
            k::DOCOCK => {
                if self.can_add(l, o) {
                    let h = self.people(&self.hand[o]);
                    if let Some(t) = self.pick(&h, |g, c| g.c(c).perm, false) {
                        self.hand[o].remove_val(t);
                        self.place(t, l); self.trigger_reveal(t)
                    }
                }
            }
            k::DOCOCKFF => {
                if let Some(&t) = self.hand[p].first() {
                    self.hand[p].remove_val(t);
                    self.deck[p].push(t);
                    self.m(t).shown = false;
                    self.gain(t, 3);
                    let v: Vec<u16> = POOL.iter().copied().filter(|&d| rules(d) & rule::SKILL == 0).collect();
                    let d = self.rng.choice(&v);
                    let y = self.created(d, p);
                    self.to_hand(y);
                    self.gain(y, 3)
                }
            }
            k::ELIXIR => {
                let v: Vec<Id> = self.people(&self.grave[p]).into_iter().filter(|&t| self.c(t).died as i32 == self.turn - 1).collect();
                if !v.is_empty() && self.can_add(l, p) {
                    let t = self.rng.choice(&v);
                    self.grave[p].retain(|&y| y != t);
                    self.place(t, l); self.trigger_reveal(t)
                }
            }
            k::ESME => {
                let v = self.people(&self.deck[p]);
                if let Some(t) = self.any(&v) {
                    let y = self.copy_card(t, p);
                    let z = self.m(y);
                    z.cost_mod = 3 - z.base;
                    z.set_power(4, false);
                    self.to_hand(y)
                }
            }
            k::FIRELORD => {
                let v: Vec<Id> = self.people(&self.discarded[p]).into_iter().chain(self.people(&self.grave[p])).filter(|&t| self.c(t).base == 3).collect();
                if !v.is_empty() && self.can_add(l, p) {
                    let t = self.rng.choice(&v);
                    self.exhume(p, t);
                    self.place(t, l); self.trigger_reveal(t)
                }
            }
            k::GHOST => {
                for q in 0..2 {
                    for &t in self.revealed(l, q).iter() {
                        if DEFS[self.c(t).t as usize].end_turn {
                            self.m(t).silenced = true
                        }
                    }
                }
                self.dirty = true
            }
            k::HELLION => self.pull[p] = (self.turn + 1, l as i32),
            k::HYDROMAN => {
                for q in 0..2 {
                    if let Some(&t) = self.deck[q].last() {
                        self.m(t).cost_mod = 1 - self.c(t).base
                    }
                }
                self.dirty = true
            }
            k::INFINITYULTRON => {
                let mut v = [k::UMIND, k::UPOWER, k::UREALITY, k::USOUL, k::USPACE, k::UTIME];
                self.rng.sample(&mut v, 2);
                self.create_in_hand(v[0], p);
                self.create_in_hand(v[1], p)
            }
            k::UPOWER => {
                if let Some(u) = self.ultron(p) {
                    self.double(u)
                }
            }
            k::UREALITY => {
                if let Some(u) = self.ultron(p) {
                    let v = self.power(u);
                    self.spawn(k::DRONE, p, l, Some(v))
                }
            }
            k::USOUL => {
                for s in 0..3 {
                    let r = self.revealed_all(s, p);
                    if r.len() >= 4 {
                        let t = self.rng.choice(&r);
                        self.buff(t, 3)
                    }
                }
            }
            k::USPACE => {
                let f = self.foes_here(c);
                if let (Some(t), Some(u)) = (self.pick(&f, |g, c| g.power(c), false), self.ultron(p)) {
                    self.move_to(t, self.c(u).l());
                }
            }
            k::UTIME => {
                let v = self.people(&self.hand[p]);
                if !v.is_empty() && self.can_add(l, p) {
                    let t = self.rng.choice(&v);
                    self.hand[p].remove_val(t);
                    self.place(t, l); self.trigger_reveal(t)
                }
            }
            k::KRAGLIN => {
                if let Some(t) = self.deck[p].pop() {
                    self.banish(t);
                    if self.c(t).cost() >= 4 { self.next_energy[p] += 2 } else { self.buff(c, 4) }
                    self.dirty = true
                }
            }
            k::NIGHTMARE => {
                for t in self.people(&self.hand[p]) {
                    let v: Vec<u16> = TEXTS.iter().copied().filter(|&d| DEFS[d as usize].cost == self.c(t).base).collect();
                    if !v.is_empty() {
                        let d = self.rng.choice(&v);
                        self.wear(t, d);
                        self.next_spell(t, true);
                        self.say_hidden(t, &format!("prend le texte de {}", DEFS[d as usize].name))
                    }
                }
                self.dirty = true
            }
            k::REDHULKFF => {
                let n = self.foes_here(c).len() as i64;
                if n > 0 {
                    self.buff(c, if x.quick == self.turn { n } else { -n })
                }
            }
            k::SHANGCHIRINGS => {
                for t in self.hand[p].iter().chain(&self.deck[p]).copied().chain(self.allies(p).iter().copied()).collect::<Vec<_>>() {
                    if self.c(t).d == k::TENRINGS {
                        self.m(t).t = k::TENRINGSFREE
                    }
                }
                self.dirty = true
            }
            k::TENRINGS => {
                let v = self.others_here(c);
                if let Some(t) = self.any(&v) {
                    self.buff(t, 1)
                }
            }
            k::SPIDERSENSE => {
                for &t in self.others_here(c).iter() {
                    self.buff(t, 3)
                }
            }
            k::SPIDERNOIR => {
                if let Some(&t) = self.people(&self.deck[p]).last() {
                    self.m(t).set_power(8, false);
                    self.dirty = true;
                    if self.allies(p).iter().filter(|&&a| a != c).map(|&a| self.c(a).base).sum::<i64>() == 8 && self.can_add(l, p) {
                        self.deck[p].retain(|&y| y != t);
                        self.place(t, l); self.trigger_reveal(t)
                    }
                }
            }
            k::STARLORDSUN => self.next_energy[p] += (self.turn as i64 - 1 - self.full_turns[p]).max(0),
            k::STARHAWK => {
                for &t in self.revealed(if self.turn % 2 == 1 { 0 } else { 2 }, p).iter() {
                    if t != c {
                        self.buff(t, 1)
                    }
                }
            }
            k::SUPERADAPTOID => {
                let v: Vec<Id> = self.foes_here(c).iter().copied().filter(|&t| DEFS[self.c(t).t as usize].activate && !self.c(t).silenced).collect();
                if let Some(t) = self.any(&v) {
                    self.take_text(c, self.c(t).t);
                    self.m(t).silenced = true;
                    self.dirty = true
                }
            }
            k::ANCIENTONE => self.create_in_hand(k::TAOMANDALA, p),
            k::TAOMANDALA => {
                let here = self.people(&self.others_here(c));
                let v: Vec<Id> = here.iter().copied().filter(|&t| self.c(t).is_ongoing()).collect();
                if let Some(t) = self.any(&v) {
                    let d = self.c(t).t;
                    for &a in here.iter().filter(|&&a| a != t) {
                        self.wear(a, d);
                        self.take_text(a, d)
                    }
                }
            }
            k::FALLENONE => self.max_energy[p] = self.power(c) - self.turn as i64,
            k::INVERSION => {
                let v: Vec<Id> = [0, 1].into_iter().flat_map(|q| self.people(&self.revealed(l, q))).collect();
                let pw: Vec<i64> = v.iter().map(|&t| self.power(t)).collect();
                for (&t, &w) in v.iter().zip(&pw) {
                    if Some(&w) == pw.iter().min() {
                        let y = self.c(t).perm;
                        self.m(t).set_power(-y, false);
                        self.dirty = true;
                        if self.trace.is_some() {
                            self.say(format!("{} passe à {}", self.name(t), -y))
                        }
                    }
                }
            }
            k::TRITON => {
                for q in 0..2 {
                    if let Some(t) = self.prev_last[q].filter(|&t| self.c(t).revealed && self.on_board(t)) {
                        self.buff(t, 3)
                    }
                }
            }
            k::WEBSLING => self.sling[p] = (self.turn + 1, l as i32),
            k::ZOMBIESENTRY => {
                let n = self.revealed(2, p).iter().filter(|&&t| t != c).count() as i64;
                if n > 0 {
                    self.horde(p, n, x.l());
                }
            }
            _ => debug_assert!(false, "Révélation non codée : {}", DEFS[x.t as usize].key),
        }
    }

    /// Pose une carte de la main, au hasard parmi celles qui conviennent : révélée, mais pas « jouée » (comme Jubilee).
    fn from_hand(&mut self, p: usize, l: usize, ok: fn(&Card) -> bool) {
        let v: List<7> = self.hand[p].iter().copied().filter(|&t| ok(self.c(t))).collect();
        if !v.is_empty() && self.can_add(l, p) {
            let t = self.rng.choice(&v);
            self.hand[p].remove_val(t);
            self.place(t, l);
            self.trigger_reveal(t)
        }
    }
    fn front_foes(&self, l: usize, o: usize) -> List<4> {
        self.board[l][o].iter().copied().take(2).filter(|&t| self.c(t).revealed).collect()
    }

    /// `c` devient une copie de `t`, avec sa puissance et son coût, sans faire sa Révélation.
    fn become_copy(&mut self, c: Id, t: Id) {
        let y = *self.c(t);
        if self.trace.is_some() {
            self.say(format!("{} devient {}", self.name(c), DEFS[y.d as usize].name))
        }
        *self.m(c) = Card {
            d: y.d, t: y.t, perm: y.perm, base: y.base, cost_mod: y.cost_mod, silenced: y.silenced, cut: y.cut,
            root: y.root, times: y.times, spell: y.spell, past: y.past, trio: y.trio, ..*self.c(c)
        };
        self.dirty = true
    }
    /// Une carte précise du deck de départ de p (Dormammu, Agamotto).
    fn own(&self, p: usize, d: u16) -> Option<Id> {
        ((p * 12) as Id..(p * 12 + 12) as Id).find(|&c| self.c(c).d == d && self.c(c).p() == p)
    }
    /// Retire une carte de la main ou du deck de p, là où elle est.
    fn take_out(&mut self, p: usize, c: Id) {
        if self.hand[p].contains(&c) { self.hand[p].remove_val(c) } else { self.deck[p].retain(|&x| x != c) }
    }

    /// Texte `d` sur la carte `c`, sans rien déclencher.
    fn wear(&mut self, c: Id, d: u16) {
        let x = self.m(c);
        (x.t, x.spell, x.past, x.trio) = (d, 0, 0, [0; 3]);
        self.dirty = true
    }
    /// Infinity Ultron en jeu.
    fn ultron(&self, p: usize) -> Option<Id> {
        self.allies(p).iter().copied().find(|&a| self.c(a).d == k::INFINITYULTRON)
    }
    /// Sort une carte de la défausse ou des cartes détruites de `p`.
    fn exhume(&mut self, p: usize, t: Id) {
        if self.discarded[p].contains(&t) { self.discarded[p].retain(|&y| y != t) } else { self.grave[p].retain(|&y| y != t) }
    }

    // ---------- Activation ----------
    pub fn on_activate(&mut self, c: Id) {
        let x = *self.c(c);
        let (p, l) = (x.p(), x.l());
        match x.t {
            k::SPIDERHAM => {
                let pool: Vec<Id> = self.hand[1 - p].iter().copied().filter(|&a| !self.c(a).skill()).collect();
                if let Some(t) = self.any(&pool) {
                    self.m(t).silenced = true;
                    self.dirty = true;
                    self.say_hidden(t, "perd sa capacité")
                }
            }
            k::IWFS => self.again[p] += 1,
            k::ASKANISON => {
                let ls: List<3> = (0..3).filter(|&l| l != x.l() && self.can_add(l, p)).map(|l| l as u16).collect();
                if !ls.is_empty() {
                    let l = self.rng.choice(&ls) as usize;
                    let cost = (1 + x.n as i64).min(6);
                    let pool: Vec<u16> = POOL.iter().copied().filter(|&d| DEFS[d as usize].cost == cost && rules(d) & rule::SKILL == 0).collect();
                    let d = self.rng.choice(&pool);
                    self.spawn(d, p, l, None)
                }
            }
            k::FANTASTICAR => {
                for &a in self.allies(p).iter() {
                    if a != c && DEFS[self.c(a).t as usize].end_turn && !self.c(a).silenced {
                        self.buff(a, 2)
                    }
                }
            }
            k::BULLSEYE => {
                let mut v: Vec<Id> = vec![];
                for &t in self.hand[p].clone().iter() {
                    if self.cost(t) <= 1 {
                        v.push(t)
                    }
                }
                self.discard(p, &v);
                self.afflict(1 - p, v.len())
            }
            k::JOCASTA => {
                for &a in self.others_here(c).iter() {
                    let y = *self.c(a);
                    if DEFS[y.t as usize].activate && !y.silenced && y.t != k::JOCASTA && self.on_board(a) {
                        self.under(By::Card(a), |g| g.on_activate(a))
                    }
                }
            }
            k::BLACKWIDOW => self.create_in_hand(k::WIDOWSBITE, 1 - p),
            k::ARANA | k::LOCKJAW | k::MAVERICK => {
                let v = self.power(c);
                self.next_fx[p].push((x.t, v))
            }
            k::HELLCOW => {
                let h = self.hand[p];
                if let Some(t) = self.any(&h) {
                    self.discard(p, &[t])
                }
            }
            k::SCARLETSPIDER => {
                let ls: List<3> = Self::elsewhere(l).filter(|&l| self.can_add(l, p)).map(|l| l as u16).collect();
                if let Some(l) = self.any(&ls) {
                    self.spawn(k::SCARLETCLONE, p, l as usize, Some(x.perm))
                }
            }
            k::SYMBIOTESPIDERMAN => {
                let t = self.others_here(c);
                if let Some(t) = self.pick(&t, |g, c| g.c(c).base, false) {
                    let y = *self.c(t);
                    self.remove(t); // fusion : pas une destruction
                    self.absorb(c, t);
                    self.buff(c, y.perm);
                    self.merged(c, t);
                    if !y.silenced {
                        self.take_text(c, y.t);
                        self.trigger_reveal(c)
                    }
                }
            }
            k::ZOMBIEREED => {
                let v: Vec<Id> = self.allies(p).iter().copied().filter(|&a| a != c && self.c(a).created).collect();
                self.some(&v, 4, 1)
            }
            k::FANTOMEX => {
                if self.discard_count[p] > 0 && self.own_lost[p] > 0 {
                    for s in 0..3 {
                        for &t in self.front_foes(s, 1 - p).iter() {
                            self.buff(t, -2)
                        }
                    }
                }
            }
            k::ZOMBIECAROL => {
                let n = self.destroy(&self.others_here(c)).len();
                self.buff(c, 3 * n as i64);
                let l = self.c(c).l();
                let ls: Vec<usize> = (0..3).filter(|&s| s != l && self.margin(s, p) < 0 && !self.gone(s) && self.board[s][p].len() < 4).collect();
                if !ls.is_empty() {
                    let s = self.rng.choice(&ls);
                    self.move_to(c, s);
                }
            }
            k::SPARKY => {
                if let Some((t, l)) = self.last_moved[p] {
                    if self.on_board(t) && self.c(t).p() == p && self.c(t).revealed {
                        self.buff(t, 2);
                        self.move_to(t, l as usize);
                    }
                }
            }
            k::KINGEITRI => {
                if let Some(i) = self.deck[p].iter().rposition(|&t| self.c(t).created) {
                    self.draw_at(p, i)
                }
            }
            k::CHAMBER => {
                let n = self.others_here(c).iter().chain(self.hand[p].iter()).filter(|&&t| self.c(t).base >= 5).count();
                self.buff(c, 2 * n as i64)
            }
            k::OMEGASENTINEL => {
                if let Some(t) = self.pick(&self.allies(1 - p), |g, c| g.power(c), true) {
                    self.buff(t, -7)
                }
            }
            k::MYSTERIO => {
                if let Some(t) = self.allies(p).iter().copied().find(|&a| self.c(a).d == k::ILLUSION) {
                    let (a, b) = (*self.c(c), *self.c(t));
                    let y = self.m(c);
                    (y.perm, y.root, y.times, y.cut) = (b.perm, b.root, b.times, b.cut);
                    let y = self.m(t);
                    (y.perm, y.root, y.times, y.cut) = (a.perm, a.root, a.times, a.cut);
                    self.dirty = true;
                    self.say("Mysterio et son illusion échangent leur puissance".into())
                }
            }
            k::LASHER => {
                let v = self.power(c);
                let f = self.foes_here(c);
                if v > 0 {
                    if let Some(t) = self.any(&f) {
                        self.buff(t, -v)
                    }
                }
            }
            k::JENNIFERKALE => self.next_energy[p] += 1,
            k::HERBIE1 => self.next_energy[p] += 2,
            k::HERBIE2 => {
                for s in Self::elsewhere(l) {
                    let v = self.people(&self.revealed(s, p));
                    self.some(&v, 2, 1)
                }
            }
            k::HERBIE3 => self.spawn(k::ROCK, p, l, Some(4)),
            k::HERBIE4 => self.double(c),
            k::MAGUS => {
                let v: Vec<Id> = self.people(&self.deck[p]).into_iter().filter(|&t| self.c(t).is_ongoing() && self.c(t).cost() == self.energy[p]).collect();
                if let Some(t) = self.any(&v) {
                    let d = self.c(t).t;
                    self.wear(c, d);
                    self.take_text(c, d)
                }
            }
            k::FANFEI => {
                for &t in self.others_here(c).iter() {
                    self.buff(t, 1);
                    if self.c(c).l() < 2 && self.c(t).loc == self.c(c).loc {
                        self.move_to(t, self.c(c).l() + 1);
                    }
                }
            }
            k::AWESOMEANDY => {
                for s in Self::elsewhere(l) {
                    let v = self.revealed(s, p);
                    if let Some(t) = self.any(&v) {
                        self.buff(t, 2)
                    }
                }
            }
            k::BLACKSWAN => self.swan[p] = self.turn + 1,
            k::BOOMERANG => {
                self.bounce(c);
            }
            k::COBRA => {
                let v: Vec<Id> = self.foes_here(c).iter().copied().filter(|&t| self.c(t).created).collect();
                if let Some(t) = self.any(&v) {
                    self.destroy(&[t]);
                }
            }
            k::DANGER => {
                let me = self.power(c);
                let v: Vec<Id> = self.foes_here(c).iter().copied().filter(|&t| self.power(t) < me).collect();
                if let Some(t) = self.any(&v) {
                    self.destroy(&[t]);
                }
            }
            k::FENRIS => {
                let o = 1 - p;
                if self.can_add(l, p) {
                    let v: Vec<Id> = self.people(&self.discarded[o]).into_iter().chain(self.people(&self.grave[o])).collect();
                    if let Some(t) = self.pick(&v, |g, c| g.c(c).perm, true) {
                        self.exhume(o, t);
                        self.m(t).owner = p as u8;
                        self.place(t, l); self.trigger_reveal(t)
                    }
                }
            }
            k::KIDOMEGA => self.next_fx[p].push((x.t, c as i64)),
            k::WARLOCK => {
                for _ in 0..self.energy[p] {
                    let h = self.hand[p];
                    if let Some(t) = self.any(&h) {
                        self.m(t).cost_mod -= 1
                    }
                }
                self.dirty = true
            }
            _ => debug_assert!(false, "Activation non codée"),
        }
    }

    // ---------- Objectif ----------
    /// Pour la page : où en est l'Objectif d'une carte en jeu, ou en main.
    pub fn progress(&mut self, c: Id) -> Option<(i64, i64)> {
        let x = *self.c(c);
        if !DEFS[x.t as usize].objective || x.silenced || x.used {
            return None;
        }
        self.ensure();
        let p = x.p();
        let al = self.allies(p);
        Some(match x.t {
            k::CALIBAN => (al.iter().filter(|&&a| a != c && self.c(a).base >= 4).count() as i64, 3),
            k::ENSABAHNUR => ((0..3).map(|s| self.revealed(s, p).len().min(2) as i64).sum(), 6),
            k::GAMBITHOD => (self.made_cost[p], 6),
            k::POLARISHOP => (self.in_play().iter().map(|&a| self.c(a).cut + self.c(a).neg).sum(), 5),
            k::DEACONFROST => (self.thieves[p] as i64, 3),
            k::ARCHANGEL => (self.own_lost[p], 4),
            k::JUGGERNAUTHOW => (self.powers(c), 6),
            k::WOLVERINEHOW => (self.power(c), 6),
            k::STORMHOF => (self.idle[p], 2),
            k::STRYFE => (self.reveals[p], 3),
            k::PUNISHERWM => ((x.n > 0 && self.margin(x.n as usize - 1, p) > 0) as i64, 1),
            _ => (al.iter().filter(|&&a| self.c(a).vanilla()).count() as i64, 3),
        })
    }
    /// Nombre de puissances différentes parmi les autres cartes en jeu.
    fn powers(&mut self, c: Id) -> i64 {
        let mut v: Vec<i64> = self.allies(self.c(c).p()).iter().filter(|&&a| a != c).map(|&a| self.power(a)).collect();
        v.sort_unstable();
        v.dedup();
        v.len() as i64
    }
    /// Vrai si l'objectif est accompli : il ne sera plus vérifié.
    pub fn objective(&mut self, c: Id) -> bool {
        let x = *self.c(c);
        let (p, o, l) = (x.p(), 1 - x.p(), x.l());
        let foes = self.allies(o);
        match x.t {
            k::CALIBAN => {
                if self.allies(p).iter().filter(|&&a| a != c && self.c(a).base >= 4).count() < 3 {
                    return false;
                }
                if let Some(t) = self.pick(&foes, |g, c| g.c(c).base, true) {
                    self.buff(t, -6) // sans cible, l'Objectif est perdu
                }
            }
            k::ENSABAHNUR => {
                if (0..3).any(|s| self.gone(s) || self.revealed(s, p).len() < 2) {
                    return false;
                }
                self.transform(c, k::CELESTIAL);
                self.trigger_reveal(c)
            }
            k::GAMBITHOD => {
                if self.made_cost[p] < 6 {
                    return false;
                }
                let mut f = foes;
                self.rng.shuffle(&mut f);
                let (mut left, mut hit) = (3, vec![]);
                for &t in f.iter() {
                    if self.c(t).base <= left {
                        left -= self.c(t).base;
                        hit.push(t)
                    }
                }
                self.destroy(&hit);
            }
            k::POLARISHOP => {
                self.ensure();
                let v: i64 = self.in_play().iter().map(|&a| self.c(a).cut + self.c(a).neg).sum();
                if v < 5 {
                    return false;
                }
                self.from_hand(p, l, |_| true)
            }
            k::DEACONFROST => {
                if self.thieves[p] < 3 {
                    return false;
                }
                self.transform(c, k::BEHEMOTH);
                self.trigger_reveal(c)
            }
            k::ARCHANGEL => {
                if self.own_lost[p] < 4 {
                    return false;
                }
                let pile = self.people(&self.grave[p]);
                if !pile.is_empty() && self.can_add(l, p) {
                    let t = self.rng.choice(&pile);
                    self.grave[p].retain(|&y| y != t);
                    self.place(t, l);
                    self.buff(t, 5)
                }
            }
            k::JUGGERNAUTHOW => {
                if self.powers(c) < 6 {
                    return false;
                }
                self.buff(c, 6)
            }
            k::WOLVERINEHOW => {
                if self.power(c) < 6 {
                    return false;
                }
                for s in 0..3 {
                    let v = self.people(&self.revealed(s, p));
                    if let Some(t) = self.any(&v) {
                        self.buff(t, 4)
                    }
                }
            }
            k::STORMHOF => {
                if self.idle[p] < 2 {
                    return false;
                }
                let h = self.people(&self.hand[p]);
                for t in self.others_here(c).iter().copied().chain(h).collect::<Vec<_>>() {
                    self.buff(t, 2)
                }
            }
            k::PUNISHERWM => {
                if x.n == 0 || self.margin(x.n as usize - 1, p) <= 0 {
                    return false;
                }
                self.max_energy[p] += 1
            }
            k::STRYFE => {
                if self.reveals[p] < 3 {
                    return false;
                }
                let h: Vec<Id> = self.people(&self.hand[p]).into_iter().filter(|&t| DEFS[self.c(t).t as usize].on_reveal && !self.c(t).silenced).collect();
                if let Some(t) = self.pick(&h, |g, c| g.c(c).base, true) {
                    self.run_text(c, *self.c(t))
                }
            }
            _ => {
                // Selene Horseman of Famine
                let f = self.foes_here(c);
                if self.allies(p).iter().filter(|&&a| self.c(a).vanilla()).count() < 3 {
                    return false;
                }
                if let Some(t) = self.any(&f) {
                    self.steal(c, &[t], 5)
                }
            }
        }
        true
    }
    /// Les personnages de la liste (pas les sorts).
    fn people(&self, xs: &[Id]) -> Vec<Id> {
        xs.iter().copied().filter(|&t| !self.c(t).skill()).collect()
    }
    /// `c` absorbe `t`, en jeu : une fusion, pas une destruction.
    fn swallow(&mut self, c: Id, t: Id) {
        self.remove(t);
        self.absorb(c, t);
        self.buff(c, self.c(t).perm);
        self.merged(c, t)
    }

    // ---------- « ta prochaine carte » ----------
    /// Juste avant qu'elle se révèle.
    pub fn next_before(&mut self, key: u16, c: Id, v: i64) {
        match key {
            k::FORGE => self.buff(c, 2),
            k::MAVERICK | k::STICK => self.buff(c, v),
            k::SHURI => {
                if self.c(c).loc as i64 == v {
                    self.double(c)
                }
            }
            k::ZERO => self.m(c).silenced = true,
            _ => {}
        }
    }
    /// Juste après sa Révélation.
    pub fn next_after(&mut self, key: u16, c: Id, v: i64) {
        let (p, l) = (self.c(c).p(), self.c(c).l());
        match key {
            k::IRONFIST => {
                if l > 0 {
                    self.move_to(c, l - 1);
                }
            }
            k::GRAPPLEARROW => {
                self.move_to(c, v as usize);
            }
            k::ARANA => {
                self.buff(c, 1);
                if l < 2 {
                    self.move_to(c, l + 1);
                }
            }
            k::NICOMINORU => match v % 8 {
                1 => {
                    let x = self.m(c);
                    let y = Card::new(k::DEMON, p);
                    (x.d, x.t, x.base, x.cost_mod, x.silenced) = (y.d, y.t, y.base, 0, false);
                    x.set_power(y.perm, true);
                    self.dirty = true
                }
                2 => {
                    self.destroy(&[c]);
                    self.draw(p);
                    self.draw(p)
                }
                3 if l < 2 => {
                    self.move_to(c, l + 1);
                }
                4 => self.buff(c, 2),
                5 => self.random_location(l),
                6 => {
                    let y = self.fresh_copy(c, p);
                    self.to_hand(y)
                }
                7 => {
                    let nico = (v / 8) as Id;
                    if self.on_board(nico) && self.c(nico).p() == p {
                        self.double(nico)
                    }
                }
                _ => {}
            },
            k::KIDOMEGA => {
                let (kid, pw) = (v as Id, self.power(c));
                if kid != c && self.on_board(kid) && self.c(kid).p() == p && self.c(kid).revealed && !self.destroy(&[c]).is_empty() {
                    self.buff(kid, pw)
                }
            }
            k::LOCKJAW => self.swap_deck(c, "Lockjaw", -99), // un personnage contre un autre, jamais un sort
            _ => {}
        }
    }

    // ---------- déclencheurs ----------
    pub fn on_destroy(&mut self, c: Id) {
        let x = *self.c(c);
        match x.t {
            k::DEADPOOL => {
                (self.m(c).perm, self.m(c).times) = ((x.perm * 2).min(CAP), (x.times * 2).min(CAP));
                self.to_hand(c)
            }
            k::NOVA => {
                for &a in self.allies(x.p()).iter() {
                    self.buff(a, 1)
                }
            }
            k::ZOMBIENOVA => {
                self.horde(x.p(), 3, x.l());
            }
            k::UNCLEBEN => {
                if let Some(y) = self.add_new(k::SPIDERMAN, x.p(), x.l(), None) {
                    self.trigger_reveal(y) // Spider-Man arrive, et son effet se déclenche
                }
            }
            k::HEADPOOL => {
                self.to_hand(c);
                for t in self.people(&self.hand[x.p()]) {
                    self.gain(t, 1)
                }
            }
            k::MOIRAX => {
                for &t in self.opening[x.p()].iter().copied().collect::<Vec<_>>().iter() {
                    let y = self.fresh_copy(t, x.p());
                    self.to_hand(y)
                }
            }
            k::WADEWILSON => {
                let p = x.p();
                let v: Vec<Id> = self.people(&self.hand[p]).into_iter().chain(self.people(&self.deck[p])).filter(|&t| self.c(t).base == 1).collect();
                if !v.is_empty() && self.can_add(x.l(), p) {
                    let t = self.rng.choice(&v);
                    self.take_out(p, t);
                    self.place(t, x.l());
                    self.buff(t, 2);
                    self.trigger_reveal(t)
                }
            }
            k::AIRWALKER => {
                let p = x.p();
                let v: Vec<Id> = self.people(&self.hand[p]).into_iter().chain(self.people(&self.deck[p])).filter(|&t| self.c(t).base == 4).collect();
                if !v.is_empty() && self.can_add(x.l(), p) {
                    let t = self.rng.choice(&v);
                    self.take_out(p, t);
                    self.place(t, x.l());
                    self.trigger_reveal(t)
                }
            }
            k::NIMROD => {
                for l in Self::elsewhere(x.l()) {
                    let y = self.copy_card(c, x.p());
                    self.place(y, l);
                }
            }
            k::BUCKY => self.spawn(k::WINTERSOLDIER, x.p(), x.l(), None),
            k::SABRETOOTH => {
                self.m(c).cost_mod = -x.base;
                self.to_hand(c)
            }
            k::MARROW | k::SHARD => self.last_word(c),
            _ => self.regenerate(c),
        }
    }
    pub fn on_discard(&mut self, c: Id) {
        let x = *self.c(c);
        match x.t {
            k::APOCALYPSE => {
                self.m(c).perm += 4;
                self.to_hand(c)
            }
            k::SWARM => {
                for _ in 0..2 {
                    let y = self.copy_card(c, x.p());
                    self.m(y).cost_mod = -x.base;
                    self.to_hand(y)
                }
            }
            k::KHONSHU | k::KHONSHUWAXING => {
                self.transform(c, if x.t == k::KHONSHU { k::KHONSHUWAXING } else { k::KHONSHUFULL });
                self.to_hand(c)
            }
            k::WEAPONH => {
                self.m(c).cost_mod -= 2;
                self.to_hand(c)
            }
            k::ZOMBIEBLACKCAT => {
                let p = x.p();
                let v: Vec<Id> = self.hand[p].iter().copied().filter(|&t| when_discarded(self.c(t).t) && !self.c(t).silenced).collect();
                if let Some(t) = self.any(&v) {
                    self.discard(p, &[t])
                }
                let ls: Vec<usize> = (0..3).filter(|&l| self.can_add(l, p)).collect();
                if let Some(low) = ls.iter().map(|&l| self.board[l][p].len()).min() {
                    let ls: Vec<usize> = ls.into_iter().filter(|&l| self.board[l][p].len() == low).collect();
                    let l = self.rng.choice(&ls);
                    self.place(c, l);
                }
            }
            k::HELICARRIER => {
                while self.hand[x.p()].len() < 7 {
                    let d = self.random_card(None);
                    let y = self.created(d, x.p());
                    self.m(y).cost_mod = -1;
                    self.to_hand(y)
                }
            }
            k::SCORN => {
                self.to_hand(c);
                self.gain(c, 2);
                let al = self.allies(x.p());
                if let Some(t) = self.any(&al) {
                    self.buff(t, 2)
                }
            }
            k::PROXIMAMIDNIGHT => {
                let ls: Vec<(i64, u16)> = (0..3).filter(|&l| self.can_add(l, x.p())).collect::<Vec<_>>().into_iter()
                    .map(|l| (self.loc_power(l, x.p()), l as u16)).collect();
                if let Some(low) = ls.iter().map(|v| v.0).min() {
                    let ls: Vec<u16> = ls.iter().filter(|v| v.0 == low).map(|v| v.1).collect();
                    let l = self.rng.choice(&ls);
                    self.place(c, l as usize);
                }
            }
            k::MARROW | k::SHARD => self.last_word(c),
            _ => self.regenerate(c),
        }
    }
    /// Marrow et Muramasa Shard : même effet, défaussées ou détruites.
    fn last_word(&mut self, c: Id) {
        let x = *self.c(c);
        if x.t == k::MARROW {
            let foes = self.allies(1 - x.p());
            if !foes.is_empty() {
                for _ in 0..7 {
                    let t = self.rng.choice(&foes);
                    self.buff(t, -1)
                }
            }
            return;
        }
        for &a in self.allies(x.p()).iter() {
            if self.c(a).d == k::DAKEN {
                self.double(a)
            }
        }
    }
    fn regenerate(&mut self, c: Id) {
        match self.c(c).t {
            k::X23 => {
                if self.place_random(c) {
                    self.next_energy[self.c(c).p()] += 1
                }
            }
            k::WOLVERINE => {
                self.m(c).perm += 2;
                self.place_random(c);
            }
            _ => {}
        }
    }
    pub fn on_move(&mut self, c: Id, src: usize) {
        let x = *self.c(c);
        match x.t {
            k::HUMANTORCH => self.double(c),
            k::VULTURE => self.buff(c, 4),
            k::SPIDERPUNK => {
                let f = self.foes_here(c);
                if let Some(t) = self.pick(&f, |g, c| g.power(c), true) {
                    self.steal(c, &[t], 2)
                }
            }
            k::REDWING => {
                let v = self.people(&self.hand[x.p()]);
                if !x.used && !v.is_empty() && self.can_add(src, x.p()) {
                    self.m(c).used = true;
                    let t = self.rng.choice(&v);
                    self.hand[x.p()].remove_val(t);
                    self.place(t, src); self.trigger_reveal(t)
                }
            }
            k::CAPSSHIELD => {
                for &a in self.others_here(c).iter() {
                    if self.c(a).d == k::SAMWILSON {
                        self.buff(a, 2)
                    }
                }
            }
            k::SPIDERMANBND => {
                let v: List<8> = self.board[self.c(c).l()][x.p()].iter().copied().filter(|&a| a != c && !self.c(a).skill()).collect();
                if let Some(t) = self.any(&v) {
                    self.buff(t, 1)
                }
            }
            k::NOCTURNE => self.random_location(self.c(c).l()),
            k::SPIDERMAN2099 => {
                if let Some(t) = self.any(&self.foes_here(c)) {
                    self.buff(t, -3)
                }
            }
            k::DAGGER => self.buff(c, 2 * self.foes_here(c).len() as i64),
            k::MULTIPLEMAN => {
                let y = self.copy_card(c, x.p());
                self.place(y, src);
            }
            _ => {}
        }
    }
    /// Carte Révélation au départ, ou par High Evolutionary.
    fn printed_reveal(&self, c: Id) -> bool {
        let x = self.c(c);
        DEFS[x.d as usize].on_reveal || ((x.d == k::KANG || evolved(x.d) == Some(x.t)) && DEFS[x.t as usize].on_reveal)
    }
    /// Une carte en main a changé : son nom n'est dit que si le joueur 0 a le droit de la voir.
    fn say_hidden(&mut self, t: Id, what: &str) {
        if self.trace.is_some() {
            let mine = self.c(t).p() == 0;
            self.say(if mine || self.cast == crate::engine::WATCHED {
                format!("{}, en main, {what}", self.name(t))
            } else {
                format!("Une carte cachée de la main adverse {what}")
            })
        }
    }
    /// `v` à `n` cartes différentes de la liste, au hasard.
    fn some(&mut self, xs: &[Id], n: usize, v: i64) {
        let mut xs = xs.to_vec();
        let n = n.min(xs.len());
        self.rng.sample(&mut xs, n);
        for &a in &xs[..n] {
            self.buff(a, v)
        }
    }
    /// -2 à `n` cartes différentes de `o`, au hasard.
    fn afflict(&mut self, o: usize, n: usize) {
        let mut v: Vec<Id> = self.allies(o).iter().copied().filter(|&a| !self.c(a).skill()).collect();
        let n = n.min(v.len());
        self.rng.sample(&mut v, n);
        for &a in &v[..n] {
            self.buff(a, -2)
        }
    }
    /// La carte `moved` vient de changer de lieu.
    pub fn on_any_move(&mut self, c: Id, moved: Id) {
        let (x, y) = (*self.c(c), *self.c(moved));
        if x.mark as i32 == self.turn {
            return;
        }
        match x.t {
            k::SCREAM if y.owner != x.owner => {
                self.m(c).mark = self.turn as i8;
                self.steal(c, &[moved], 2)
            }
            k::HERCULES if y.owner == x.owner && y.loc == x.loc => {
                self.m(c).mark = self.turn as i8;
                self.move_random(moved);
            }
            k::BATROC if y.loc != x.loc => {
                self.m(c).mark = self.turn as i8;
                if self.move_to(c, y.l()) {
                    self.buff(c, 2)
                } else {
                    self.m(c).mark = x.mark
                }
            }
            _ => {}
        }
    }
    /// Début de tour, après la pioche.
    pub fn on_start_turn(&mut self, c: Id) {
        if self.c(c).t == k::MERLIN {
            let d = self.rng.choice(&[k::OMNIVERSAL, k::ONCEANDFUTURE, k::POLYMORPH]);
            self.create_in_hand(d, self.c(c).p())
        }
        if self.c(c).t == k::ASKANISON {
            let x = *self.c(c);
            if self.margin(x.l(), x.p()) > 0 {
                self.m(c).n += 1
            }
        }
        if self.c(c).t == k::VIVVISION {
            let x = *self.c(c);
            if self.margin(x.l(), x.p()) > 0 {
                for t in self.people(&self.hand[x.p()]) {
                    self.gain(t, 1)
                }
            } else {
                self.move_random(c);
            }
        }
        if self.c(c).t == k::PROFXDOOMSDAY {
            let v = self.power(c);
            for t in self.people(&self.hand[self.c(c).p()]) {
                if self.c(t).perm < v {
                    self.gain(t, 1)
                }
            }
        }
        if self.c(c).t == k::KITTYPRYDE {
            self.bounce(c);
        }
        let x = *self.c(c);
        match x.t {
            k::HERBIE | k::HERBIE1 | k::HERBIE2 | k::HERBIE3 | k::HERBIE4 if !x.used => {
                let now = if x.t == k::HERBIE { 0 } else { x.t - k::HERBIE1 + 1 };
                let mut past = x.past;
                if (1..5).all(|i| past >> i & 1 == 1) {
                    past = 1 << now
                }
                let left: List<4> = (1..5).filter(|i| past >> i & 1 == 0).collect();
                let i = self.rng.choice(&left);
                (self.m(c).past, self.m(c).t) = (past | 1 << i, k::HERBIE1 + i - 1);
                self.dirty = true
            }
            k::ENTROPICHAVOK if self.bonus(1 - x.p()) > 0 => {
                self.energy[1 - x.p()] -= 1;
                self.energy[x.p()] += 1
            }
            k::QUICKSAND if !x.used && self.bonus(1 - x.p()) > 0 => {
                self.energy[1 - x.p()] -= self.bonus(1 - x.p());
                self.m(c).used = true
            }
            k::JIMHAMMOND if self.bonus(x.p()) > 0 => self.buff(c, self.bonus(x.p())),
            k::MADTHINKER if self.hand[x.p()].len() >= 7 => self.buff(c, 2),
            _ => {}
        }
        if self.c(c).t == k::SCARLETQUEEN {
            let d = self.rng.choice(&SKILLS);
            let x = self.created(d, self.c(c).p());
            self.m(x).cheap = self.turn as i8;
            self.to_hand(x)
        }
        if self.c(c).t == k::ICECUBE {
            let (p, l) = (self.c(c).p(), self.c(c).l());
            self.energy[p] += 1;
            if self.board[l][p].len() == 4 {
                self.destroy(&[c]);
            }
        }
        if self.c(c).t == k::SUPERIOR {
            let p = self.c(c).p();
            if self.allies(p).iter().any(|&a| self.power(a) > DEFS[self.c(a).d as usize].power) {
                self.energy[p] += 1
            }
        }
    }
    /// Ta carte la plus faible (ou la plus forte) sur le lieu du sort `c`.
    fn ally(&mut self, c: Id, top: bool) -> Option<Id> {
        let v: List<4> = self.others_here(c).iter().copied().filter(|&a| !self.c(a).skill()).collect();
        self.pick(&v, |g, c| g.power(c), top)
    }
    /// Une carte alliée se révèle, juste avant son propre effet.
    pub fn before_reveal(&mut self, c: Id, played: Id) {
        let x = *self.c(c);
        if x.t == k::GALACTA && self.c(played).loc != x.loc && x.mark as i32 != self.turn {
            self.m(c).mark = self.turn as i8;
            self.buff(played, 2)
        }
        if x.t == k::DOLPHIN && self.c(played).loc == x.loc {
            self.buff(played, 1)
        }
    }
    /// Une carte vient d'être jouée par `by` sur le lieu `l`.
    pub fn after_play(&mut self, c: Id, played: Id, by: usize, l: usize) {
        let x = *self.c(c);
        let (mine, here) = (by == x.p(), l as i8 == x.loc);
        match x.t {
            k::CAPTAINBRITAIN if mine && self.c(played).base >= 4 => {
                self.buff(played, 1);
                let h = self.hand[by];
                if let Some(t) = self.any(&h) {
                    self.m(t).cost_mod -= 1
                }
            }
            k::WEREWOLF if mine && self.printed_reveal(played) => {
                if self.move_to(c, l) {
                    self.buff(c, 2)
                }
            }
            k::SURTUR if mine && self.power(played) >= 10 => self.buff(c, 2),
            k::NICHOLASSCRATCH if mine && self.c(played).skill() => self.buff(c, 1),
            k::ECHO if !mine && here && self.on_board(played) && self.c(played).is_ongoing() => {
                self.m(played).silenced = true;
                self.dirty = true
            }
            k::BISHOP if mine => self.buff(c, 1),
            k::ELSA if mine && self.board[l][by].len() > 3 && self.board[l][by][3] == played => self.buff(played, 2),
            k::ANGELA if mine && here => self.buff(c, 1),
            k::HOPESUMMERS if mine && here => self.next_energy[by] += 1,
            k::TITANIA if here => {
                self.switch_side(c);
            }
            k::XORN if here && self.on_board(played) && self.c(played).loc == x.loc && matches!(self.c(played).base, 3 | 4) => {
                self.move_random(played);
            }
            k::EZEKIEL if mine && here && self.on_board(played) && self.power(played) > self.power(c) => {
                self.buff(c, 2);
                self.move_random(c);
            }
            k::NOVAFRANKIE if mine && self.c(played).base == 6 && !x.used => {
                self.m(c).used = true;
                self.double(c)
            }
            k::ROCKETGROOT if !mine && here && self.on_board(played) && self.c(played).owner != x.owner => self.steal(c, &[played], 1),
            k::TOPAZ if mine && here && l != 1 && self.on_board(played) && self.c(played).loc == x.loc => {
                self.move_to(played, 1);
            }
            k::SILK if here => {
                self.move_random(c);
            }
            k::ZOMBIEWANDA if mine && here => {
                self.horde(by, 2, x.l());
            }
            k::AGONY if mine && here && self.on_board(played) && self.c(played).loc == x.loc => {
                self.remove(c);
                self.buff(played, x.perm);
                self.absorb(played, c);
                self.merged(played, c)
            }
            k::NEGASONIC if !mine && here && !x.used && self.on_board(played) && self.c(played).loc == x.loc => {
                if !self.destroy(&[played]).is_empty() {
                    self.m(c).used = true
                }
            }
            k::HAWKEYE | k::RESCUE | k::ARROW if mine && here && x.mark as i32 == self.turn - 1 && x.n > 0 => {
                self.buff(c, if x.t == k::RESCUE { 5 } else { 4 } * x.n as i64);
                self.m(c).n = 0
            }
            _ => {}
        }
    }
    pub fn end_turn(&mut self, c: Id) {
        let x = *self.c(c);
        match x.t {
            k::ATTUMA => {
                let me = self.power(c);
                let mut t = List::<4>::default();
                for &a in self.others_here(c).iter() {
                    if self.power(a) < me {
                        t.push(a)
                    }
                }
                if let Some(t) = self.any(&t) {
                    self.destroy(&[t]);
                }
            }
            k::JESSICAJONES => {
                if x.mark as i32 == self.turn - 1 && self.played_here[x.l()][x.p()] == 0 {
                    self.buff(c, 5 * x.n as i64)
                }
            }
            k::BLACKCAT if self.hand[x.p()].contains(&c) => self.discard(x.p(), &[c]),
            k::MAKKARI if self.hand[x.p()].contains(&c) && (0..3).any(|l| self.can_add(l, x.p())) => {
                self.hand[x.p()].remove_val(c); // posée, pas jouée
                self.place_random(c);
            }
            k::AUNTMAY if self.glided[x.p()] == self.turn => {
                let v: Vec<Id> = self.people(&self.hand[x.p()]).into_iter().filter(|&t| self.mobile(t)).collect();
                if let Some(t) = self.any(&v) {
                    self.m(t).cost_mod -= 1;
                    self.gain(t, 2)
                }
            }
            k::DRAXAVATAR => {
                let me = self.power(c);
                let v: Vec<Id> = self.played_cards(1 - x.p()).iter().copied()
                    .filter(|&t| self.c(t).revealed && self.on_board(t) && self.c(t).owner != x.owner && self.power(t) > me).collect();
                if !v.is_empty() {
                    self.buff(c, 3);
                    let t = self.pick(&v, |g, c| g.power(c), true).unwrap();
                    let l = self.c(t).l();
                    if l != x.l() && self.margin(l, x.p()) + self.power(c) > 0 {
                        self.move_to(c, l);
                    }
                }
            }
            k::LOCKHEED if self.played_cards(x.p()).iter().any(|&t| self.c(t).base == 1) => {
                let f = self.foes_here(c);
                self.some(&f, 1, -2)
            }
            k::MARYJANE => {
                for &t in self.allies(x.p()).iter() {
                    if t != c && self.c(t).went as i32 == self.turn {
                        self.buff(t, 1)
                    }
                }
            }
            k::MOONDRAGON if self.played_cards(x.p()).len() == 1 && self.energy[x.p()] == 0 => self.buff(c, 2),
            k::TENRINGSFREE => {
                for &t in self.others_here(c).iter() {
                    self.buff(t, 1)
                }
            }
            k::ZOMBIEPOWERMAN if self.margin(x.l(), x.p()) > 0 => {
                if let Some(&t) = self.hand[x.p()].first() {
                    self.discard(x.p(), &[t])
                }
            }
            k::TARANTULA => {
                let mut top = [-CAP; 2];
                for q in 0..2 {
                    for &a in self.allies(q).iter() {
                        top[q] = top[q].max(self.power(a))
                    }
                }
                if top[x.p()] >= top[1 - x.p()] {
                    self.buff(c, 1);
                    let h = self.people(&self.hand[x.p()]);
                    self.some(&h, 2, 1)
                }
            }
            k::ROSS if self.energy[1 - x.p()] > 0 => {
                if let Some(i) = self.deck[x.p()].iter().rposition(|&t| self.c(t).perm >= 10) {
                    self.draw_at(x.p(), i)
                }
            }
            k::ESON => {
                let v: Vec<Id> = self.people(&self.hand[x.p()]).into_iter().filter(|&t| self.c(t).created).collect();
                if !v.is_empty() && self.can_add(x.l(), x.p()) {
                    let t = self.rng.choice(&v);
                    self.hand[x.p()].remove_val(t);
                    self.place(t, x.l());
                }
            }
            k::BRUCEBANNER if self.energy[x.p()] > 0 => {
                if self.rng.below(3) == 0 {
                    let y = self.m(c);
                    (y.d, y.t, y.base, y.cost_mod) = (k::HULK, k::HULK, DEFS[k::HULK as usize].cost, 0);
                    self.say("Bruce Banner devient Hulk".into());
                    self.set_root(c, DEFS[k::HULK as usize].power) // il garde ses bonus et ses malus
                }
            }
            k::SUNSPOT => self.buff(c, self.energy[x.p()]),
            k::VAMPKILLMONGER if self.energy[x.p()] == 0 => self.create_in_hand(k::VAMPSPEAR, x.p()),
            k::ZOMBIEBLADE => {
                let p = x.p();
                if self.played_cards(p).iter().any(|&a| self.printed_reveal(a)) {
                    let h = self.horde(p, 0, x.l());
                    let pool = self.people(&self.hand[1 - p]);
                    if let (Some(h), false) = (h, pool.is_empty()) {
                        let t = self.rng.choice(&pool);
                        self.steal(h, &[t], 1)
                    }
                }
            }
            k::STRANGESUPREME => {
                let v: Vec<Id> = self.allies(x.p()).iter().copied().filter(|&a| a != c && self.c(a).created && !self.c(a).skill()).collect();
                if let Some(t) = self.any(&v) {
                    self.swallow(c, t)
                }
            }
            k::DOCTORDOOM2099 => {
                if self.played_cards(x.p()).len() == 1 {
                    let ls: List<3> = (0..3).filter(|&l| self.can_add(l, x.p())).map(|l| l as u16).collect();
                    if let Some(l) = self.any(&ls) {
                        self.spawn(k::DOOMBOT2099, x.p(), l as usize, None)
                    }
                }
            }
            k::HAVOK => {
                self.max_energy[x.p()] -= 1;
                self.buff(c, 3)
            }
            k::THENA if self.played_cards(x.p()).len() == 2 => self.buff(c, 3),
            k::YELENA if self.played_cards(x.p()).len() == 2 => {
                for &a in self.played_cards(x.p()).iter() {
                    if self.on_board(a) && self.c(a).revealed {
                        self.buff(a, 1)
                    }
                }
            }
            k::ISCA => {
                if self.margin(x.l(), x.p()) < 0 {
                    self.double(c)
                }
            }
            k::HYDRABOB if self.pending > 0 => {
                self.move_random(c);
            }
            k::EVOCYCLOPS if self.energy[x.p()] > 0 => self.some(&self.foes_here(c), 2, -1),
            k::EVOMISTY if self.energy[x.p()] > 0 => {
                let v: List<12> = self.allies(x.p()).iter().copied().filter(|&a| a != c).collect();
                if let Some(t) = self.any(&v) {
                    self.buff(t, 1)
                }
            }
            k::EVOHULK if self.energy[x.p()] > 0 => self.buff(c, 2),
            k::MARVELBOY => {
                let v: List<12> = self.allies(x.p()).iter().copied().filter(|&a| self.c(a).base == 1).collect();
                self.some(&v, 3, 1)
            }
            k::HTFS => {
                if x.n == 0 && self.board[x.l()][x.p()].len() == 4 {
                    self.m(c).n = 1;
                    self.double(c)
                } else {
                    self.buff(c, 1)
                }
            }
            k::THINGFS => {
                self.buff(c, 2);
                let me = self.power(c);
                let v: Vec<Id> = self.foes_here(c).iter().copied().filter(|&a| self.power(a) < me).collect();
                if x.n == 0 && !v.is_empty() && self.board[x.l()][x.p()].len() == 4 {
                    self.m(c).n = 1;
                    let t = self.rng.choice(&v);
                    self.destroy(&[t]);
                }
            }
            k::SSFS => {
                let v: Vec<Id> = self.others_here(c).iter().copied().filter(|&a| DEFS[self.c(a).t as usize].on_reveal && !self.c(a).silenced).collect();
                if !v.is_empty() && self.margin(x.l(), x.p()) > 0 {
                    let t = self.rng.choice(&v);
                    self.run_text(c, *self.c(t))
                }
            }
            k::HELLCOWFF => {
                for p in 0..2 {
                    for &a in self.revealed(x.l(), p).iter() {
                        if a != c {
                            self.buff(a, -1)
                        }
                    }
                }
                let mut v: Vec<Id> = vec![];
                for &a in self.others_here(c).iter() {
                    if self.power(a) <= 0 {
                        v.push(a)
                    }
                }
                self.destroy(&v);
            }
            k::MFFS => {
                let h = self.hand[x.p()];
                if let Some(t) = self.any(&h) {
                    if self.rng.below(2) == 1 {
                        self.gain(t, 3)
                    } else {
                        self.m(t).cost_mod -= 1
                    }
                }
            }
            k::NEBULA if self.played_here[x.l()][1 - x.p()] == 0 && !self.played_cards(x.p()).contains(&c) => self.buff(c, 2),
            k::REDHULK if self.energy[1 - x.p()] > 0 => self.buff(c, 3),
            k::GALACTUSFS => {
                for &h in self.in_play().iter() {
                    if h + 1 == x.n && self.margin(self.c(h).l(), x.p()) > 0 {
                        self.buff(c, 2)
                    }
                }
            }
            k::ADAMWARLOCK => {
                if self.margin(x.l(), x.p()) > 0 {
                    self.draw(x.p())
                } else {
                    self.buff(c, 1)
                }
            }
            _ => {}
        }
    }
    pub fn game_end(&mut self, c: Id) {
        let x = *self.c(c);
        match x.t {
            k::DRACULA => {
                let h = self.hand[x.p()];
                if let Some(t) = self.any(&h) {
                    self.discard(x.p(), &[t]);
                    self.buff(c, self.c(t).perm) // lue après la défausse : le +4 d'Apocalypse compte
                }
            }
            k::CAPTAINMARVEL | k::MARTYR => {
                let me = Some(if x.t == k::MARTYR { 1 - x.p() } else { x.p() });
                if self.leader() == me {
                    return;
                }
                for l in Self::elsewhere(x.l()) {
                    if self.shift(c, l, true) {
                        if self.leader() == me {
                            return;
                        }
                        self.shift(c, x.l(), true);
                    }
                }
            }
            _ => {}
        }
    }

    // ---------- coût et conditions ----------
    pub fn cost_fn(&self, c: Id, x: &Card) -> i64 {
        match x.t {
            k::DEATH => -self.destroyed_count,
            k::SASQUATCH => -(self.played_last_turn[x.p()] as i64),
            k::EVOABOMINATION => -(self.allies(1 - x.p()).iter().filter(|&&a| self.c(a).cut > 0 || self.c(a).neg > 0).count() as i64),
            k::STATURE if self.discard_count[1 - x.p()] > 0 => 1 - x.base,
            k::GRANDDESIGN => -self.made_n[x.p()],
            k::SPIDERSENSE => -self.glides[x.p()],
            k::SHEHULK => -self.unspent[x.p()],
            k::MONSTRO => self.deck[x.p()].last().map_or(0, |&t| -self.c(t).cost()),
            k::SIRPERCY => -(self.hand[x.p()].iter().filter(|&&t| t != c && self.c(t).base >= 4).count() as i64),
            k::WILSONFISK => {
                let best = [x.p(), 1 - x.p()].map(|q| self.allies(q).iter().map(|&a| self.c(a).perm + self.c(a).add).max());
                if best[0].is_some() && best[0] >= best[1] { 3 - x.base } else { 0 }
            }
            k::MOCKINGBIRD => -(self.allies(x.p()).iter().filter(|&&a| self.c(a).created).count() as i64),
            k::ELDERDRAGON => -(self.allies(x.p()).iter().map(|&a| self.c(a)).filter(|a| a.perm + a.add > DEFS[a.d as usize].power).count() as i64),
            k::SKAAR => -2 * self.allies(x.p()).iter().map(|&a| self.c(a)).filter(|a| a.perm + a.add >= 10).count() as i64,
            k::MILES if self.moved_turn == self.turn - 1 => 1 - x.base,
            _ => 0,
        }
    }
    pub fn cost_aura(&self, t: u16, x: &Card, v: i64) -> i64 {
        let ok = match t {
            k::SERA => true,
            k::RAVONNA => x.perm <= 1 && !x.skill(),
            _ => x.created, // Quinjet
        };
        v - (v > 1 && ok) as i64
    }
    pub fn card_can_play(&mut self, x: &Card, l: usize) -> bool {
        match x.t {
            k::IKARI => {
                self.ensure();
                self.revealed(l, 1 - x.p()).iter().any(|&a| self.c(a).cut > 0 || self.c(a).neg > 0)
            }
            k::CROSSBONES => self.margin(l, x.p()) > 0,
            k::SENTRY => l != 2,
            k::GIGANTO => l == 0,
            k::CULLOBSIDIAN => self.board[l][x.p()].iter().any(|&a| self.c(a).base == 1),
            k::INFINAUT => self.played_last_turn[x.p()] == 0,
            k::EBONYMAW => self.turn <= 3,
            _ => true,
        }
    }

    // ---------- Continu (uniquement self.acc, self.side, self.mult) ----------
    /// Effet Continu du texte `t`, porté par `c` (son propre texte, ou celui d'un allié pour Moonstone).
    pub fn ongoing(&mut self, c: Id, t: u16) {
        let x = *self.c(c);
        let (p, l) = (x.p(), x.l());
        match t {
            k::DARKHAWK => self.acc(c, 2 * self.deck[1 - p].len() as i64),
            // pendant la planification, les cartes posées face cachée comptent encore
            k::RONAN => {
                let n = self.hand[1 - p].len() + if self.resolving { 0 } else { self.played_cards(1 - p).len() };
                self.acc(c, 2 * n as i64)
            }
            k::POWERSTONE if self.stones[p] == 63 => {
                for &a in self.allies(p).iter() {
                    if self.c(a).d == k::THANOS {
                        self.acc(a, 10)
                    }
                }
            }
            k::WILDCHILD => self.acc(c, 4 * (self.discard_count[p] > 0) as i64 + 4 * (self.own_lost[p] > 0) as i64),
            k::INFECTION => self.acc(c, self.viruses[p]),
            k::FUXI => {
                for &a in self.others_here(c).iter() {
                    if self.c(a).d == k::LINLIE {
                        self.acc(a, 8)
                    }
                }
            }
            k::SPEED => self.acc(c, self.full_turns[p]),
            k::COLONELAMERICA => {
                for &a in self.others_here(c).iter() {
                    self.acc(a, self.disc_turns[p])
                }
            }
            k::GOLIATH => {
                let n = self.allies(p).iter().filter(|&&a| a != c && self.c(a).is_ongoing()).count();
                self.acc(c, n as i64)
            }
            k::MUSE => self.acc(c, 3 * self.lost_at[p].count_ones() as i64),
            k::STARBRAND => {
                for s in Self::elsewhere(l) {
                    self.side[s][1 - p] += 3
                }
            }
            k::DOOMWITCH => {
                for s in Self::elsewhere(l) {
                    self.side[s][1 - p] -= 4
                }
            }
            k::MOJO => {
                if (0..2).all(|q| self.revealed(l, q).len() == 4) {
                    self.acc(c, 6)
                }
            }
            k::ORKA => {
                if self.revealed(l, p).len() == 1 {
                    self.acc(c, 7)
                }
            }
            k::PYMARROW => {
                if self.revealed(l, p).len() == 4 {
                    self.acc(c, 3)
                }
            }
            k::VICTORIAHAND => {
                for &a in self.allies(p).iter() {
                    if self.c(a).gift {
                        self.acc(a, 2)
                    }
                }
            }
            k::MANTHING | k::USAGENT => {
                for &a in self.here(l).iter() {
                    if (self.c(a).base <= 3) == (t == k::MANTHING) {
                        self.acc(a, if t == k::MANTHING { -2 } else { -3 })
                    }
                }
            }
            k::REEDBEAST => {
                if !self.front(c) {
                    self.acc(c, self.allies(p).iter().filter(|&&a| self.c(a).created).count() as i64)
                }
            }
            k::IWNAMOR => {
                if !self.front(c) {
                    for s in 0..3 {
                        let top = |q: usize| self.revealed(s, q).iter().map(|&a| self.c(a).base).max().unwrap_or(-1);
                        if top(p) >= top(1 - p).max(0) {
                            self.acc(c, 2)
                        }
                    }
                }
            }
            k::MSMARVEL => {
                for s in 0..3 {
                    if s + 1 == l || l + 1 == s {
                        let mut v: Vec<i64> = self.revealed(s, p).iter().map(|&a| self.c(a).base).collect();
                        let n = v.len();
                        v.sort_unstable();
                        v.dedup();
                        if n >= 2 && v.len() == n {
                            self.side[s][p] += 6
                        }
                    }
                }
            }
            k::DAZZLER => self.acc(c, 2 * (0..3).filter(|&l| self.revealed(l, p).len() == 4).count() as i64),
            k::HYDRASTOMPER => self.acc(c, self.moved_count[p]),
            k::OZYMANDIAS => {
                for &a in self.allies(p).iter() {
                    if self.c(a).d == k::ROCK {
                        self.acc(a, 3)
                    }
                }
            }
            k::KNULL => self.acc(c, self.destroyed_power),
            k::ANTMAN => {
                if self.revealed(l, p).len() == 4 {
                    self.acc(c, 4)
                }
            }
            k::LIZARD => {
                if self.revealed(l, 1 - p).len() == 4 {
                    self.acc(c, -4)
                }
            }
            k::MRFANTASTIC => {
                for s in 0..3 {
                    if s + 1 == l || l + 1 == s {
                        self.side[s][p] += 3
                    }
                }
            }
            k::CAPTAIN => {
                for &a in self.others_here(c).iter() {
                    if self.c(a).is_ongoing() {
                        self.acc(a, 2)
                    }
                }
            }
            k::WARPATH => {
                if (0..3).any(|l| self.revealed(l, p).is_empty()) {
                    self.acc(c, 5)
                }
            }
            k::KLAW => {
                if l < 2 {
                    self.side[l + 1][p] += 6
                }
            }
            k::PUNISHER => self.acc(c, self.foes_here(c).len() as i64),
            k::KAZAR => {
                for &a in self.allies(p).iter() {
                    if self.c(a).base == 1 {
                        self.acc(a, 1)
                    }
                }
            }
            k::NAMOR => {
                if self.revealed(l, p).len() == 1 {
                    self.acc(c, 6)
                }
            }
            k::BLUEMARVEL => {
                for &a in self.allies(p).iter() {
                    if a != c {
                        self.acc(a, 1)
                    }
                }
            }
            k::EXCALIBUR => {
                for &a in self.allies(p).iter() {
                    if self.c(a).base >= 4 {
                        self.acc(a, 2)
                    }
                }
            }
            k::DOOMBOT2099 => {
                for &a in self.allies(p).iter() {
                    if a != c && matches!(self.c(a).d, k::DOCTORDOOM | k::DOCTORDOOM2099 | k::DOCTORDOOMDOOMSDAY | k::DOOMBOT | k::DOOMBOT2099) {
                        self.acc(a, 1)
                    }
                }
            }
            k::MORDRED => {
                let n = self.here(l).iter().filter(|&&a| self.c(a).base > x.base).count();
                self.acc(c, 2 * n as i64)
            }
            k::GORR => {
                let n = self.in_play().iter().filter(|&&a| !self.c(a).silenced && DEFS[self.c(a).t as usize].on_reveal).count();
                self.acc(c, 2 * n as i64)
            }
            k::MORBIUS => self.acc(c, 2 * self.discard_count[p]),
            k::PATRIOT => {
                for &a in self.allies(p).iter() {
                    if self.c(a).vanilla() {
                        self.acc(a, 2)
                    }
                }
            }
            k::DEVILDINO => self.acc(c, 2 * self.hand_size(p)),
            k::STRONGGUY => {
                if self.hand_size(p) <= 1 {
                    self.acc(c, 6)
                }
            }
            k::REDSKULL => {
                for &a in self.foes_here(c).iter() {
                    self.acc(a, 2)
                }
            }
            k::TYPHOIDMARY => {
                for &a in self.others_here(c).iter() {
                    self.acc(a, -2)
                }
            }
            _ => {}
        }
    }
    /// Après tous les autres Continu : dépend des puissances (Cerebro).
    /// Scorpion Brand New Day : les pertes des cartes de `o` sont multipliées par `n`.
    pub fn worsen(&mut self, o: usize, n: i64) {
        for &a in self.allies(o).iter() {
            let v = self.c(a).cut + self.c(a).neg;
            if v > 0 {
                self.acc(a, -v * (n - 1))
            }
        }
    }
    pub fn ongoing_late(&mut self, c: Id, t: u16) {
        if t == k::OMEGARED {
            let (l, p) = (self.c(c).l(), self.c(c).p());
            if self.raw_total(l, p) > self.raw_total(l, 1 - p) {
                for s in Self::elsewhere(l) {
                    self.side[s][p] += 3
                }
            }
            return;
        }
        let (l, p) = (self.c(c).l(), self.c(c).p());
        if t == k::CAPTAINCARTER {
            let v = self.c(c).perm + self.c(c).add;
            for &a in self.board[l][p].iter().skip(2).copied().collect::<Vec<_>>().iter() {
                if a != c && self.c(a).revealed {
                    self.acc(a, v)
                }
            }
            return;
        }
        if t == k::JACKFLAG {
            for &a in self.revealed(l, p).iter() {
                let x = self.c(a);
                if x.perm + x.add > DEFS[x.d as usize].power {
                    self.acc(a, 2)
                }
            }
            return;
        }
        if t == k::DIAMONDBACK {
            for &a in self.revealed(l, 1 - p).iter() {
                if self.c(a).cut + self.c(a).neg > 0 {
                    self.acc(a, -2)
                }
            }
            return;
        }
        if t == k::AJAX {
            let n = self.in_play().iter().filter(|&&a| self.c(a).cut + self.c(a).neg > 0).count();
            return self.acc(c, n as i64);
        }
        if t == k::LANCELOT {
            for &a in self.allies(self.c(c).p()).iter() {
                let x = self.c(a);
                if x.perm + x.add > DEFS[x.d as usize].power {
                    self.acc(a, 1)
                }
            }
            return;
        }
        let al = self.allies(self.c(c).p());
        let top = al.iter().map(|&a| self.c(a).perm + self.c(a).add).max().unwrap();
        let best: List<12> = al.iter().copied().filter(|&a| self.c(a).perm + self.c(a).add == top).collect();
        for &a in best.iter() {
            self.acc(a, 3)
        }
    }
}
