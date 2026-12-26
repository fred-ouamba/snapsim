//! Ce que chaque coup donnerait : l'aperçu (résoudre le tour juste après ce coup) et le plan (le meilleur tour complet
//! trouvé qui commence par ce coup). Calculé par le moteur, sans rien des cartes cachées : les cartes adverses inconnues
//! sont remplacées par des cartes sans effet, et l'adversaire est supposé ne rien jouer.
use crate::cards::{k, DEFS};
use crate::engine::*;
use crate::env::value;
use crate::util::Rng;

/// Par bloc : écart de puissance sur chaque lieu (échelle large, puis fine), et gain par rapport à finir le tour.
pub const BLOCK: usize = 7;
pub const N_LOOK: usize = 2 * BLOCK;
/// Le faisceau : tours gardés à chaque étape, et nombre d'étapes.
const WIDTH: usize = 3;
const DEPTH: usize = 4;

/// Le même monde quel que soit ce qui est caché : ne dépend que de ce que p voit.
fn visible(g: &Game, p: usize) -> Game {
    let mut g = g.clone();
    // ordre du deck : trié puis mélangé, sauf si Monstro en main révèle le coût de la carte du dessus
    let top = g.deck[p].last().map(|&c| g.c(c).cost()).filter(|_| g.hand[p].iter().any(|&c| g.c(c).t == k::MONSTRO));
    let mut d = std::mem::take(&mut g.deck[p]);
    d.sort_by_key(|&c| { let x = g.c(c); if x.fog { (u16::MAX, x.perm - x.root, x.cost_mod, c) } else { (x.d, x.perm, x.cost(), c) } });
    if let Some(i) = top.and_then(|t| d.iter().position(|&c| g.c(c).cost() == t)) {
        let n = d.len();
        d.swap(i, n - 1)
    }
    g.deck[p] = d;
    let mut g = g.determinize(p, 1);
    let blank = DEFS.iter().skip(1).position(|d| !d.ability && !d.token && d.cost == 4).unwrap() as u16 + 1;
    for c in g.hand[1 - p].iter().copied().chain(g.deck[1 - p].iter().copied()).collect::<Vec<_>>() {
        *g.m(c) = Card::new(blank, 1 - p)
    }
    for i in 0..g.asleep.len() {
        let c = g.asleep[i].0;
        if g.c(c).p() != p && !g.c(c).revealed && g.on_board(c) {
            let l = g.c(c).loc;
            *g.m(c) = Card::new(blank, 1 - p);
            g.m(c).loc = l
        }
    }
    g.energy[1 - p] = 0; // on suppose qu'il dépense tout (Red Hulk)
    g.rng = Rng(1);
    g
}

fn outcome(g: &Game, p: usize) -> ([i64; 3], f64) {
    let mut s = g.clone();
    s.rng = Rng(1);
    s.resolve();
    let v = value(&mut s, p) - 0.01 * s.unspent[p] as f64;
    ([s.margin(0, p), s.margin(1, p), s.margin(2, p)], v)
}

fn write(out: &mut [f32], (m, v): &([i64; 3], f64), end: f64) {
    for l in 0..3 {
        out[l] = (m[l] as f32 / 20.0).clamp(-5.0, 5.0);
        out[3 + l] = (m[l] as f32 / 3.0).tanh()
    }
    out[6] = ((v - end) * 2.0).clamp(-3.0, 3.0) as f32
}

/// `out` : N_ACTIONS lignes de N_LOOK valeurs. Les coups illégaux, le snap et la fuite restent à zéro.
/// `depth` 1 : aperçu seulement ; 2 : aperçu et plan.
pub fn look(g: &Game, p: usize, depth: u8, out: &mut [f32]) {
    out.fill(0.0);
    if depth == 0 || g.done || g.passed[p] {
        return;
    }
    let mut base = visible(g, p);
    let m = base.legal(p, false);
    let end = outcome(&base, p);
    write(&mut out[END_TURN * N_LOOK..], &end, end.1);
    if depth > 1 {
        write(&mut out[END_TURN * N_LOOK + BLOCK..], &end, end.1)
    }
    let mut best: Vec<(usize, ([i64; 3], f64))> = vec![];
    let mut front: Vec<(f64, usize, Game)> = vec![];
    for a in (0..N_ACTIONS).filter(|&a| m[a] && a != END_TURN) {
        let mut s = base.clone();
        s.act(p, a);
        let r = outcome(&s, p);
        write(&mut out[a * N_LOOK..], &r, end.1);
        front.push((r.1, best.len(), s));
        best.push((a, r))
    }
    if depth < 2 {
        return;
    }
    for _ in 1..DEPTH {
        front.sort_by(|a, b| b.0.total_cmp(&a.0));
        front.truncate(WIDTH);
        let mut next = vec![];
        for (_, root, mut s) in front {
            let m = s.legal(p, false);
            for a in (0..N_ACTIONS).filter(|&a| m[a] && a != END_TURN) {
                let mut t = s.clone();
                t.act(p, a);
                let r = outcome(&t, p);
                if r.1 > best[root].1 .1 {
                    best[root].1 = r
                }
                next.push((r.1, root, t))
            }
        }
        if next.is_empty() {
            break;
        }
        front = next
    }
    for (a, r) in &best {
        write(&mut out[a * N_LOOK + BLOCK..], r, end.1)
    }
}
