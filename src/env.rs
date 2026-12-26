//! Observations, agents de référence et environnement vectorisé pour le self-play.
use crate::cards::{rule, DEFS};
use crate::engine::*;
use crate::util::Rng;

pub const DECK_SLOTS: usize = 20;
pub const DISCARD_SLOTS: usize = 8;
const OFF_OPP: usize = MAX_HAND + 12;
const OFF_DECK: usize = MAX_HAND + 24;
const OFF_DISCARD: usize = OFF_DECK + DECK_SLOTS;
pub const N_CARDS: usize = OFF_DISCARD + DISCARD_SLOTS;
pub const N_FEATS: usize = 11;
pub const N_LOC_FEATS: usize = 5;
pub const N_GLOB: usize = 18;

/// Tranches de sortie d'une observation. Le détail des champs est dans python/snapsim/__init__.py.
pub struct ObsOut<'a> {
    pub card_ids: &'a mut [i32],
    pub text_ids: &'a mut [i32],
    pub card_feats: &'a mut [f32],
    pub loc_ids: &'a mut [i32],
    pub loc_feats: &'a mut [f32],
    pub glob: &'a mut [f32],
    pub mask: &'a mut [bool],
}

fn clip(x: i64, scale: f64) -> f32 {
    (x as f64 / scale).clamp(-10.0, 10.0) as f32 // certaines combos donnent des puissances énormes
}

/// Observation du joueur p : rien de ce qu'il ne voit pas n'y entre.
pub fn observe(g: &mut Game, p: usize, snap: bool, out: &mut ObsOut) {
    let o = 1 - p;
    let mask = g.legal(p, snap);
    out.mask.copy_from_slice(&mask);
    out.card_ids.fill(0);
    out.text_ids.fill(0);
    out.card_feats.fill(0.0);
    let (turn, played) = (g.turn, g.played_cards(p));
    let mut put = |i: usize, x: &Card, cost: i64, power: i64, extra: [bool; 4], mine: bool| {
        out.card_ids[i] = x.d as i32;
        out.text_ids[i] = x.t as i32;
        let b = |v: bool| v as u8 as f32;
        out.card_feats[i * N_FEATS..(i + 1) * N_FEATS].copy_from_slice(&[
            1.0, (cost as f64 / 6.0) as f32, clip(power, 10.0), b(x.revealed), b(x.silenced), b(extra[0]), b(extra[1]),
            b(extra[2]), b(extra[3]), b(x.used), b(mine && x.quick == turn && x.has(rule::QUICKDRAW)),
        ])
    };
    for i in 0..g.hand[p].len() {
        let c = g.hand[p][i];
        let cost = g.cost(c);
        let x = *g.c(c);
        put(i, &x, cost, x.perm, [mask[i * 3..i * 3 + 3].contains(&true), false, false, false], true)
    }
    for l in 0..3 {
        out.loc_ids[l] = if g.open[l] { g.locs[l] as i32 } else { 0 };
        for i in 0..g.board[l][p].len() {
            let c = g.board[l][p][i];
            let (pw, x) = (g.power(c), *g.c(c));
            let planned = g.staged[p].iter().any(|y| y.0 == c && y.1 != Plan::Play);
            // au-delà de 4 : posée à la place d'une carte qui s'en va
            let at = if i < SLOTS { i } else { g.leaving(l, p)[i - SLOTS] as usize };
            let own = [false, mask[MOVE0 + (l * SLOTS + at) * 3..][..3].contains(&true), mask[ACTIVATE0 + l * SLOTS + at], planned];
            put(MAX_HAND + l * SLOTS + at, &x, x.cost(), pw, own, played.contains(&c))
        }
        let opp = g.revealed(l, o); // les cartes adverses non révélées restent cachées
        for (i, &c) in opp.iter().enumerate() {
            let (pw, x) = (g.power(c), *g.c(c));
            put(OFF_OPP + l * SLOTS + i, &x, x.cost(), pw, [false; 4], false)
        }
        out.loc_feats[l * N_LOC_FEATS..(l + 1) * N_LOC_FEATS].copy_from_slice(&[
            clip(g.loc_power(l, p), 20.0), clip(g.loc_power(l, o), 20.0), clip(g.margin(l, p), 20.0),
            SLOTS.saturating_sub(g.board[l][p].len()) as f32 / 4.0, (SLOTS - opp.len() - g.sleeping(l, o)) as f32 / 4.0,
        ])
    }
    // deck trié : l'ordre reste caché, et les cartes que personne ne connaît n'y sont pas
    let mut deck: Vec<Card> = g.deck[p].iter().map(|&c| *g.c(c)).filter(|x| !x.fog).collect();
    deck.sort_by_key(|x| (x.d, x.t, x.perm, x.cost()));
    for (i, x) in deck.iter().take(DECK_SLOTS).enumerate() {
        put(OFF_DECK + i, x, x.cost(), x.perm, [false; 4], false)
    }
    let pile = &g.discarded[p];
    for (i, &c) in pile[pile.len().saturating_sub(DISCARD_SLOTS)..].iter().enumerate() {
        let x = *g.c(c);
        put(OFF_DISCARD + i, &x, x.cost(), x.perm, [false; 4], false)
    }
    let b = |v: bool| v as u8 as f64;
    let glob: [f64; N_GLOB] = [
        g.turn as f64 / 6.0, g.last_turn() as f64 / 6.0, g.energy[p] as f64 / 6.0, g.next_energy[p] as f64 / 6.0,
        b(g.priority == p), (g.hand[o].len() + g.played_cards(o).len()) as f64 / 7.0, g.deck[o].len() as f64 / 12.0,
        g.destroyed_count as f64 / 10.0, (g.destroyed_power as f64 / 30.0).clamp(-10.0, 10.0),
        g.discard_count[p] as f64 / 5.0, g.discard_count[o] as f64 / 5.0, g.next_fx[p].len() as f64 / 2.0,
        g.next_fx[o].len() as f64 / 2.0, b(g.cloak.0 == g.turn) * (g.cloak.1 + 1) as f64 / 3.0,
        g.cubes as f64 / 8.0, g.pending as f64 / 2.0, b(g.snapped[p]), b(g.snapped[o]),
    ];
    for (a, v) in out.glob.iter_mut().zip(glob) {
        *a = v as f32
    }
}

// ================= agents de référence =================
/// 90 % du temps une action au hasard, sinon fin de tour. Ne snappe et ne fuit jamais.
pub fn random_action(g: &mut Game, p: usize, rng: &mut Rng) -> usize {
    let m = g.legal(p, false);
    let plays: Vec<usize> = (0..N_ACTIONS).filter(|&a| m[a] && a != END_TURN).collect();
    if !plays.is_empty() && rng.random() < 0.9 { rng.choice(&plays) } else { END_TURN }
}

pub fn value(g: &mut Game, p: usize) -> f64 {
    (0..3).fold(0.0, |v, l| {
        let d = g.margin(l, p).clamp(-200, 200) as f64;
        v + (1.0 / (1.0 + (-(d / 4.0).clamp(-60.0, 60.0)).exp()) + 0.005 * d)
    })
}

/// Joue le coup qui améliore le plus le plateau après sa résolution, sans voir le jeu adverse.
pub fn greedy_action(g: &mut Game, p: usize, rng: &mut Rng) -> usize {
    let m = g.legal(p, false);
    let base = g.determinize(p, rng.bits(32));
    let (mut best, mut best_v) = (END_TURN, -1e9);
    // même ordre que le moteur de référence : cartes, fin de tour, déplacements, activations
    for a in (0..N_ACTIONS).filter(|&a| m[a]) {
        let mut s = base.clone();
        s.rng = Rng(1);
        let before = s.energy[p];
        if a != END_TURN {
            s.act(p, a)
        }
        let spent = (before - s.energy[p]) as f64;
        s.resolve();
        let v = value(&mut s, p) + 0.01 * spent;
        if v > best_v {
            (best, best_v) = (a, v)
        }
    }
    best
}

#[derive(Clone, Copy, PartialEq)]
pub enum Opponent {
    SelfPlay,
    Greedy,
    Random,
    Planner,
    Finisher,
}
impl Opponent {
    pub fn parse(s: &str) -> Option<Opponent> {
        Some(match s {
            "self" => Opponent::SelfPlay,
            "greedy" => Opponent::Greedy,
            "random" => Opponent::Random,
            "planner" => Opponent::Planner,
            "finisher" => Opponent::Finisher,
            _ => return None,
        })
    }
    /// Le bot joue tout son tour, fin de tour comprise.
    pub fn turn(self, g: &mut Game, p: usize, rng: &mut Rng) {
        match self {
            Opponent::Planner | Opponent::Finisher => {
                let f = if self == Opponent::Planner { crate::bots::planner_turn } else { crate::bots::finisher_turn };
                for a in f(g, p, rng, None) {
                    g.act(p, a)
                }
            }
            _ => {
                let t = g.turn;
                while !g.done && g.turn == t && !g.passed[p] {
                    let a = if self == Opponent::Greedy { greedy_action(g, p, rng) } else { random_action(g, p, rng) };
                    g.act(p, a)
                }
            }
        }
    }
}

/// Adversaires possibles et leur poids : tiré au sort à chaque nouvelle partie.
pub type Mix = Vec<(Opponent, f64)>;

/// Decks tirés au sort à chaque partie : `random` = part de decks entièrement au hasard, `mutate` = part de decks connus
/// dont 1 à 6 cartes sont remplacées au hasard. Le reste : un deck de la liste, tel quel.
#[derive(Clone, Copy, Default)]
pub struct Shuffle {
    pub random: f64,
    pub mutate: f64,
}

/// Un deck pour la prochaine partie, et son numéro dans la liste (`pool.len()` s'il n'y est pas).
pub fn draw_deck(pool: &[Vec<u16>], how: Shuffle, rng: &mut Rng) -> (Vec<u16>, usize) {
    let i = rng.below(pool.len());
    if how.random + how.mutate <= 0.0 {
        return (pool[i].clone(), i);
    }
    let x = rng.random();
    let mut d = if x < how.random {
        vec![]
    } else if x < how.random + how.mutate {
        let mut d = pool[i].clone();
        for _ in 0..1 + rng.below(6) {
            let k = rng.below(d.len());
            d.swap_remove(k);
        }
        d
    } else {
        return (pool[i].clone(), i);
    };
    while d.len() < 12 {
        let c = 1 + rng.below(DEFS.len() - 1);
        if !DEFS[c].token && !d.contains(&(c as u16)) {
            d.push(c as u16)
        }
    }
    (d, pool.len())
}

/// Une partie en cours. Contre un bot, `seat` est la place de l'apprenant et le bot joue tout seul.
pub struct Env {
    pub g: Game,
    pub player: usize,
    pub seat: usize,
    pub decks: [usize; 2],
    pub rng: Rng,
    /// Adversaire de la partie en cours.
    pub opp: Opponent,
}

impl Env {
    pub fn new(pool: &[Vec<u16>], seed: u64, mix: &Mix, how: Shuffle) -> Env {
        let mut rng = Rng(seed);
        rng.next();
        let g = Game::new([&pool[0], &pool[0]], 0, None).unwrap();
        let mut e = Env { g, player: 0, seat: 0, decks: [0; 2], rng, opp: Opponent::SelfPlay };
        e.reset(pool, mix, how);
        e
    }
    pub fn reset(&mut self, pool: &[Vec<u16>], mix: &Mix, how: Shuffle) {
        let (a, i) = draw_deck(pool, how, &mut self.rng);
        let (b, j) = draw_deck(pool, how, &mut self.rng);
        self.decks = [i, j];
        self.g = Game::new([&a, &b], self.rng.next(), None).unwrap();
        self.seat = self.rng.below(2);
        if mix.len() > 1 {
            let mut x = self.rng.random() * mix.iter().map(|m| m.1).sum::<f64>();
            self.opp = mix.iter().find(|m| { x -= m.1; x < 0.0 }).unwrap_or(&mix[0]).0
        } else {
            self.opp = mix[0].0
        }
        self.player = if self.opp == Opponent::SelfPlay { self.rng.below(2) } else { self.seat };
        self.bot()
    }
    /// Le bot planifie tout son tour d'un coup ; ses cartes restent cachées pour l'apprenant.
    fn bot(&mut self) {
        if self.opp != Opponent::SelfPlay && !self.g.done {
            self.opp.turn(&mut self.g, 1 - self.seat, &mut self.rng)
        }
    }
    /// Renvoie vrai si la partie est finie. L'action doit être légale.
    pub fn step(&mut self, a: usize) -> bool {
        let turn = self.g.turn;
        self.g.act(self.player, a);
        if self.g.done {
            return true;
        }
        if self.opp != Opponent::SelfPlay {
            if self.g.turn != turn {
                self.bot()
            }
        } else if self.g.turn != turn {
            self.player = self.rng.below(2) // ordre de décision aléatoire, sans effet sur les règles
        } else if self.g.passed[self.player] {
            self.player = 1 - self.player
        }
        false
    }
    pub fn rewards(&self, snap: bool) -> [f32; 2] {
        let mut r = [0.0; 2];
        if let Some(w) = self.g.winner {
            let v = if snap { self.g.cubes as f32 / 8.0 } else { 1.0 };
            (r[w], r[1 - w]) = (v, -v)
        }
        r
    }
}

