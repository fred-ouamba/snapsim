//! Interface de la page web : des commandes texte, des réponses JSON. Le joueur est J0, son adversaire J1 ; dans une partie regardée, personne ne joue à la main.
use crate::cards::DEFS;
use crate::engine::*;
use crate::env::{greedy_action, random_action, Opponent};
use crate::nn::Net;
use crate::util::Rng;
use crate::search::*;

struct App {
    net: Option<Net>,
    known: Vec<Vec<u16>>,
    g: Option<Game>,
    /// Partie au début du tour, pour tout annuler.
    start: Option<Game>,
    seed: u64,
    out: String,
}
static mut APP: Option<App> = None;

#[allow(static_mut_refs)]
fn app() -> &'static mut App {
    // une page = un seul fil d'exécution
    unsafe { APP.get_or_insert_with(|| App { net: None, known: vec![], g: None, start: None, seed: 0, out: String::new() }) }
}
#[no_mangle]
pub extern "C" fn alloc(n: usize) -> *mut u8 {
    let mut v = Vec::<u8>::with_capacity(n);
    let p = v.as_mut_ptr();
    std::mem::forget(v);
    p
}
/// # Safety
/// p vient d'`alloc(n)` et n'est plus utilisé après.
#[no_mangle]
pub unsafe extern "C" fn load(p: *mut u8, n: usize) -> u32 {
    let b = Vec::from_raw_parts(p, n, n);
    app().net = Net::parse(&b);
    app().net.is_some() as u32
}
#[no_mangle]
pub extern "C" fn out_ptr() -> *const u8 {
    app().out.as_ptr()
}
/// # Safety
/// p vient d'`alloc(n)` et n'est plus utilisé après.
#[no_mangle]
pub unsafe extern "C" fn call(p: *mut u8, n: usize) -> usize {
    let cmd = String::from_utf8(Vec::from_raw_parts(p, n, n)).unwrap_or_default();
    let a = app();
    a.out = run(a, &cmd).unwrap_or_else(|| "{\"error\":true}".into());
    a.out.len()
}

fn deck(s: &str) -> Option<Vec<u16>> {
    s.split(',').map(|k| DEFS.iter().position(|d| d.key == k && !k.is_empty()).map(|i| i as u16)).collect()
}
fn steps(g: &mut Game) -> String {
    let t = g.trace.replace(vec![]).unwrap_or_default();
    let v: Vec<String> = t.iter().map(|s| format!("{{\"x\":\"{}\",\"v\":{}}}", s.text.replace('"', "'"), s.view.as_deref().unwrap_or("null"))).collect();
    format!("[{}]", v.join(","))
}

/// Le tour d'un bot, sans toucher à la partie.
/// Les bots de la page ne connaissent pas le deck adverse : ils le devinent, comme l'IA.
fn bot(g: &Game, kind: Opponent, p: usize, rng: &mut Rng, known: &[Vec<u16>]) -> Vec<usize> {
    let mut g = g.clone();
    g.trace = None;
    match kind {
        Opponent::Finisher => crate::bots::finisher_turn(&g, p, rng, Some(known)),
        Opponent::Planner => crate::bots::planner_turn(&g, p, rng, Some(known)),
        _ => {
            g = g.guess(p, rng.next(), known);
            let mut plan = vec![];
            while !plan.ends_with(&[END_TURN]) {
                let x = if kind == Opponent::Greedy { greedy_action(&mut g, p, rng) } else { random_action(&mut g, p, rng) };
                plan.push(x);
                g.act(p, x)
            }
            plan
        }
    }
}

fn run(a: &mut App, cmd: &str) -> Option<String> {
    // tuteur partie deck : ma partie en cours, telle que je la vois au début du tour, pour la reprendre dans le tuteur
    if let Some(d) = cmd.strip_prefix("tuteur partie ") {
        let g = a.start.as_ref().filter(|g| !g.done && g.cast != WATCHED)?;
        return Some(crate::engine::setup::command(None, &[], &format!("voir\n{}", crate::engine::setup::picture(g, &deck(d)?))));
    }
    // tuteur commande, puis la description de la partie (src/setup.rs) : ne touche pas à la partie en cours
    if let Some(x) = cmd.strip_prefix("tuteur ") {
        return Some(crate::engine::setup::command(a.net.as_ref(), &a.known, x));
    }
    let w: Vec<&str> = cmd.split(' ').collect();
    match w[0] {
        // known deck;deck;... : les decks que l'IA envisage pour l'adversaire
        "known" => {
            a.known = w[1].split(';').map(deck).collect::<Option<_>>()?;
            Some("{}".into())
        }
        // new deck1 deck2 graine [qui1 qui2] : qui = moi, ia, finisher, planner, greedy ou random
        "new" => {
            a.seed = w[3].parse().ok()?;
            let mut g = Game::new([&deck(w[1])?, &deck(w[2])?], a.seed, None).ok()?;
            g.trace = Some(vec![]);
            g.cast = match (w.get(4), w.get(5)) {
                (Some(&"moi"), Some(&"ia")) | (None, _) => 0,
                (Some(&"moi"), _) => 1,
                _ => WATCHED,
            };
            a.start = Some(g.clone());
            let v = view(&mut g);
            a.g = Some(g);
            Some(format!("{{\"view\":{v}}}"))
        }
        "act" => {
            let g = a.g.as_mut()?;
            let x: usize = w[1].parse().ok()?;
            if x >= N_ACTIONS || x == END_TURN || !g.legal(0, false)[x] {
                return None;
            }
            g.act(0, x);
            Some(format!("{{\"view\":{}}}", view(g)))
        }
        // snap joueur, flee joueur : 0 = toi, 1 = l'IA. Un snap ne s'annule pas.
        "snap" | "flee" => {
            let p: usize = w[1].parse().ok()?;
            let x = if w[0] == "snap" { SNAP } else { RETREAT };
            let g = a.g.as_mut()?;
            if p > 1 || !g.legal(p, true)[x] {
                return None;
            }
            g.act(p, x);
            if let Some(s) = &mut a.start {
                s.act(p, x)
            }
            Some(format!("{{\"view\":{}}}", view(g)))
        }
        "undo" => {
            a.g = a.start.clone();
            Some(format!("{{\"view\":{}}}", view(a.g.as_mut()?)))
        }
        // think plans mondes tours [joueur] : l'IA choisit, sans voir ce qui est posé face cachée
        "think" => {
            let g = a.g.as_ref()?;
            let b = Budget { plans: w[1].parse().ok()?, worlds: w[2].parse().ok()?, rollouts: w[3].parse().ok()?, temp: 1.3, beam: 6, wide: 24, reply: 6, finals: 4, depth: 24 };
            let who: usize = w.get(4).map_or(Some(1), |x| x.parse().ok()).filter(|&p| p < 2)?;
            let more = |i: usize| w.get(i).and_then(|x| x.parse().ok());
            let b = Budget { wide: more(5).unwrap_or(b.wide), reply: more(6).unwrap_or(b.reply), finals: more(7).unwrap_or(b.finals), depth: more(8).unwrap_or(b.depth), ..b };
            let t = think(a.net.as_ref()?, g, who, b, Some(&a.known), a.seed ^ (g.turn as u64) << 40 ^ (1 - who as u64) << 50);
            let v: Vec<String> = t.plans.iter().take(4).map(|(p, q)| format!("{{\"q\":{q:.3},\"plan\":{p:?},\"x\":\"{}\"}}", describe(g, who, p))).collect();
            Some(format!("{{\"plans\":[{}],\"n\":{}}}", v.join(","), t.plans.len()))
        }
        // bot genre joueur : le tour choisi par un bot
        "bot" => {
            let g = a.g.as_ref()?;
            let p: usize = w[2].parse().ok().filter(|&p| p < 2)?;
            let kind = Opponent::parse(w[1]).filter(|&k| k != Opponent::SelfPlay)?;
            let mut rng = Rng(a.seed ^ (g.turn as u64) << 40 ^ (p as u64 + 2) << 50);
            Some(format!("{{\"plan\":{:?}}}", bot(g, kind, p, &mut rng, &a.known)))
        }
        // both a,b,21 c,d,21 : joue les deux plans, choisis chacun sans voir l'autre, et résout le tour
        "both" => {
            let g = a.g.as_mut()?;
            for p in 0..2 {
                for x in w[1 + p].split(',') {
                    let x: usize = x.parse().ok()?;
                    if x >= N_ACTIONS || !g.legal(p, false)[x] {
                        return None;
                    }
                    g.act(p, x)
                }
            }
            let s = steps(g);
            a.start = Some(g.clone());
            Some(format!("{{\"steps\":{s},\"view\":{}}}", view(g)))
        }
        // end a,b,21 : joue le plan de l'IA et résout le tour
        "end" => {
            let g = a.g.as_mut()?;
            let plan: Vec<usize> = w[1].split(',').map(|x| x.parse().ok()).collect::<Option<_>>()?;
            g.act(0, END_TURN);
            for x in plan {
                if x >= N_ACTIONS || !g.legal(1, false)[x] {
                    return None;
                }
                g.act(1, x)
            }
            let s = steps(g);
            a.start = Some(g.clone());
            Some(format!("{{\"steps\":{s},\"view\":{}}}", view(g)))
        }
        _ => None,
    }
}
