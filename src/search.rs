//! Réfléchir avant de jouer (même méthode que python/snapsim/search.py), et description du plateau pour la page.
use crate::cards::DEFS;
use crate::engine::*;
use crate::nn::Net;
use crate::util::Rng;
use std::fmt::Write;

#[derive(Clone, Copy)]
pub struct Budget {
    pub plans: usize,
    pub worlds: usize,
    pub rollouts: usize,
    pub temp: f32,
}
pub struct Thought {
    /// (plan, note moyenne entre -1 et 1), du meilleur au moins bon.
    pub plans: Vec<(Vec<usize>, f64)>,
}

/// Le modèle planifie tout un tour, fin de tour comprise. temp = 0 : toujours son coup préféré.
pub fn play_turn(net: &Net, g: &mut Game, p: usize, rng: &mut Rng, temp: f32) -> Vec<usize> {
    let mut out = vec![];
    loop {
        let (lg, _) = net.eval(g, p, true, false);
        let (mut best, mut top) = (END_TURN, f32::NEG_INFINITY);
        for (a, &v) in lg.iter().enumerate().filter(|x| x.1.is_finite()) {
            let v = if temp > 0.0 { v / temp - (-(rng.random().clamp(1e-12, 1.0 - 1e-12)).ln()).ln() as f32 } else { v };
            if v > top {
                (best, top) = (a, v)
            }
        }
        g.act(p, best);
        out.push(best);
        if best == END_TURN {
            return out;
        }
    }
}

/// `known` : None = la liste du deck adverse est connue ; sinon, l'IA la devine parmi ces decks et les cartes vues.
pub fn think(net: &Net, g: &Game, p: usize, b: Budget, known: Option<&[Vec<u16>]>, seed: u64) -> Thought {
    let mut rng = Rng(seed);
    let world = |rng: &mut Rng| match known {
        None => g.determinize(p, rng.next()),
        Some(k) => g.guess(p, rng.next(), k),
    };
    let mut plans: Vec<Vec<usize>> = vec![];
    for i in 0..b.plans {
        let mut w = world(&mut rng);
        let plan = play_turn(net, &mut w, p, &mut rng, if i == 0 { 0.0 } else { b.temp });
        if !plans.contains(&plan) {
            plans.push(plan)
        }
    }
    let mut sum = vec![0f64; plans.len()];
    for _ in 0..b.worlds {
        let mut w = world(&mut rng);
        play_turn(net, &mut w, 1 - p, &mut rng, 1.0);
        for (plan, s) in plans.iter().zip(&mut sum) {
            let mut x = w.clone();
            for &a in plan {
                x.act(p, a)
            }
            for _ in 0..b.rollouts {
                if !x.done {
                    play_turn(net, &mut x, p, &mut rng, 1.0);
                    play_turn(net, &mut x, 1 - p, &mut rng, 1.0);
                }
            }
            *s += match (x.done, x.winner) {
                (true, Some(q)) => if q == p { 1.0 } else { -1.0 },
                (true, None) => 0.0,
                _ => (net.eval(&mut x, p, false, true).1 - net.eval(&mut x, 1 - p, false, true).1) as f64 / 2.0,
            }
        }
    }
    let mut out: Vec<_> = plans.into_iter().zip(sum).map(|(p, s)| (p, s / b.worlds as f64)).collect();
    out.sort_by(|a, b| b.1.total_cmp(&a.1));
    Thought { plans: out }
}

/// Plateau vu par le joueur 0, en JSON. Les cartes adverses cachées n'y sont que des dos.
pub fn view(g: &mut Game) -> String {
    let legal = g.legal(0, false);
    let mut s = format!(
        "{{\"turn\":{},\"last\":{},\"energy\":{},\"next\":{},\"prio\":{},\"oppHand\":{},\"oppDeck\":{},\"deck\":{},\"dest\":{},\"done\":{},\"winner\":{}",
        g.turn, g.last_turn(), g.energy[0], g.next_energy[0], g.priority, g.hand[1].len(), g.deck[1].len(), g.deck[0].len(),
        g.destroyed_count, g.done, g.winner.map_or(-1, |w| w as i64),
    );
    let card = |g: &mut Game, c: Id, cost: i64, extra: String| {
        let (pw, x) = (g.power(c), *g.c(c));
        format!(
            "{{\"u\":{c},\"d\":{},\"t\":{},\"c\":{cost},\"p\":{pw},\"r\":{},\"s\":{},\"used\":{}{extra}}}",
            x.d, x.t, x.revealed, x.silenced, x.used
        )
    };
    let list = |v: Vec<String>| format!("[{}]", v.join(","));
    let mut hand = vec![];
    for i in 0..g.hand[0].len() {
        let c = g.hand[0][i];
        let cost = g.cost(c);
        let to: Vec<String> = (0..3).filter(|l| legal[i * 3 + l]).map(|l| (i * 3 + l).to_string()).collect();
        hand.push(card(g, c, cost, format!(",\"to\":{}", list(to))))
    }
    let _ = write!(s, ",\"hand\":{},\"locs\":[", list(hand));
    for l in 0..3 {
        let m = g.margin(l, 0).signum();
        let _ = write!(s, "{}{{\"k\":{},\"pw\":[{},{}],\"lead\":{m},\"b\":[", if l > 0 { "," } else { "" },
            if g.open[l] { g.locs[l] } else { 0 }, g.loc_power(l, 0), g.loc_power(l, 1));
        for p in 0..2 {
            let mut v = vec![];
            for i in 0..g.board[l][p].len() {
                let c = g.board[l][p][i];
                let x = *g.c(c);
                if p == 1 && !x.revealed {
                    v.push("{\"h\":1}".to_string());
                    continue;
                }
                let k = l * 4 + i;
                let mv: Vec<String> = (0..3).filter(|t| p == 0 && legal[MOVE0 + k * 3 + t]).map(|t| (MOVE0 + k * 3 + t).to_string()).collect();
                let plan = g.staged[p].iter().filter(|y| y.0 == c && p == 0).find_map(|y| match y.1 {
                    Plan::Move(t) => Some(t as i32),
                    Plan::Activate => Some(3),
                    _ => None,
                });
                let act = if p == 0 && legal[ACTIVATE0 + k] { ACTIVATE0 + k } else { 0 };
                v.push(card(g, c, x.cost(), format!(",\"mv\":{},\"act\":{act},\"plan\":{}", list(mv), plan.unwrap_or(-1))))
            }
            let _ = write!(s, "{}{}", list(v), if p == 0 { "," } else { "]}" });
        }
    }
    let piles: Vec<String> = (0..2).map(|p| list(g.discarded[p].iter().map(|&c| g.c(c).d.to_string()).collect())).collect();
    let _ = write!(s, "],\"disc\":{}}}", list(piles));
    s
}

/// Un plan en français, par exemple « Medusa sur @3@, puis active Maverick ».
pub fn describe(g: &Game, p: usize, plan: &[usize]) -> String {
    let mut g = g.clone();
    g.trace = None;
    g.passed = [false; 2];
    let nm = |g: &Game, c: Id| DEFS[g.c(c).d as usize].name;
    let place = |g: &Game, l: usize| if g.open[l] { format!("@{}@", g.locs[l]) } else { format!("le lieu {}", l + 1) };
    let mut v = vec![];
    for &a in plan.iter().filter(|&&a| a != END_TURN) {
        v.push(if a >= ACTIVATE0 {
            format!("active {}", nm(&g, g.board[(a - ACTIVATE0) / 4][p][(a - ACTIVATE0) % 4]))
        } else if a >= MOVE0 {
            let i = (a - MOVE0) / 3;
            format!("déplace {} vers {}", nm(&g, g.board[i / 4][p][i % 4]), place(&g, (a - MOVE0) % 3))
        } else {
            format!("{} sur {}", nm(&g, g.hand[p][a / 3]), place(&g, a % 3))
        });
        g.act(p, a)
    }
    if v.is_empty() { "ne rien jouer".into() } else { v.join(", puis ") }
}
