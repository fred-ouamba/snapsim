//! Interface de la page web : des commandes texte, des réponses JSON. Le joueur est J0, l'IA est J1.
use crate::cards::DEFS;
use crate::engine::*;
use crate::nn::Net;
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

fn run(a: &mut App, cmd: &str) -> Option<String> {
    let w: Vec<&str> = cmd.split(' ').collect();
    match w[0] {
        // known deck;deck;... : les decks que l'IA envisage pour l'adversaire
        "known" => {
            a.known = w[1].split(';').map(deck).collect::<Option<_>>()?;
            Some("{}".into())
        }
        // new deckJoueur deckIA graine
        "new" => {
            a.seed = w[3].parse().ok()?;
            let mut g = Game::new([&deck(w[1])?, &deck(w[2])?], a.seed, None).ok()?;
            g.trace = Some(vec![]);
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
        // think plans mondes tours : l'IA choisit, sans voir ce qui est posé face cachée
        "think" => {
            let g = a.g.as_ref()?;
            let b = Budget { plans: w[1].parse().ok()?, worlds: w[2].parse().ok()?, rollouts: w[3].parse().ok()?, temp: 1.3, beam: 6 };
            let t = think(a.net.as_ref()?, g, 1, b, Some(&a.known), a.seed ^ (g.turn as u64) << 40);
            let v: Vec<String> = t.plans.iter().take(4).map(|(p, q)| format!("{{\"q\":{q:.3},\"plan\":{p:?},\"x\":\"{}\"}}", describe(g, 1, p))).collect();
            Some(format!("{{\"plans\":[{}],\"n\":{}}}", v.join(","), t.plans.len()))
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
