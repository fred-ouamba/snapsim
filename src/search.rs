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
    /// Plans supplémentaires proposés par la recherche en faisceau du bot planner (0 = le modèle seul).
    pub beam: usize,
    /// Dernier tour : largeur de la recherche de combos, et nombre de tours imaginés pour l'autre, qui prend le meilleur (0 = d'instinct).
    pub wide: usize,
    pub reply: usize,
    /// Avant-dernier tour : les `finals` meilleurs plans sont rejoués dans `depth` mondes où le dernier tour est réfléchi des deux côtés (0 = non).
    pub finals: usize,
    pub depth: usize,
}
pub struct Thought {
    /// (plan, note moyenne entre -1 et 1 : victoires, ou huitièmes de cubes si le modèle sait miser), du meilleur au moins bon.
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
    let world = |rng: &mut Rng| g.imagine(p, rng.next(), known);
    let last = g.turn >= g.last_turn();
    let mut plans: Vec<Vec<usize>> = vec![];
    for i in 0..b.plans {
        let mut w = world(&mut rng);
        let plan = play_turn(net, &mut w, p, &mut rng, if i == 0 { 0.0 } else { b.temp });
        if !plans.contains(&plan) {
            plans.push(plan)
        }
    }
    if b.beam > 0 {
        let (width, keep) = if last && b.wide > 0 { (b.wide, 2 * b.beam) } else { (5, b.beam) };
        for plan in crate::bots::plans(world(&mut rng), p, width, keep) {
            if !plans.contains(&plan) {
                plans.push(plan)
            }
        }
    }
    let mut sum = vec![0f64; plans.len()];
    for _ in 0..b.worlds {
        let mut w = world(&mut rng);
        if last && b.reply > 0 {
            reply(net, &mut w, 1 - p, &plans, b, &mut rng)
        } else {
            play_turn(net, &mut w, 1 - p, &mut rng, 1.0);
        }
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
            let stake = if net.bets() { x.cubes as f64 / 8.0 } else { 1.0 };
            *s += match (x.done, x.winner) {
                (true, Some(q)) => if q == p { stake } else { -stake },
                (true, None) => 0.0,
                _ => (net.eval(&mut x, p, false, true).1 - net.eval(&mut x, 1 - p, false, true).1) as f64 / 2.0,
            }
        }
    }
    let mut out: Vec<_> = plans.into_iter().zip(sum).map(|(p, s)| (p, s / b.worlds as f64)).collect();
    out.sort_by(|a, b| b.1.total_cmp(&a.1));
    if g.turn + 1 == g.last_turn() && b.depth > 0 && b.finals > 0 {
        out.truncate(b.finals);
        let mut sum = vec![0f64; out.len()];
        for k in 0..b.depth {
            let mut w = world(&mut rng);
            // l'autre joue d'instinct une fois sur deux, et sinon réfléchit aussi
            if b.reply > 0 && k % 2 == 1 {
                let ours: Vec<Vec<usize>> = out.iter().map(|x| x.0.clone()).collect();
                foresee(net, &mut w, 1 - p, &ours, b, &mut rng)
            } else {
                play_turn(net, &mut w, 1 - p, &mut rng, 1.0);
            }
            let luck = rng.next();
            for ((plan, _), s) in out.iter().zip(&mut sum) {
                let (mut x, mut rng) = (w.clone(), Rng(luck));
                for &a in plan {
                    x.act(p, a)
                }
                while !x.done {
                    if x.turn >= x.last_turn() {
                        finish(net, &mut x, b, &mut rng)
                    } else {
                        play_turn(net, &mut x, p, &mut rng, 1.0);
                        play_turn(net, &mut x, 1 - p, &mut rng, 1.0);
                    }
                }
                let stake = if net.bets() { x.cubes as f64 / 8.0 } else { 1.0 };
                *s += x.winner.map_or(0.0, |q| if q == p { stake } else { -stake })
            }
        }
        for (x, s) in out.iter_mut().zip(sum) {
            x.1 = s / b.depth as f64
        }
        out.sort_by(|a, b| b.1.total_cmp(&a.1))
    }
    Thought { plans: out }
}

/// Le dernier tour de l'autre joueur `o`, s'il réfléchit : parmi son tour d'instinct et ses combos, celui qui gagne le plus souvent contre
/// quelques-uns de nos tours possibles, sans savoir lequel on choisira ni comment tombera le hasard.
fn reply(net: &Net, w: &mut Game, o: usize, ours: &[Vec<usize>], b: Budget, rng: &mut Rng) {
    let v = turns(net, w, o, b, rng);
    for a in choose(w, o, &v, ours, rng) {
        w.act(o, a)
    }
}
/// L'avant-dernier tour de l'autre joueur, s'il réfléchit : le meilleur de ses tours possibles contre deux des nôtres, dernier tour réfléchi compris.
fn foresee(net: &Net, w: &mut Game, o: usize, ours: &[Vec<usize>], b: Budget, rng: &mut Rng) {
    let v = turns(net, w, o, b, rng);
    let short = Budget { wide: 21, reply: 3, ..b };
    let tries = [(0, rng.next()), (rng.below(ours.len()), rng.next())];
    let mut best = (f64::NEG_INFINITY, 0);
    for (i, plan) in v.iter().enumerate() {
        let mut s = rng.random() * 0.01;
        for &(j, luck) in &tries {
            let (mut x, mut r) = (w.clone(), Rng(luck));
            x.rng = Rng(r.next());
            for &a in &ours[j] {
                x.act(1 - o, a)
            }
            for &a in plan {
                x.act(o, a)
            }
            while !x.done {
                if x.turn >= x.last_turn() {
                    finish(net, &mut x, short, &mut r)
                } else {
                    play_turn(net, &mut x, o, &mut r, 1.0);
                    play_turn(net, &mut x, 1 - o, &mut r, 1.0);
                }
            }
            s += x.winner.map_or(0.0, |q| if q == o { 1.0 } else { -1.0 })
        }
        if s > best.0 {
            best = (s, i)
        }
    }
    for &a in &v[best.1] {
        w.act(o, a)
    }
}
/// Les deux joueurs réfléchissent à leur dernier tour, chacun sans connaître le choix de l'autre.
fn finish(net: &Net, w: &mut Game, b: Budget, rng: &mut Rng) {
    let v = [turns(net, w, 0, b, rng), turns(net, w, 1, b, rng)];
    let plan = [choose(w, 0, &v[0], &v[1], rng), choose(w, 1, &v[1], &v[0], rng)];
    for p in 0..2 {
        for &a in &plan[p] {
            w.act(p, a)
        }
    }
}
/// Son tour d'instinct, puis ses meilleurs combos.
fn turns(net: &Net, w: &Game, o: usize, b: Budget, rng: &mut Rng) -> Vec<Vec<usize>> {
    let mut v = vec![play_turn(net, &mut w.clone(), o, rng, 1.0)];
    for plan in crate::bots::plans(w.clone(), o, b.wide.max(5), b.reply) {
        if !v.contains(&plan) {
            v.push(plan)
        }
    }
    v
}
fn choose(w: &Game, o: usize, v: &[Vec<usize>], ours: &[Vec<usize>], rng: &mut Rng) -> Vec<usize> {
    let ours: Vec<(&Vec<usize>, u64)> = (0..4).map(|i| (&ours[if i == 0 { 0 } else { rng.below(ours.len()) }], rng.next())).collect();
    let mut best = (f64::NEG_INFINITY, 0);
    for (i, plan) in v.iter().enumerate() {
        let mut s = 0.0;
        for &(mine, luck) in &ours {
            let mut x = w.clone();
            x.rng = Rng(luck);
            for &a in mine {
                x.act(1 - o, a)
            }
            for &a in plan {
                x.act(o, a)
            }
            s += match x.winner {
                Some(q) if q == o => 1.0,
                Some(_) => -1.0,
                None => 0.0,
            }
        }
        s += rng.random() * 0.01;
        if s > best.0 {
            best = (s, i)
        }
    }
    v[best.1].clone()
}

fn p0(x: &Card) -> bool {
    x.owner == 0
}
/// Plateau vu par le joueur 0, en JSON. Les cartes adverses cachées n'y sont que des dos.
pub fn view(g: &mut Game) -> String {
    let legal = g.legal(0, false);
    let mut s = format!(
        "{{\"stay\":{},\"turn\":{},\"last\":{},\"energy\":{},\"next\":{},\"prio\":{},\"oppHand\":{},\"oppDeck\":{},\"deck\":{},\"dest\":{},\"done\":{},\"winner\":{},\"cubes\":{},\"pending\":{},\"snapped\":[{},{}],\"fled\":{}",
        !g.may_flee(), g.turn, g.last_turn(), g.energy[0], g.next_energy[0], g.priority, g.hand[1].len(), g.deck[1].len(), g.deck[0].len(),
        g.destroyed_count, g.done, g.winner.map_or(-1, |w| w as i64),
        g.cubes, g.pending, g.snapped[0], g.snapped[1], g.retreated.map_or(-1, |w| w as i64),
    );
    let card = |g: &mut Game, c: Id, cost: i64, extra: String| {
        let (pw, x) = (g.power(c), *g.c(c));
        let mut extra = extra;
        if g.absorbed.iter().any(|a| a.0 == c) {
            let v: Vec<String> = g.absorbed.iter().filter(|a| a.0 == c).map(|a| format!("[{},{}]", a.1, a.2)).collect();
            let _ = write!(extra, ",\"ab\":[{}]", v.join(","));
        }
        if x.evil > 0 && (p0(&x) || g.cast == WATCHED) {
            let _ = write!(extra, ",\"ev\":{}", x.evil);
        }
        if x.loc >= 0 && x.revealed || g.hand[0].contains(&c) || g.cast == WATCHED {
            let [had, now] = g.parts(c);
            let text = |v: &[(From, i64, usize)]| v.iter().filter(|x| x.1 != 0 || x.2 > 1).map(|&(from, v, n)| {
                let (k, i) = from.code();
                format!("[{k},{i},{v},{n}]")
            }).collect::<Vec<_>>().join(",");
            for (k, v) in [("w", &had), ("o", &now)] {
                if !v.is_empty() && (k == "w" || x.loc >= 0) {
                    let _ = write!(extra, ",\"{k}\":[{}]", text(v));
                }
            }
        }
        if x.loc >= 0 && x.revealed && g.heralds(c) {
            extra.push_str(",\"her\":1") // les deux joueurs le voient
        }
        if x.t == crate::cards::k::GALACTUSFS && x.n > 0 && ((x.n as usize) <= g.cards.len()) {
            let h = *g.c(x.n - 1);
            let _ = write!(extra, ",\"hd\":[{},{}]", h.d, if h.revealed && h.loc >= 0 { g.locs[h.l()] as i32 } else { -1 });
        }
        if x.judged && (p0(&x) || g.cast == WATCHED) {
            extra.push_str(",\"ar\":1")
        }
        if x.chosen && c < 24 && (p0(&x) || g.cast == WATCHED) {
            extra.push_str(",\"zo\":1"); // choisie par Zombie Galacti : son joueur le sait, pas l'autre
        }
        if x.loc >= 0 && !x.revealed && g.asleep.iter().any(|y| y.0 == c) {
            extra.push_str(",\"zz\":1");
        }
        if let Some((n, of)) = g.progress(c) {
            let _ = write!(extra, ",\"ob\":[{},{of}]", n.min(of));
        }
        if x.t == crate::cards::k::NICOMINORU && x.spell > 0 && !x.silenced {
            let (tag, all) = crate::cards::SPELLS[x.spell as usize - 1];
            let _ = write!(extra, ",\"sp\":[\"{tag}\",\"{all}\"]");
        }
        if x.t == crate::cards::k::REDONSLAUGHT && x.trio[0] > 0 {
            let _ = write!(extra, ",\"tr\":[{},{},{}]", x.trio[0], x.trio[1], x.trio[2]);
        }
        if x.t == crate::cards::k::ASKANISON {
            let _ = write!(extra, ",\"next\":{}", (1 + x.n).min(6));
        }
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
    let _ = write!(s, ",\"hand\":{}", list(hand));
    if g.cast != WATCHED {
        // les cartes que l'adversaire a dévoilées dans sa main
        let v: Vec<String> = g.hand[1].iter().filter(|&&c| g.c(c).shown).map(|&c| g.c(c).d.to_string()).collect();
        let _ = write!(s, ",\"known\":{}", list(v));
    }
    if g.cast == WATCHED {
        let mut other = vec![];
        for i in 0..g.hand[1].len() {
            let c = g.hand[1][i];
            let cost = g.cost(c);
            other.push(card(g, c, cost, String::new()))
        }
        let _ = write!(s, ",\"hand2\":{},\"energy2\":{}", list(other), g.energy[1]);
    }
    if let (true, Some(&c)) = (g.sees_top(0), g.deck[0].last()) {
        let _ = write!(s, ",\"top\":{}", g.c(c).d); // Howard the Duck
    }
    let left = (0..12).filter(|&c| g.c(c).chosen && g.deck[0].contains(&c)).count();
    let _ = write!(s, ",\"evil\":{},\"ill\":{left}", (0..12).filter(|&c| g.c(c).evil == 2).count());
    // ses 6 cartes EVIL (Sinister Six) déjà piochées : 1 à jouer, 2 jouée
    let v: Vec<String> = (0..12).filter(|&c| g.c(c).evil > 0).map(|c| format!("[{},{}]", g.c(c).d, g.c(c).evil)).collect();
    if !v.is_empty() {
        let _ = write!(s, ",\"evils\":{}", list(v));
    }
    if g.loader[0] || (g.cast == WATCHED && g.loader[1]) {
        // les tirs chargés de Thanos Fractured Frontier : ceux de l'autre restent secrets
        let v = [0, 1].map(|p| if g.loader[p] && (p == 0 || g.cast == WATCHED) { format!("[{}]", g.shots[p].iter().map(|x| x.to_string()).collect::<Vec<_>>().join(",")) } else { "null".into() });
        let _ = write!(s, ",\"shots\":[{},{}]", v[0], v[1]);
    }
    s.push_str(",\"locs\":[");
    // une carte dont le départ est prévu s'affiche déjà à l'arrivée
    let mut rows: [[Vec<String>; 2]; 3] = Default::default();
    for l in 0..3 {
        for p in 0..2 {
            for i in 0..g.board[l][p].len() {
                let c = g.board[l][p][i];
                let x = *g.c(c);
                if p == 1 && !x.revealed && g.cast != WATCHED {
                    rows[l][p].push("{\"h\":1}".to_string());
                    continue;
                }
                let k = l * 4 + i.min(3);
                let can = p == 0 && x.revealed;
                let mv: Vec<String> = (0..3).filter(|t| can && legal[MOVE0 + k * 3 + t]).map(|t| (MOVE0 + k * 3 + t).to_string()).collect();
                let plan = g.staged[p].iter().filter(|y| y.0 == c && p == 0).fold(-1, |m, y| match y.1 {
                    Plan::Move(t) => t as i32,
                    Plan::Activate if m < 0 => 3,
                    _ => m,
                });
                let act = if can && legal[ACTIVATE0 + k] { ACTIVATE0 + k } else { 0 };
                let at = if (0..3).contains(&plan) { plan as usize } else { l };
                let from = if at != l { format!(",\"at\":{l}") } else { String::new() }; // elle compte encore ici
                let s = card(g, c, x.cost(), format!(",\"mv\":{},\"act\":{act},\"plan\":{plan}{from}", list(mv)));
                rows[at][p].push(s)
            }
        }
    }
    let (extra, split) = g.extras();
    // [de quoi, son numéro, ajouté, multiplié par, combien de fois] pour chaque joueur ; `raw` : le total avant le partage de The Living Tribunal
    let more = |g: &mut Game, l: usize| {
        let mut t = String::new();
        if extra.iter().any(|x| x.0 == l) {
            let v = [0, 1].map(|p| extra.iter().filter(|x| (x.0, x.1) == (l, p)).map(|x| { let (k, i) = x.2.code(); format!("[{k},{i},{},{},{}]", x.3, x.4, x.5) }).collect::<Vec<_>>().join(","));
            let _ = write!(t, ",\"m\":[[{}],[{}]]", v[0], v[1]);
        }
        if (split[0] || split[1]) && !g.gone(l) {
            let v = [0, 1].map(|p| if split[p] { g.raw_total(l, p).to_string() } else { "null".into() });
            let _ = write!(t, ",\"raw\":[{},{}]", v[0], v[1]);
        }
        t
    };
    for l in 0..3 {
        let m = if g.at(l, crate::locations::CANCUN) { 0 } else { g.margin(l, 0).signum() }; // ne compte pas pour gagner
        let _ = write!(s, "{}{{\"k\":{},\"s\":{},\"pw\":[{},{}],\"lead\":{m}{},\"b\":[", if l > 0 { "," } else { "" },
            if g.open[l] { g.locs[l] } else { 0 }, if !g.open[l] && g.sees_locs(0) { g.locs[l] } else { 0 }, g.loc_power(l, 0), g.loc_power(l, 1), more(g, l));
        for p in 0..2 {
            let _ = write!(s, "{}{}", list(std::mem::take(&mut rows[l][p])), if p == 0 { "," } else { "]}" });
        }
    }
    let piles: Vec<String> = (0..2).map(|p| list(g.discarded[p].iter().map(|&c| g.c(c).d.to_string()).collect())).collect();
    // cartes détruites ou bannies, par propriétaire : [carte, bannie]
    let lost: Vec<String> = (0..2).map(|p| list(
        // détruites et pas revenues, puis bannies
        g.grave[p].iter().map(|&c| format!("[{},0]", g.c(c).d)).chain(g.lost[p].iter().map(|&(d, b)| format!("[{d},{}]", b as u8))).collect())).collect();
    let _ = write!(s, "],\"disc\":{},\"lost\":{}}}", list(piles), list(lost));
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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cards::DEFS;

    fn deck(s: &str) -> Vec<u16> {
        s.split(' ').map(|k| DEFS.iter().position(|d| d.key == k).unwrap() as u16).collect()
    }
    const ME: &str = "antman armor lizard colossus mrfantastic captain cosmo warpath ironman klaw onslaught spectrum";
    const A: &str = "wasp mistyknight squirrelgirl shocker mrsinister patriot brood mystique thing bluemarvel ultron doctordoom";
    const B: &str = "yondu elektra medusa starlord sentinel ironheart shangchi enchantress wong whitetiger gamora odin";

    /// Deux parties identiques aux yeux du joueur 0, avec des decks adverses différents : mêmes mondes imaginés.
    #[test]
    fn guess_never_depends_on_hidden_cards() {
        let known = [deck(ME), deck(A)];
        for seed in 0..20 {
            let l = Some([1u8; 3]);
            let mut a = Game::new([&deck(ME), &deck(A)], seed, l).unwrap();
            let mut b = Game::new([&deck(ME), &deck(B)], seed, l).unwrap();
            for turn in 0..5 {
                for s in 0..10 {
                    assert_eq!(a.guess(0, s, &known).state(), b.guess(0, s, &known).state(), "graine {seed} tour {turn}");
                }
                for f in [crate::bots::planner_turn, crate::bots::finisher_turn] {
                    let k = Some(&known[..]);
                    assert_eq!(f(&a, 0, &mut Rng(seed), k), f(&b, 0, &mut Rng(seed), k), "bot, graine {seed} tour {turn}");
                }
                for g in [&mut a, &mut b] {
                    let m = g.legal(0, false);
                    let x = (0..21).find(|&x| m[x]).unwrap_or(END_TURN);
                    g.act(0, x);
                    if x != END_TURN {
                        g.act(0, END_TURN)
                    }
                    g.act(1, END_TURN) // l'adversaire ne montre rien
                }
            }
        }
    }

    /// Le hasard à venir et les lieux cachés : deux parties qui ne diffèrent que par là donnent les mêmes mondes imaginés, donc le même coup,
    /// alors que la suite réelle n'est pas la même.
    #[test]
    fn luck_to_come_stays_unknown() {
        let mut rng = Rng(8);
        let mut split = 0;
        for seed in 0..300 {
            let d = [0, 1].map(|_| {
                let mut v = crate::cards::POOL.clone();
                rng.sample(&mut v, 12);
                v[..12].to_vec()
            });
            let mut a = Game::new([&d[0], &d[1]], seed, None).unwrap();
            while !a.done {
                let mut b = a.clone();
                b.rng = Rng(rng.next()); // un autre avenir
                if !a.sees_locs(0) {
                    let hidden = b.sample_locs(crate::locations::DRAFT.iter().copied().filter(|x| !a.locs.contains(x)).collect());
                    (0..3).filter(|&l| !a.open[l]).for_each(|l| b.locs[l] = hidden[l])
                }
                for s in 0..4 {
                    assert_eq!(a.guess(0, s, &d).state(), b.guess(0, s, &d).state(), "graine {seed} tour {}", a.turn)
                }
                for p in 0..2 {
                    let m = a.legal(p, false);
                    let v: Vec<usize> = (0..21).filter(|&x| m[x]).collect();
                    let plan = if v.is_empty() { vec![END_TURN] } else { vec![rng.choice(&v), END_TURN] };
                    for x in plan {
                        a.act(p, x);
                        b.act(p, x)
                    }
                }
                split += (a.state() != b.state()) as usize
            }
        }
        assert!(split > 1000, "{split}")
    }

    /// Même chose avec des cartes endormies : Supergiant au tour 1, puis une carte cachée différente de chaque côté.
    #[test]
    fn sleeping_cards_stay_hidden() {
        let d = |s: &str| deck(&format!("{s} supergiant {}", &ME[ME.find("armor").unwrap()..ME.rfind(' ').unwrap()]));
        let known = [deck(ME), deck(A)];
        for seed in 0..30 {
            let mut v = vec![];
            for foe in ["hulk", "wasp"] {
                let mut g = Game::new([&deck(ME), &d(foe)], seed, Some([1; 3])).unwrap();
                let find = |g: &Game, key: &str| (12..24).find(|&c| DEFS[g.c(c).d as usize].key == key).unwrap();
                let (s, x) = (find(&g, "supergiant"), find(&g, foe));
                for c in [s, x] {
                    g.deck[1].retain(|&y| y != c);
                    if let Some(i) = g.hand[1].iter().position(|&y| y == c) {
                        g.hand[1].remove(i);
                    }
                }
                while g.hand[1].len() > 2 {
                    let c = g.hand[1].remove(0);
                    g.deck[1].insert(0, c)
                }
                for c in [s, x] {
                    g.hand[1].push(c);
                    g.energy[1] = 20;
                    let i = g.hand[1].len() - 1;
                    g.act(1, i * 3);
                    g.act(0, END_TURN);
                    g.act(1, END_TURN)
                }
                assert!(!g.c(x).revealed && g.sleeping(0, 1) == 1);
                let w = g.determinize(0, 3);
                assert!(w.sleeping(0, 1) == 1 && w.board[0][1].len() == 2);
                v.push((0..12).map(|s| { let mut w = g.guess(0, s, &known); let l = w.legal(0, false); (w.board[0][1].iter().map(|&c| w.c(c).d).collect::<Vec<_>>(), l) }).collect::<Vec<_>>())
            }
            assert_eq!(v[0], v[1], "graine {seed}");
        }
    }

    /// Un deck connu avec 3 cartes changées reste reconnu, même quand une carte étrangère est vue.
    #[test]
    fn guess_tolerates_changed_cards() {
        let mut d = deck(A);
        let (x, y) = (deck(ME), deck(B));
        (d[0], d[1], d[2]) = (y[0], y[1], y[2]);
        let mut g = Game::new([&x, &d], 3, Some([1; 3])).unwrap();
        for c in 0..12u16 {
            let id = 12 + c;
            let k = g.c(id).d;
            g.m(id).seen = k == y[0] || k == d[5] || k == d[6];
        }
        let hits = (0..200).filter(|&s| {
            let w = g.guess(0, s, &[x.clone(), deck(A), y.clone()]);
            let hidden: Vec<u16> = (12..24).filter(|&c| !w.c(c).seen).map(|c| w.c(c).d).collect();
            hidden.iter().all(|h| deck(A).contains(h))
        }).count();
        assert!(hits > 180, "{hits}/200");
    }
}
