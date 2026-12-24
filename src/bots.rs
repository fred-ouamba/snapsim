//! Bots à stratégie fixe, plus forts que le glouton. Pas de réseau : ils simulent avec le moteur.
//! - planner : construit des tours complets, les compare face à une réponse gloutonne, et garde le meilleur plateau.
//! - finisher : pareil, mais joue chaque partie jusqu'au bout avec une règle simple (la carte la plus chère d'abord),
//!   et garde le plan qui gagne le plus souvent.
//! Ils ne voient jamais la main adverse. `known` : None = ils connaissent la liste du deck adverse (entraînement et
//! mesures) ; sinon ils la devinent parmi ces decks, comme l'IA (sur la page). À graine égale, ils jouent toujours pareil.
use crate::cards::DEFS;
use crate::engine::*;
use crate::env::{greedy_action, value};
use crate::util::Rng;

/// Tours complets prometteurs (recherche en faisceau), du meilleur au moins bon plateau.
/// `base` est un monde imaginé où l'adversaire n'a encore rien posé.
pub fn plans(base: Game, p: usize, width: usize, keep: usize) -> Vec<Vec<usize>> {
    let score = |g: &Game| {
        let mut s = g.clone();
        s.rng = Rng(1);
        s.resolve();
        value(&mut s, p) - 0.01 * s.unspent[p] as f64
    };
    let mut all = vec![(score(&base), vec![])];
    let mut front = vec![(base, vec![])];
    for _ in 0..5 {
        let mut next: Vec<(f64, Game, Vec<usize>)> = vec![];
        for (g, plan) in &mut front {
            let m = g.legal(p, false);
            for a in (0..N_ACTIONS).filter(|&a| m[a] && a != END_TURN) {
                let mut s = g.clone();
                s.act(p, a);
                let v = score(&s);
                let mut q = plan.clone();
                q.push(a);
                next.push((v, s, q))
            }
        }
        next.sort_by(|a, b| b.0.total_cmp(&a.0));
        next.truncate(width);
        if next.is_empty() {
            break;
        }
        all.extend(next.iter().map(|x| (x.0, x.2.clone())));
        front = next.into_iter().map(|x| (x.1, x.2)).collect()
    }
    all.sort_by(|a, b| b.0.total_cmp(&a.0));
    all.truncate(keep);
    all.into_iter().map(|mut x| { x.1.push(END_TURN); x.1 }).collect()
}

/// Règle simple pour finir une partie : la carte jouable la plus chère, sur un lieu au hasard.
fn curve_turn(g: &mut Game, p: usize, rng: &mut Rng) {
    loop {
        let m = g.legal(p, false);
        let (mut best, mut opts) = (-1, [0usize; 24]);
        let mut n = 0;
        for a in (0..21).filter(|&a| m[a]) {
            let x = g.c(g.hand[p][a / 3]);
            let c = DEFS[x.d as usize].cost;
            if c > best {
                (best, n) = (c, 0)
            }
            if c == best {
                opts[n] = a;
                n += 1
            }
        }
        if n == 0 {
            // les capacités Activate disponibles, puis fin de tour
            match (ACTIVATE0..N_ACTIONS).find(|&a| m[a]) {
                Some(a) => g.act(p, a),
                None => return g.act(p, END_TURN),
            }
        } else {
            g.act(p, opts[rng.below(n)])
        }
    }
}

fn best_plan(cands: Vec<Vec<usize>>, worlds: usize, mut eval: impl FnMut(&[usize], usize) -> f64) -> Vec<usize> {
    let mut best = (f64::NEG_INFINITY, 0);
    for (i, c) in cands.iter().enumerate() {
        let s: f64 = (0..worlds).map(|w| eval(c, w)).sum();
        if s > best.0 {
            best = (s, i)
        }
    }
    cands.into_iter().nth(best.1).unwrap()
}

pub fn planner_turn(g: &Game, p: usize, rng: &mut Rng, known: Option<&[Vec<u16>]>) -> Vec<usize> {
    let c = plans(g.imagine(p, rng.next(), known), p, 5, 8);
    if c.len() == 1 {
        return c.into_iter().next().unwrap();
    }
    let worlds: Vec<Game> = (0..6).map(|_| {
        let mut w = g.imagine(p, rng.next(), known);
        while !w.passed[1 - p] {
            let a = greedy_action(&mut w, 1 - p, rng);
            w.act(1 - p, a)
        }
        w
    }).collect();
    best_plan(c, worlds.len(), |plan, i| {
        let mut w = worlds[i].clone();
        for &a in &plan[..plan.len() - 1] {
            w.act(p, a)
        }
        w.passed[p] = true;
        w.resolve();
        value(&mut w, p) - 0.01 * w.unspent[p] as f64
    })
}

pub fn finisher_turn(g: &Game, p: usize, rng: &mut Rng, known: Option<&[Vec<u16>]>) -> Vec<usize> {
    let c = plans(g.imagine(p, rng.next(), known), p, 5, 8);
    if c.len() == 1 {
        return c.into_iter().next().unwrap();
    }
    let worlds: Vec<(Game, u64)> = (0..32).map(|_| {
        let mut w = g.imagine(p, rng.next(), known);
        curve_turn(&mut w, 1 - p, rng);
        (w, rng.next())
    }).collect();
    best_plan(c, worlds.len(), |plan, i| {
        let (mut w, mut r) = (worlds[i].0.clone(), Rng(worlds[i].1));
        for &a in plan {
            w.act(p, a)
        }
        while !w.done {
            curve_turn(&mut w, p, &mut r);
            curve_turn(&mut w, 1 - p, &mut r)
        }
        match w.winner {
            Some(q) => (q == p) as u8 as f64,
            None => 0.5,
        }
    })
}
