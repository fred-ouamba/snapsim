//! Tuteur : construire une partie à partir d'une description, demander conseil, faire avancer d'un tour, puis redécrire le résultat.
//! Module enfant d'`engine` (il touche à des champs privés). Rien n'est gardé ici : chaque commande porte toute la situation, donc le
//! moteur ne connaît que ce que l'utilisateur a saisi. L'utilisateur est toujours le joueur 0.
//!
//! La description, une ligne par élément :
//!     g turn=5 energy=5 prio=1 hand1=4 ...    valeurs de la partie ; ce qui manque prend une valeur logique
//!     deck a,b,c...                           mes 12 cartes
//!     locs xandar ? ?                         les 3 lieux, « ? » = pas encore révélé
//!     c s=0 z=h d=wong perm=4 ...             une carte. s = de quel côté ; z = h main, k deck, 0 à 2 lieu, x défaussée, g détruite, b bannie
//! `p` et `c` d'une carte = puissance et coût affichés, que le moteur traduit en puissance et coût propres. Chez l'adversaire, z=h veut dire
//! « déjà vue, en main ou dans le deck ». Les réponses sont en JSON, et les champs qui commencent par « _ » sont calculés.
use super::*;
use crate::nn::Net;
use crate::search::{describe, play_turn, think, Budget};
use std::fmt::Write;

type Fields = Vec<(String, String)>;
/// Champs d'une carte qui passent tels quels de la description au moteur.
const F: [&str; 34] = ["perm", "base", "cm", "root", "times", "cut", "sil", "cr", "moved", "used", "disp", "mordo", "ch", "n", "mark", "quick", "sur",
    "roam", "cheap", "less", "evil", "stole", "due", "spot", "sp", "past", "gift", "trio", "ban", "nb", "died", "ar", "sh", "seq"];
/// Zones, dans l'ordre d'écriture.
const ZONES: [char; 8] = ['h', '0', '1', '2', 'x', 'g', 'b', 'k'];
/// Un héraut de Galactus First Steps qui n'est plus en jeu.
const LOST_HERALD: u16 = 60000;
/// Une carte adverse posée sans être montrée.
const UNKNOWN: Id = Id::MAX;
/// Tirages comparés pour savoir ce qui est dû au hasard.
const RUNS: u64 = 32;

fn read(x: &Card) -> [i64; F.len()] {
    [x.perm, x.base, x.cost_mod, x.root, x.times, x.cut, x.silenced as i64, x.created as i64, x.moved as i64, x.used as i64, x.displaced as i64,
        x.mordo as i64, x.chosen as i64, x.n as i64, x.mark as i64, x.quick as i64, x.surged as i64, x.roam as i64, x.cheap as i64, x.less as i64,
        x.evil as i64, x.stole as i64, x.due as i64, x.spot as i64, x.spell as i64, x.past as i64, x.gift as i64, x.trio.iter().rev().fold(0, |v, &t| v * 1000 + t as i64), x.ban as i64, x.numbed as i64, x.died as i64, (x.judged && x.owner == 0) as i64, x.shown as i64, x.seq as i64]
}
fn write(x: &mut Card, key: &str, v: i64) {
    let small = v.clamp(-100, 100) as i8;
    let big = v.clamp(-CAP, CAP);
    let b = v != 0;
    match key {
        "perm" => x.perm = big,
        "base" => x.base = v.clamp(-99, 99),
        "cm" => x.cost_mod = v.clamp(-99, 99),
        "root" => x.root = big,
        "times" => x.times = v.clamp(0, CAP),
        "cut" => x.cut = v.clamp(0, CAP),
        "sil" => x.silenced = b,
        "sh" => x.shown = b,
        "cr" => x.created = b,
        "moved" => x.moved = b,
        "used" => x.used = b,
        "disp" => x.displaced = b,
        "mordo" => x.mordo = b,
        "ch" => x.chosen = b,
        "n" => x.n = v.clamp(0, 60000) as u16,
        "mark" => x.mark = small,
        "quick" => x.quick = small as i32,
        "sur" => x.surged = b,
        "roam" => x.roam = small,
        "cheap" => x.cheap = small,
        "less" => x.less = small,
        "evil" => x.evil = v.clamp(0, 2) as u8,
        "stole" => x.stole = b,
        "due" => x.due = small,
        "spot" => x.spot = v.clamp(0, 2) as u8,
        "sp" => x.spell = v.clamp(0, 7) as u8,
        "past" => x.past = v.clamp(0, 254) as u8,
        "gift" => x.gift = b,
        "nb" => x.numbed = b,
        "trio" => x.trio = [1, 1000, 1_000_000].map(|k| (v.max(0) / k % 1000).min(DEFS.len() as i64 - 1) as u16),
        "ban" => x.ban = small,
        "died" => x.died = small,
        "ar" => x.judged = b,
        "seq" => x.seq = v.clamp(0, 1 << 20) as u32,
        _ => {}
    }
}

fn js(s: &str) -> String {
    format!("\"{}\"", s.replace('\\', "\\\\").replace('"', "\\\"").replace('\n', " "))
}
fn list<T: AsRef<str>>(v: &[T]) -> String {
    format!("[{}]", v.iter().map(|x| x.as_ref()).collect::<Vec<_>>().join(","))
}
fn pair<T: std::fmt::Display>(v: [T; 2]) -> String {
    format!("[{},{}]", v[0], v[1])
}
fn card_key(s: &str) -> Result<u16, String> {
    (1..DEFS.len()).find(|&i| DEFS[i].key == s).map(|i| i as u16).ok_or(format!("Carte inconnue : {s}."))
}
fn name(d: u16) -> &'static str {
    DEFS[d as usize].name
}
fn is_stone(d: u16) -> bool {
    crate::cards::STONES.contains(&d)
}
/// Cartes mélangées dans un deck au début de la partie : pierres de Thanos, Ancient Arcana d'Agamotto.
const PACKS: [(u16, &[u16]); 2] = [(k::THANOS, &crate::cards::STONES), (k::AGAMOTTO, &crate::cards::ARCANA)];
fn is_extra(d: u16) -> bool {
    d == k::KANG || PACKS.iter().any(|x| x.1.contains(&d))
}

fn get<'a>(v: &'a Fields, key: &str) -> Option<&'a str> {
    v.iter().find(|x| x.0 == key).map(|x| x.1.as_str())
}
fn num(v: &Fields, key: &str) -> Option<i64> {
    get(v, key).and_then(|x| x.parse().ok())
}
fn set(v: &mut Fields, key: &str, x: impl ToString) {
    v.retain(|y| y.0 != key);
    v.push((key.into(), x.to_string()))
}

#[derive(Clone, Default)]
pub struct Desc {
    g: Fields,
    deck: Vec<u16>,
    locs: [u8; 3],
    cards: Vec<Fields>,
}
/// Un coup déclaré : joué, déplacé ou activé.
struct Move {
    side: usize,
    kind: String,
    /// Rang de la carte dans la description, ou carte adverse encore jamais vue.
    at: Option<usize>,
    d: Option<u16>,
    created: bool,
    loc: usize,
}
#[derive(Default)]
struct Order {
    moves: Vec<Move>,
    next: u8,
    seed: u64,
}

fn parse(text: &str) -> Result<(Desc, Order), String> {
    let (mut d, mut o) = (Desc::default(), Order::default());
    for line in text.lines() {
        let mut w = line.split_whitespace();
        let kind = w.next().unwrap_or("");
        let rest: Vec<&str> = w.collect();
        let kv = || -> Fields { rest.iter().filter_map(|x| x.split_once('=')).map(|(a, b)| (a.to_string(), b.to_string())).collect() };
        let place = |s: &str| if s == "?" { Ok(0) } else { loc_index(s).ok_or(format!("Lieu inconnu : {s}.")) };
        match kind {
            "g" => d.g = kv(),
            "deck" => d.deck = rest.first().unwrap_or(&"").split(',').filter(|x| !x.is_empty()).map(card_key).collect::<Result<_, _>>()?,
            "locs" => {
                for (i, s) in rest.iter().take(3).enumerate() {
                    d.locs[i] = place(s)?
                }
            }
            "c" => d.cards.push(kv()),
            "next" => o.next = place(rest.first().unwrap_or(&"?"))?,
            "seed" => o.seed = rest.first().and_then(|x| x.parse().ok()).unwrap_or(0),
            "m" => {
                let v = kv();
                o.moves.push(Move {
                    side: (num(&v, "s") == Some(1)) as usize,
                    kind: get(&v, "k").unwrap_or("").into(),
                    at: num(&v, "i").map(|i| i.max(0) as usize),
                    d: get(&v, "d").map(card_key).transpose()?,
                    created: num(&v, "cr") == Some(1),
                    loc: num(&v, "l").unwrap_or(0).clamp(0, 2) as usize,
                })
            }
            _ => {}
        }
    }
    if d.cards.len() > 200 {
        return Err("Il y a trop de cartes.".into());
    }
    Ok((d, o))
}

struct Built {
    d: Desc,
    g: Game,
    /// La carte du moteur de chaque ligne de la description.
    ids: Vec<Id>,
    notes: Vec<String>,
    /// Personne ne mène : on ne peut pas deviner qui révèle en premier.
    tie: bool,
}

fn place_name(g: &Game, l: usize) -> String {
    if g.open[l] { format!("@{}@", g.locs[l]) } else { format!("Le lieu {}", l + 1) }
}

/// Une partie vide au bon tour, sans aucun effet de début de partie.
fn blank(deck: &[u16]) -> Result<Game, String> {
    let foe: Vec<u16> = POOL.iter().copied().filter(|&d| !DEFS[d as usize].ability).chain(POOL.iter().copied()).fold(vec![], |mut v, d| {
        if v.len() < 12 && !v.contains(&d) {
            v.push(d)
        }
        v
    });
    let mut g = Game::new([deck, &foe], 1, Some([loc::RUINS; 3])).map_err(|_| "Il faut un deck de 12 cartes différentes.".to_string())?;
    g.cards = deck.iter().map(|&d| Card::new(d, 0)).chain(foe.iter().map(|&d| Card::new(d, 1))).collect();
    g.deck = Default::default();
    g.hand = Default::default();
    g.discarded = Default::default();
    g.board = Default::default();
    (g.energy, g.next_energy, g.seq, g.moved_turn, g.priority) = ([0; 2], [0; 2], 0, -9, 0);
    (g.loc_used, g.drawn_last, g.opening) = ([[0; 2]; 3], [None; 2], Default::default());
    g.trace = None;
    g.dirty = true;
    Ok(g)
}

fn build(mut d: Desc) -> Result<Built, String> {
    let mut notes = vec![];
    if d.deck.len() != 12 {
        return Err(format!("Choisis ton deck : il faut 12 cartes, il y en a {}.", d.deck.len()));
    }
    let mut g = blank(&d.deck)?;
    let val = |k: &str| num(&d.g, k);
    let turn = val("turn").unwrap_or(1);
    g.turn = turn.clamp(1, 7) as i32;
    for l in 0..3 {
        (g.locs[l], g.open[l]) = (d.locs[l].max(1), d.locs[l] > 0);
        // révélé à son tour ; Flooding n'arrive qu'en cours de partie
        g.loc_mark[l] = if d.locs[l] == loc::FLOODING { g.turn - 1 } else { (l as i32 + 1).min(g.turn) }
    }
    let ints = |k: &str| -> Vec<i32> { get(&d.g, k).unwrap_or("").split('.').filter_map(|x| x.parse().ok()).collect() };
    for (l, &v) in ints("mk").iter().take(3).enumerate() {
        g.loc_mark[l] = v.clamp(-9, g.turn)
    }
    for (i, &v) in ints("lu").iter().take(6).enumerate() {
        g.loc_used[i / 2][i % 2] = v.clamp(0, 9)
    }
    if turn != g.turn as i64 || g.turn > g.last_turn() {
        return Err(if g.turn == 7 { "Le tour 7 n'existe qu'avec le lieu Limbo : indique-le d'abord.".into() } else { "Le tour va de 1 à 6 (7 avec Limbo).".to_string() });
    }

    // ---- chaque carte reçoit une place : 0 à 11 pour mon deck, 12 à 23 pour le sien, puis les cartes créées
    let mut taken = [false; 24];
    let mut ids: Vec<Id> = vec![];
    let mut shown: Vec<u16> = vec![]; // cartes du deck adverse déjà vues
    for i in 0..d.cards.len() {
        let e = &d.cards[i];
        let s = (num(e, "s") == Some(1)) as usize;
        let from = num(e, "os").map_or(s, |x| x.clamp(0, 1) as usize);
        let z = get(e, "z").and_then(|z| z.chars().next()).filter(|z| ZONES.contains(z)).ok_or("Une carte n'a pas de place.")?;
        let asleep = num(e, "zz").unwrap_or(0) > 0;
        if num(e, "hid") == Some(1) {
            // carte adverse face cachée : on ne sait pas laquelle
            let j = (12..24).find(|&j| !taken[j]).ok_or("Toutes les cartes de l'adversaire sont déjà connues : cette carte cachée est en trop.")?;
            if s == 0 || !z.is_ascii_digit() {
                return Err("Seule une carte adverse sur un lieu peut être inconnue.".into());
            }
            taken[j] = true;
            ids.push(j as Id);
            continue;
        }
        let key = card_key(get(e, "d").unwrap_or(""))?;
        let orig = get(e, "o").map(card_key).transpose()?;
        let made = num(e, "cr") == Some(1) && num(e, "os").is_none();
        let token = DEFS[key as usize].token && orig.is_none();
        let slot = if made || (token && num(e, "os").is_none()) {
            None
        } else if from == 0 {
            let o = orig.unwrap_or(key);
            match (0..12).find(|&j| d.deck[j] == o) {
                Some(j) if taken[j] => return Err(format!("{} est déjà ailleurs dans la partie. Si c'est une copie, ajoute-la comme « créée par un effet ».", name(o))),
                x => x,
            }
        } else {
            if shown.contains(&key) && orig.is_none() {
                return Err(format!("{} est en double chez l'adversaire. Si c'est une copie, ajoute-la comme « créée par un effet ».", name(key)));
            }
            shown.push(key);
            // les cartes face cachée prennent les premières places, les cartes vues les dernières : l'ordre ne compte pas
            Some((12..24).rev().find(|&j| !taken[j]).ok_or(format!("L'adversaire a déjà montré 12 cartes de son deck : {} doit être « créée par un effet ».", name(key)))?)
        };
        let c = match slot {
            Some(j) => {
                taken[j] = true;
                j as Id
            }
            None => g.created(key, s),
        };
        let mut x = Card::new(key, s);
        x.created = slot.is_none();
        if let Some(t) = get(e, "t") {
            x.t = card_key(t)?
        }
        for (k, v) in e {
            if let Ok(v) = v.parse() {
                write(&mut x, k, v)
            }
        }
        x.created |= slot.is_none();
        x.seen = s == 1 || (z != 'h' && z != 'k' && !asleep);
        g.cards[c as usize] = x;
        ids.push(c)
    }
    // le reste de mon deck, et les pierres de Thanos
    let mut add = |g: &mut Game, c: Id, ids: &mut Vec<Id>, z: char| {
        ids.push(c);
        d.cards.push(vec![("s".into(), "0".into()), ("z".into(), z.into()), ("d".into(), DEFS[g.c(c).d as usize].key.into())]);
        if g.c(c).created {
            set(d.cards.last_mut().unwrap(), "cr", 1)
        }
    };
    for j in 0..12u16 {
        if !taken[j as usize] && d.deck[j as usize] == k::KANG {
            // il est sorti du jeu : ses 4 versions le remplacent
            add(&mut g, j, &mut ids, 'b');
            for _ in ids.iter().filter(|&&c| g.c(c).d == k::KANG && g.c(c).created).count()..4 {
                let c = g.created(k::KANG, 0);
                add(&mut g, c, &mut ids, 'k')
            }
        } else if !taken[j as usize] {
            add(&mut g, j, &mut ids, 'k')
        }
    }
    // si un seul des deux decks en a, une telle carte passée dans l'autre camp a été volée
    let mine = PACKS.map(|x| d.deck.contains(&x.0));
    let bosses = PACKS.map(|x| shown.contains(&x.0));
    let missing = |g: &Game, ids: &[Id], i: usize, s: usize| {
        let only = [mine[i] && !bosses[i], bosses[i] && !mine[i]][s];
        PACKS[i].1.iter().copied().filter(|&t| !ids.iter().any(|&c| g.c(c).d == t && (only || g.c(c).p() == s))).collect::<Vec<u16>>()
    };
    for i in 0..PACKS.len() {
        if mine[i] {
            for t in missing(&g, &ids, i, 0) {
                let c = g.created(t, 0);
                add(&mut g, c, &mut ids, 'k')
            }
        }
    }

    // ---- zones
    let mut known: Vec<Id> = vec![];
    for (e, &c) in d.cards.iter().zip(&ids) {
        let s = (num(e, "s") == Some(1)) as usize;
        let hid = num(e, "hid") == Some(1);
        let zz = num(e, "zz").unwrap_or(hid as i64);
        match get(e, "z").unwrap().chars().next().unwrap() {
            'h' if s == 0 => {
                if g.hand[0].len() >= MAX_HAND {
                    return Err("Ta main a déjà 7 cartes.".into());
                }
                g.hand[0].push(c)
            }
            'k' if s == 0 => g.deck[0].push(c),
            'h' | 'k' => known.push(c),
            'x' => g.discarded[s].push(c),
            'g' => g.grave[s].push(c),
            'b' => {}
            z => {
                let l = z as usize - '0' as usize;
                if g.board[l][s].len() >= SLOTS {
                    return Err(format!("{} est plein {} : 4 cartes au maximum.", place_name(&g, l), if s == 0 { "de ton côté" } else { "du côté adverse" }));
                }
                if g.c(c).skill() && zz == 0 {
                    return Err(format!("{} est un sort : il est banni après son effet, il ne reste pas sur le plateau.", g.name(c)));
                }
                if g.gone(l) {
                    return Err("Un lieu détruit ne peut plus avoir de cartes.".into());
                }
                g.board[l][s].push(c);
                let x = g.m(c);
                (x.loc, x.revealed, x.owner) = (l as i8, zz == 0, s as u8);
                if zz > 0 {
                    g.asleep.push((c, zz == 1))
                }
            }
        }
    }
    // ordre d'arrivée : celui de la description pour les cartes ajoutées à la main
    let mut last = ids.iter().map(|&c| g.c(c).seq).max().unwrap_or(0);
    for &c in &ids {
        if g.c(c).loc >= 0 && g.c(c).seq == 0 {
            last += 1;
            g.m(c).seq = last
        }
    }
    g.seq = last;

    // ---- ce que l'adversaire cache : autant de cartes inconnues qu'il en faut
    let packs = [0, 1].map(|i| bosses[i] || !mine[i] && ids.iter().any(|&c| g.c(c).p() == 1 && g.c(c).created && PACKS[i].1.contains(&g.c(c).d)));
    let mut pool: Vec<Id> = known.iter().copied().filter(|&c| g.c(c).shown || g.c(c).d == k::WIDOWSBITE || (g.c(c).d == k::SENTINEL && g.c(c).created)).collect();
    let sure = pool.len();
    pool.extend(known.iter().copied().filter(|c| !pool[..sure].contains(c)).collect::<Vec<_>>());
    pool.extend((12..24).filter(|&j| !taken[j as usize]));
    for i in 0..PACKS.len() {
        if packs[i] {
            for t in missing(&g, &ids, i, 1) {
                pool.push(g.created(t, 1))
            }
        }
    }
    let hidden = pool.len() as i64;
    g.judge = [d.deck.contains(&k::ARISHEM), shown.contains(&k::ARISHEM) || val("judge1") == Some(1)];
    // mes cartes au hasard, pas encore piochées (Arishem, District X) : on sait combien, pas lesquelles
    let new = ids.iter().filter(|&&c| { let x = g.c(c); x.owner == 0 && x.created && !DEFS[x.d as usize].token && x.d != k::KANG }).count() as i64;
    for _ in 0..val("fog0").unwrap_or(if g.judge[0] { 12 - new } else { 0 }).clamp(0, 30) {
        let r = g.random_card(None);
        let c = g.created(r, 0);
        g.m(c).fog = true;
        g.deck[0].insert(0, c)
    }
    if let (Some(v), Some(&c)) = (val("top"), g.deck[0].first()) {
        g.deck[0].rotate_left(1);
        g.m(c).cost_mod = v - g.c(c).cost() // Monstro en main : le coût de la carte du dessus se voit
    }
    let size = 9 + 6 * packs[0] as i64 + 4 * packs[1] as i64 + 12 * g.judge[1] as i64 - turn;
    let (h, k_) = match (val("hand1"), val("deck1")) {
        (Some(h), Some(k)) => (h, k),
        (Some(h), None) => (h, (hidden - h).max(0)),
        (None, Some(k)) => ((hidden - k).clamp(0, 7), k),
        _ => {
            let h = (hidden - size.clamp(0, hidden)).min(7);
            (h, hidden - h)
        }
    };
    if !(0..=7).contains(&h) || !(0..=30).contains(&k_) {
        return Err("L'adversaire a entre 0 et 7 cartes en main.".into());
    }
    while (pool.len() as i64) < h + k_ {
        // plus de cartes que prévu : des cartes créées, inconnues
        let r = g.random_card(None);
        pool.push(g.created(r, 1))
    }
    for (i, &c) in pool.iter().enumerate() {
        if (i as i64) < h {
            g.hand[1].push(c)
        } else if (i as i64) < h + k_ {
            g.deck[1].push(c)
        }
    }

    // ---- textes et choix de début de partie
    for p in 0..2 {
        let own: Vec<Id> = own_cards(p).filter(|&c| p == 0 || g.c(c).seen).collect();
        let all = own.iter().fold(0, |r, &c| r | rules(if p == 0 { d.deck[c as usize] } else { g.c(c).d }));
        g.loader[p] = all & rule::LOADER != 0;
        if all & rule::UNLOCKER != 0 {
            for &c in &own {
                if let (Some(t), true) = (crate::cards::evolved(g.c(c).d), g.c(c).t == g.c(c).d && (p == 1 || d.deck[c as usize] == g.c(c).d)) {
                    g.m(c).t = t
                }
            }
        }
    }
    if d.deck.contains(&k::ZOMBIEGALACTI) && !(0..12).any(|c| g.c(c).chosen) {
        g.choose(0);
        notes.push("Zombie Galacti : j'ai tiré ses 6 cartes au hasard. Touche une carte de ton deck ou de ta main pour dire si elle est choisie.".into())
    }
    if d.deck.contains(&k::SINISTERSIX) {
        let can = |g: &Game, c: Id| !g.c(c).skill() && g.c(c).d != k::SINISTERSIX;
        if !(0..12).any(|c| g.c(c).evil > 0) {
            // les 6 premiers personnages piochés
            let out: Vec<Id> = (0..12).filter(|&c| can(&g, c) && !g.deck[0].contains(&c)).take(6).collect();
            for c in out {
                g.m(c).evil = if g.hand[0].contains(&c) { 1 } else { 2 }
            }
        }
        g.evil[0] = 6u8.saturating_sub((0..12).filter(|&c| g.c(c).evil > 0).count() as u8)
    }

    // ---- valeurs de la partie
    for p in 0..2 {
        let v = |k: &str| val(&format!("{k}{p}"));
        let small = |k: &str| v(k).unwrap_or(0).clamp(-999, 999);
        g.max_energy[p] = v("max").unwrap_or((g.judge[p] && turn >= 3) as i64).clamp(-CAP, CAP);
        g.next_energy[p] = small("next");
        g.played_last_turn[p] = small("last").max(0) as i32;
        g.unspent[p] = small("unsp").max(0);
        g.moved_count[p] = small("moved").max(0);
        g.made_cost[p] = small("made").max(0);
        g.made_n[p] = small("maden").max(0);
        (g.idle[p], g.multi[p], g.reveals[p]) = (small("idle").max(0), small("multi").max(0), small("revs").max(0));
        g.full_turns[p] = small("full").max(0);
        (g.glides[p], g.disc_turns[p], g.lost_at[p]) = (small("glide").max(0), small("dturn").max(0), small("lostat").clamp(0, 7) as u8);
        g.swan[p] = small("swan").clamp(0, 9) as i32;
        let here = |k: &str| v(k).filter(|l| (1..=3).contains(l)).map_or((0, 0), |l| (turn as i32, l as i32 - 1));
        (g.pull[p], g.sling[p]) = (here("pull"), here("sling"));
        g.thieves[p] = small("thief").max(0) as i32;
        g.viruses[p] = small("virus").max(0);
        g.snapped[p] = small("snap") > 0;
        g.own_lost[p] = (g.grave[p].len() as i64 + small("lostx")).max(0);
        g.discard_count[p] = (g.discarded[p].len() as i64 + small("discx")).max(0);
        g.stones[p] = small("stones").clamp(0, 63) as u8;
        for &c in &ids {
            let x = *g.c(c);
            let hidden = g.hand[p].contains(&c) || g.deck[p].contains(&c);
            if let (true, Some(i)) = (x.p() == p && !hidden && v("stones").is_none(), crate::cards::STONES.iter().position(|&t| t == x.d)) {
                g.stones[p] |= 1 << i
            }
        }
        if let Some(s) = get(&d.g, &format!("shots{p}")) {
            for t in s.chars().filter_map(|t| t.to_digit(10)).filter(|&t| t < 6).take(6) {
                g.shots[p].push(t as u16)
            }
        }
        g.energy[p] = (if p == 0 { val("energy") } else { None }).unwrap_or(turn + g.max_energy[p]).clamp(0, 2 * CAP)
    }
    g.destroyed_count = g.own_lost[0] + g.own_lost[1];
    g.destroyed_power = val("dpowx").unwrap_or(0) + g.grave.iter().flatten().map(|&c| g.c(c).perm).sum::<i64>();
    let at = |k: &str| val(k).unwrap_or(-9).clamp(-9, 9) as i32;
    (g.sandman, g.wave, g.veil, g.mute, g.moved_turn) = (at("sandman"), at("wave"), at("veil"), at("mute"), at("mt"));
    let spot = |k: &str| val(&format!("{k}l")).map_or((0, 0), |l| (at(&format!("{k}t")), l.clamp(0, 2) as i32));
    (g.cloak, g.loose) = (spot("cloak"), spot("loose"));
    g.doze = at("doze");
    g.wild = val("wild") == Some(1);
    g.redraw = [val("redraw0") == Some(1), val("redraw1") == Some(1)];
    g.cubes = val("cubes").unwrap_or(1).clamp(1, 8);
    g.pending = val("pending").unwrap_or(0).clamp(0, 2);
    // dernière carte jouée, dernière déplacée, héraut
    let mut herald = [LOST_HERALD; 2];
    for (e, &c) in d.cards.iter().zip(&ids) {
        let p = g.c(c).p();
        if num(e, "last") == Some(1) {
            g.last_played[p] = Some(c)
        }
        if let Some(l) = num(e, "lm").filter(|l| (1..=3).contains(l)) {
            g.last_moved[p] = Some((c, l as u8 - 1))
        }
        if num(e, "her") == Some(1) {
            herald[p] = c + 1
        }
        if num(e, "held") == Some(1) {
            g.held[p] = Some(c)
        }
        if num(e, "dl") == Some(1) {
            g.drawn_last[p] = Some(c)
        }
        if num(e, "bg") == Some(1) {
            (g.bargain[p], g.bargain_turn) = (Some(c), g.turn)
        }
        if num(e, "pl") == Some(1) {
            g.prev_last[p] = Some(c)
        }
        if num(e, "op") == Some(1) && g.opening[p].len() < 3 {
            g.opening[p].push(c)
        }
    }
    for &c in &ids {
        let x = *g.c(c);
        let none = d.cards[ids.iter().position(|&y| y == c).unwrap()].iter().any(|f| f.0 == "nh"); // partie suivie : pas encore de héraut
        if x.t == k::GALACTUSFS && !none && (x.n > 0 || herald[x.p()] != LOST_HERALD) {
            g.m(c).n = herald[x.p()]
        }
    }
    for p in 0..2 {
        if g.last_played[p].is_none() && num(&d.g, &format!("nolast{p}")) != Some(1) {
            // sinon : la dernière arrivée en jeu
            let v = g.allies(p).iter().copied().filter(|&c| !DEFS[g.c(c).d as usize].token).max_by_key(|&c| g.c(c).seq);
            g.last_played[p] = v;
            const COPY: [u16; 8] = [k::MYSTIQUE, k::ABSORBINGMAN, k::TASKMASTER, k::GHOSTSPIDER, k::FRIGGA, k::MANSPIDER, k::BLINK, k::AERO];
            if let (0, Some(c), Some(&y)) = (p, v, g.hand[0].iter().find(|&&c| COPY[..7].contains(&g.c(c).t))) {
                notes.push(format!("Pour {}, je suppose que ta dernière carte jouée est {}. Sinon, touche la bonne carte pour le dire.", g.name(y), g.name(c)))
            }
            if let (1, Some(c), true) = (p, v, g.hand[0].iter().any(|&c| g.c(c).t == k::AERO)) {
                notes.push(format!("Pour Aero, je suppose que la dernière carte jouée par l'adversaire est {}. Sinon, touche la bonne carte pour le dire.", g.name(c)))
            }
        }
        if g.prev_last[p].is_none() && num(&d.g, &format!("npl{p}")) != Some(1) {
            g.prev_last[p] = g.last_played[p]
        }
        for s in get(&d.g, &format!("fx{p}")).unwrap_or("").split(',').filter(|s| !s.is_empty()) {
            let (a, v) = s.split_once(':').unwrap_or((s, "0"));
            let (t, mut v) = (card_key(a)?, v.parse::<i64>().unwrap_or(0).clamp(-CAP, CAP));
            if t == k::NICOMINORU {
                // « double » vise la Nico qui a lancé le sort
                v = v.clamp(1, 7);
                match g.allies(p).iter().copied().filter(|&c| g.c(c).t == t && g.c(c).spell as i64 == v).max_by_key(|&c| g.c(c).seq) {
                    Some(c) => v += 8 * c as i64,
                    None if v == 7 => continue,
                    None => {}
                }
            }
            g.next_fx[p].push((t, v))
        }
    }

    g.numb_all(); // Deep Space
    // ---- lieux qui agissent ce tour, ou une seule fois
    for l in 0..3 {
        let new = g.open[l] && g.loc_mark[l] == g.turn;
        if new && g.locs[l] == loc::FRACTURED_FRONTIER && g.bargain[0].is_none() {
            (g.bargain, g.bargain_turn) = ([0, 1].map(|p| g.hand[p].last().copied()), g.turn)
        }
        if new && g.locs[l] == loc::LEMURIA {
            g.doze = g.turn
        }
        let once = matches!(g.locs[l], loc::AUNT_MAYS | loc::BLACK_VORTEX | loc::CASTLE_ZEMO | loc::CRIMSON_CITADEL | loc::KRAKOA | loc::OTTOS_LAB | loc::VORMIR);
        if g.open[l] && once && get(&d.g, "lu").is_none() && (0..2).any(|p| !g.board[l][p].is_empty()) {
            notes.push(format!("@{}@ n'agit qu'une fois par joueur. Je suppose que l'effet n'a pas encore servi : touche le lieu pour le corriger.", g.locs[l]))
        }
        if g.open[l] && g.locs[l] == loc::SACRED_TIMELINE && g.loc_used[l][0] == 0 && g.opening[0].is_empty() {
            notes.push("Sacred Timeline : touche les 3 cartes de ta main de départ, où qu'elles soient, pour les indiquer.".into())
        }
    }

    // ---- puissances et coûts affichés : on retire les bonus en cours pour trouver la valeur propre
    for _ in 0..6 {
        let mut same = true;
        for (e, &c) in d.cards.iter().zip(&ids) {
            if let Some(p) = num(e, "p") {
                if p.abs() > 9_999_999 {
                    return Err("Cette puissance est trop grande.".into());
                }
                let old = g.power(c);
                if old != p {
                    let (twice, safe) = (g.hospice(c), g.sheltered(c)); // Hospice : chaque point y compte double
                    let x = g.m(c);
                    x.perm += if twice { (p - old) / 2 } else { p - old };
                    let low = if x.times == 1 { x.root } else { DEFS[x.d as usize].power };
                    x.cut = if safe { 0 } else { (low - x.perm).max(0) }; // sous sa base : elle a perdu de la puissance
                    g.dirty = true;
                    same = false
                }
            }
        }
        if same {
            break;
        }
    }
    for (e, &c) in d.cards.iter().zip(&ids) {
        if let Some(v) = num(e, "c") {
            if !(0..=99).contains(&v) {
                return Err("Un coût va de 0 à 99.".into());
            }
            let old = g.cost(c);
            g.m(c).cost_mod += v - old;
            if g.cost(c) != v {
                notes.push(format!("{} : un effet en jeu fixe son coût à {}.", g.name(c), g.cost(c)))
            }
        }
        if num(e, "p").is_some_and(|p| p != g.power(c)) {
            notes.push(format!("{} : je n'arrive pas à la puissance demandée avec les effets en jeu, elle vaut {}.", g.name(c), g.power(c)))
        }
    }
    let lead = g.leader();
    g.priority = val("prio").map(|p| p.clamp(0, 1) as usize).or(lead).unwrap_or(0);

    // ---- ce que je ne peux pas deviner
    for &c in g.hand[0].iter() {
        let x = g.c(c);
        if x.t == k::NICOMINORU && x.spell == 0 {
            notes.push("Nico Minoru : touche-la pour indiquer son sort du moment, sinon il est tiré au hasard.".into())
        }
        if x.t == k::PUNISHERWM && x.n == 0 {
            notes.push("Punisher War Machine : je ne sais pas quel lieu il a marqué, donc son Objectif ne compte pas.".into())
        }
        if x.t == k::COPYCAT || x.t == k::HULKLING || x.t == k::KANG {
            notes.push(format!("{} : touche-la pour indiquer le texte qu'elle a pris, sinon elle compte comme sans effet.", name(x.d)))
        }
    }
    if g.loader[0] && g.shots[0].is_empty() {
        notes.push("Thanos Fractured Frontier : aucun tir chargé pour l'instant. S'il en a, indique-les dans « Compteurs et effets ».".into())
    }
    let mine = g.deck[0].iter().filter(|&&c| c < 12).count() as i64;
    if mine > (9 - turn).max(0) && !g.deck[0].iter().any(|&c| g.c(c).fog) {
        let n = mine - (9 - turn).max(0);
        notes.push(format!("Il reste {mine} cartes dans ton deck, c'est beaucoup au tour {turn}. As-tu oublié {n} carte{} (main, plateau, défausse, détruites) ?", if n > 1 { "s" } else { "" }))
    }
    // la description garde les valeurs propres : ajouter ensuite un bonus en jeu s'ajoutera bien
    for (e, &c) in d.cards.iter_mut().zip(&ids) {
        if get(e, "p").is_some() || get(e, "c").is_some() {
            e.retain(|x| x.0 != "p" && x.0 != "c");
            let x = *g.c(c);
            for (k, v) in [("perm", x.perm), ("cut", x.cut), ("cm", x.cost_mod)] {
                set(e, k, v)
            }
        }
    }
    Ok(Built { d, g, ids, notes, tie: lead.is_none() })
}

fn fields_json(v: &Fields) -> Vec<String> {
    v.iter().map(|(k, x)| format!("{}:{}", js(k), if x.parse::<i64>().is_ok() { x.clone() } else { js(x) })).collect()
}
/// La description et tout ce qui s'affiche. `doubt` : lignes dues au hasard, à vérifier.
fn show(b: &mut Built, doubt: &[usize]) -> String {
    let legal = b.g.legal(0, false);
    let g = &mut b.g;
    let mut cards = vec![];
    for (i, (e, &c)) in b.d.cards.iter().zip(&b.ids).enumerate() {
        let mut v = fields_json(e);
        let x = *g.c(c);
        if num(e, "hid") != Some(1) {
            let cost = if g.hand[0].contains(&c) || (g.deck[0].contains(&c) && x.t != k::MONSTRO) { g.cost(c) } else { x.cost() };
            v.push(format!("\"_p\":{},\"_c\":{cost},\"_t\":{}", g.power(c), js(DEFS[x.t as usize].key)));
            if let Some(h) = g.hand[0].iter().position(|&y| y == c) {
                let to: Vec<String> = (0..3).filter(|l| legal[h * 3 + l]).map(|l| l.to_string()).collect();
                v.push(format!("\"_to\":{}", list(&to)))
            }
            if let (true, Some(j)) = (x.loc >= 0 && x.p() == 0, x.loc.try_into().ok().and_then(|l: usize| g.board[l][0].iter().position(|&y| y == c))) {
                let k = x.l() * 4 + j;
                let to: Vec<String> = (0..3).filter(|t| legal[MOVE0 + k * 3 + t]).map(|t| t.to_string()).collect();
                v.push(format!("\"_mv\":{},\"_act\":{}", list(&to), legal[ACTIVATE0 + k] as u8))
            }
            if x.loc >= 0 && g.last_played[x.p()] == Some(c) {
                v.push("\"_last\":1".into())
            }
            if let Some((n, of)) = g.progress(c).filter(|_| x.loc >= 0) {
                v.push(format!("\"_ob\":[{},{of}]", n.min(of)))
            }
            for (k, on) in [("_ev", x.evil > 0 && x.p() == 0), ("_ch", x.chosen), ("_nb", x.numbed)] {
                if on {
                    v.push(format!("\"{k}\":1"))
                }
            }
        }
        if doubt.contains(&i) {
            v.push("\"_doubt\":1".into())
        }
        cards.push(format!("{{{}}}", v.join(",")))
    }
    let deck: Vec<String> = b.d.deck.iter().map(|&d| js(DEFS[d as usize].key)).collect();
    let locs: Vec<String> = b.d.locs.iter().map(|&l| js(if l == 0 { "?" } else { LOCS[l as usize].0 })).collect();
    let pw: Vec<String> = (0..3).map(|l| pair([g.loc_power(l, 0), g.loc_power(l, 1)])).collect();
    let lead: Vec<String> = (0..3).map(|l| g.margin(l, 0).signum().to_string()).collect();
    let mut s = format!("\"g\":{{{}}},\"deck\":{},\"locs\":{},\"cards\":{}", fields_json(&b.d.g).join(","), list(&deck), list(&locs), list(&cards));
    let _ = write!(s, ",\"_\":{{\"energy\":{},\"hand1\":{},\"deck1\":{},\"prio\":{},\"tie\":{},\"cubes\":[{},{}],\"snap\":[{},{}],\"last\":{},\"k\":[{},{},{}],\"pw\":{},\"lead\":{},\"lost\":{},\"disc\":{},\"fog\":{}}}",
        g.energy[0], g.hand[1].len(), g.deck[1].len(), g.priority, b.tie, g.cubes, g.pending, g.snapped[0] as u8, g.snapped[1] as u8, g.last_turn(), b.d.locs[0], b.d.locs[1], b.d.locs[2], list(&pw), list(&lead),
        pair(g.own_lost), pair(g.discard_count), g.deck[0].iter().filter(|&&c| g.c(c).fog).count());
    let _ = write!(s, ",\"notes\":{}", list(&b.notes.iter().map(|x| js(x)).collect::<Vec<_>>()));
    s
}

/// Zone de chaque carte du moteur, comme dans la description : (côté, zone). None = nulle part.
fn zones(g: &Game) -> Vec<Option<(usize, char)>> {
    let mut v = vec![None; g.cards.len()];
    for p in 0..2 {
        for l in 0..3 {
            for &c in g.board[l][p].iter() {
                v[c as usize] = Some((p, (b'0' + l as u8) as char))
            }
        }
        for (z, ids) in [('h', &g.hand[p][..]), ('k', &g.deck[p][..]), ('x', &g.discarded[p][..]), ('g', &g.grave[p][..])] {
            for &c in ids {
                v[c as usize] = Some((p, z))
            }
        }
    }
    v
}

/// Décrit une partie en cours, au début d'un tour, telle que le joueur 0 la voit. `ghosts` : cartes adverses inventées, à ne pas nommer ;
/// `back` : cartes piochées au hasard, remises dans mon deck. Renvoie aussi la carte du moteur de chaque ligne.
fn export(g: &mut Game, deck: &[u16], ghosts: &[Id], back: &[Id]) -> (Desc, Vec<Id>) {
    let zone = zones(g);
    let mut d = Desc { deck: deck.to_vec(), ..Default::default() };
    for l in 0..3 {
        d.locs[l] = if g.open[l] { g.locs[l] } else { 0 }
    }
    // l'ordre de mon deck est inconnu, sauf la carte du dessus quand un effet la montre
    let mut pile: Vec<Id> = g.deck[0].iter().chain(back).copied().collect();
    let fog = |g: &Game, c: Id| {
        let x = g.c(c);
        x.fog || (back.contains(&c) && x.created && !DEFS[x.d as usize].token && x.d != k::KANG)
    };
    let foggy = pile.iter().filter(|&&c| fog(g, c)).count() as i64;
    let top = g.deck[0].last().copied().filter(|_| back.is_empty() && (foggy == 0 || g.sees_top(0)));
    let lid = g.deck[0].last().copied().filter(|_| back.is_empty() && foggy > 0 && !g.sees_top(0) && g.hand[0].iter().any(|&c| g.c(c).t == k::MONSTRO)).map_or(-1, |c| g.c(c).cost());
    pile.retain(|&c| !fog(g, c) || (top == Some(c) && g.sees_top(0)));
    pile.sort_by_key(|&c| (g.c(c).d, c));
    if let Some(top) = top {
        let cost = g.c(top).cost();
        let i = if g.sees_top(0) {
            pile.iter().position(|&c| c == top)
        } else {
            pile.iter().position(|&c| g.c(c).cost() == cost).filter(|_| g.hand[0].iter().any(|&c| g.c(c).t == k::MONSTRO))
        };
        if let Some(i) = i {
            let c = pile.remove(i);
            pile.push(c)
        }
    }
    let mut rows: Vec<(usize, char, Id)> = vec![];
    for s in 0..2 {
        for z in ZONES {
            let ids: Vec<Id> = match (z, s) {
                ('h', 0) => g.hand[0].iter().copied().filter(|c| !back.contains(c)).collect(),
                ('k', 0) => pile.clone(),
                // cartes que tout le monde sait dans la main ou le deck adverse
                ('h', _) => {
                    // même posées face cachée : leur absence dirait ce qui est caché
                    let down: Vec<Id> = g.asleep.iter().map(|x| x.0).filter(|&c| g.c(c).p() == 1 && !g.c(c).revealed && g.on_board(c)).collect();
                    let mut v: Vec<Id> = g.hand[1].iter().chain(&g.deck[1]).chain(&down).copied().filter(|&c| {
                    let x = g.c(c);
                    x.seen || (x.created && !is_extra(x.d) && (DEFS[x.d as usize].token || x.d == k::SENTINEL))
                    }).collect();
                    v.sort_by_key(|&c| (g.c(c).d, c)); // l'ordre dirait lesquelles sont en main
                    v
                }
                ('k', _) => vec![],
                ('x', _) => g.discarded[s].clone(),
                ('g', _) => g.grave[s].clone(),
                ('b', _) => (0..g.cards.len() as Id).filter(|&c| {
                    let x = g.c(c);
                    zone[c as usize].is_none() && x.p() == s && (s == 0 || x.seen) && (c < 24 || is_extra(x.d))
                }).collect(),
                _ => g.board[z as usize - '0' as usize][s].to_vec(),
            };
            rows.extend(ids.into_iter().filter(|c| !ghosts.contains(c)).map(|c| (s, z, c)))
        }
    }
    // ordre d'arrivée, renuméroté
    let mut order: Vec<Id> = rows.iter().filter(|x| x.1.is_ascii_digit() && (x.0 == 0 || g.c(x.2).revealed)).map(|x| x.2).collect(); // le rang d'une carte cachée la trahirait
    order.sort_by_key(|&c| g.c(c).seq);
    let mut dup: Vec<u16> = vec![];
    for &(s, z, c) in &rows {
        let x = *g.c(c);
        let mut e: Fields = vec![];
        set(&mut e, "s", s);
        set(&mut e, "z", z);
        let asleep = g.asleep.iter().find(|y| y.0 == c && z.is_ascii_digit() && !x.revealed);
        if let Some(y) = asleep {
            set(&mut e, "zz", if y.1 { 1 } else { 2 });
            if s == 1 {
                set(&mut e, "hid", 1);
                d.cards.push(e);
                continue;
            }
        }
        set(&mut e, "d", DEFS[x.d as usize].key);
        if x.t != x.d {
            set(&mut e, "t", DEFS[x.t as usize].key)
        }
        if c < 24 {
            let from = c as usize / 12;
            if from != s {
                set(&mut e, "os", from)
            }
            if from == 0 && deck[c as usize] != x.d {
                set(&mut e, "o", DEFS[deck[c as usize] as usize].key)
            }
            if from == 1 {
                if dup.contains(&x.d) || DEFS[x.d as usize].token {
                    set(&mut e, "o", DEFS[x.d as usize].key) // transformée : plusieurs places peuvent montrer la même carte
                }
                dup.push(x.d)
            }
        }
        let (new, old) = (read(&x), read(&Card::new(x.d, s)));
        for i in 0..F.len() {
            let skip = match F[i] {
                "seq" => true,
                "sh" => z != 'h' || !g.hand[s].contains(&c),
                "n" => x.t == k::GALACTUSFS || (x.t == k::PUNISHERWM && s == 1 && !z.is_ascii_digit()),
                "died" => z != 'g' || (x.died as i32) < g.turn - 1,
                "nb" => true, // recalculé d'après les lieux
                "sil" => x.numbed,
                "evil" => s == 1, // l'autre joueur ne le voit pas, ni quand elle a été piochée
                "quick" => s == 1 || x.quick < g.turn,
                "sp" | "past" => z == 'k' || (s == 1 && z == 'h'),
                "ch" => s == 1 || c >= 12,
                _ => false,
            };
            if !skip && new[i] != old[i] {
                set(&mut e, F[i], new[i])
            }
        }
        if let Some(i) = order.iter().position(|&y| y == c).filter(|_| z.is_ascii_digit()) {
            set(&mut e, "seq", i + 1)
        }
        if x.t == k::GALACTUSFS && x.n > 0 {
            set(&mut e, "n", 1)
        } else if x.t == k::GALACTUSFS {
            set(&mut e, "nh", 1)
        }
        let flags = [("held", g.held[s] == Some(c)), ("dl", s == 0 && g.redraw[0] && g.drawn_last[0] == Some(c)),
            ("bg", s == 0 && g.bargain_turn == g.turn && g.bargain[0] == Some(c)), ("op", s == 0 && g.opening[0].contains(&c)), ("pl", g.prev_last[s] == Some(c) && z.is_ascii_digit() && x.revealed)];
        for (k, _) in flags.iter().filter(|f| f.1) {
            set(&mut e, k, 1)
        }
        if (0..2).any(|p| g.last_played[p] == Some(c) && p == s) {
            set(&mut e, "last", 1)
        }
        if let Some((_, l)) = g.last_moved[s].filter(|y| y.0 == c) {
            set(&mut e, "lm", l + 1)
        }
        if z.is_ascii_digit() && g.hand[s].iter().filter(|&&y| s == 0 || g.c(y).shown).chain(g.allies(s).iter()).any(|&y| g.c(y).t == k::GALACTUSFS && g.c(y).n == c + 1) {
            set(&mut e, "her", 1)
        }
        d.cards.push(e)
    }
    // valeurs de la partie : seulement celles qui ne vont pas de soi
    let mut put = |k: &str, v: i64, usual: i64| if v != usual { set(&mut d.g, k, v) };
    put("turn", g.turn as i64, -1);
    put("energy", g.energy[0], -1);
    put("hand1", g.hand[1].len() as i64, -1);
    put("deck1", g.deck[1].len() as i64, -1);
    put("cubes", g.cubes, 1);
    put("pending", g.pending, 0);
    let t = g.turn as i64;
    for (k, v) in [("sandman", g.sandman), ("wave", g.wave), ("veil", g.veil), ("mute", g.mute)] {
        if v as i64 >= t {
            put(k, v as i64, -9)
        }
    }
    put("mt", g.moved_turn as i64, -9);
    if g.doze as i64 >= t - 1 {
        put("doze", g.doze as i64, -9)
    }
    put("wild", g.wild as i64, 0);
    put("fog0", foggy, if g.judge[0] { -1 } else { 0 });
    put("top", lid, -1);
    put("judge1", (g.judge[1] && !own_cards(1).any(|c| g.c(c).seen && g.c(c).d == k::ARISHEM)) as i64, 0);
    put("redraw0", g.redraw[0] as i64, 0);
    put("redraw1", g.redraw[1] as i64, 0);
    for (k, (a, l)) in [("cloak", g.cloak), ("loose", g.loose)] {
        if a as i64 == t {
            put(&format!("{k}t"), a as i64, 0);
            put(&format!("{k}l"), l as i64, -1)
        }
    }
    let mut pow = g.destroyed_power;
    for p in 0..2 {
        // une carte inventée a compté dans les totaux : elle reviendra quand l'utilisateur l'aura nommée
        let drop = |v: &[Id]| v.iter().filter(|c| !ghosts.contains(c)).count() as i64;
        put(&format!("lostx{p}"), g.own_lost[p] - g.grave[p].len() as i64, 0);
        put(&format!("discx{p}"), g.discard_count[p] - g.discarded[p].len() as i64, 0);
        debug_assert!(drop(&g.grave[p]) <= g.grave[p].len() as i64);
        pow -= g.grave[p].iter().map(|&c| g.c(c).perm).sum::<i64>();
        for (k, v) in [("max", g.max_energy[p]), ("next", g.next_energy[p]), ("last", g.played_last_turn[p] as i64), ("unsp", g.unspent[p]), ("moved", g.moved_count[p]),
            ("made", g.made_cost[p]), ("maden", g.made_n[p]), ("glide", g.glides[p]), ("dturn", g.disc_turns[p]), ("lostat", g.lost_at[p] as i64), ("idle", g.idle[p]), ("multi", g.multi[p]), ("revs", g.reveals[p]), ("full", g.full_turns[p]), ("thief", g.thieves[p] as i64), ("virus", g.viruses[p]), ("snap", g.snapped[p] as i64)] {
            put(&format!("{k}{p}"), v, (k == "max" && g.judge[p] && g.turn >= 3) as i64)
        }
        put(&format!("stones{p}"), g.stones[p] as i64, if g.cards.iter().any(|x| is_stone(x.d)) { -1 } else { 0 });
        let gone = g.last_played[p].is_none_or(|c| !g.on_board(c) || g.c(c).p() != p || (p == 1 && !g.c(c).revealed)); // face cachée : le dire trahirait laquelle
        put(&format!("nolast{p}"), gone as i64, 0);
        put(&format!("npl{p}"), g.prev_last[p].is_none_or(|c| !g.on_board(c) || !g.c(c).revealed || g.c(c).p() != p) as i64, 0);
        if g.swan[p] as i64 >= t {
            put(&format!("swan{p}"), g.swan[p] as i64, 0)
        }
        for (k, (a, l)) in [("pull", g.pull[p]), ("sling", g.sling[p])] {
            if a as i64 == t {
                put(&format!("{k}{p}"), l as i64 + 1, 0)
            }
        }
    }
    put("dpowx", pow, 0);
    if g.leader() != Some(g.priority) {
        put("prio", g.priority as i64, -1)
    }
    let join = |v: &[i32]| v.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(".");
    if (0..3).any(|l| g.open[l] && g.loc_mark[l] != l as i32 + 1) {
        set(&mut d.g, "mk", join(&[0, 1, 2].map(|l| if g.open[l] { g.loc_mark[l] } else { l as i32 + 1 })))
    }
    if g.loc_used.iter().flatten().any(|&x| x != 0) {
        set(&mut d.g, "lu", join(&g.loc_used.concat()))
    }
    for p in 0..2 {
        let v: Vec<String> = g.next_fx[p].iter().map(|&(t, v)| format!("{}:{}", DEFS[t as usize].key, if t == k::NICOMINORU { v % 8 } else { v })).collect();
        if !v.is_empty() {
            set(&mut d.g, &format!("fx{p}"), v.join(","))
        }
    }
    if !g.shots[0].is_empty() {
        let v: Vec<String> = g.shots[0].iter().map(|s| s.to_string()).collect();
        set(&mut d.g, "shots0", v.join(","))
    }
    (d, rows.iter().map(|x| x.2).collect())
}

// ================= conseil =================
/// Les gestes d'un plan : (carte, genre, lieu).
fn gestures(g: &Game, p: usize, plan: &[usize]) -> Vec<(Id, &'static str, usize)> {
    let mut g = g.clone();
    g.trace = None;
    plan.iter().filter(|&&a| a != END_TURN).map(|&a| {
        let at = |i: usize| g.board[i / 4][p][i % 4];
        let s = if a >= ACTIVATE0 {
            (at(a - ACTIVATE0), "act", 0)
        } else if a >= MOVE0 {
            (at((a - MOVE0) / 3), "move", (a - MOVE0) % 3)
        } else {
            (g.hand[p][a / 3], "play", a % 3)
        };
        g.act(p, a);
        s
    }).collect()
}
pub struct Advice {
    pub plan: Vec<usize>,
    /// Note entre -1 et 1, comme `think`.
    pub q: f64,
    /// Écart avec le meilleur plan, et erreur possible de cet écart (un écart-type).
    pub gap: f64,
    pub err: f64,
}
/// Réfléchit comme d'habitude, puis compare les meilleurs plans dans de nouveaux mondes, les mêmes pour tous : l'écart entre deux plans
/// est alors bien plus sûr que leurs notes, et le premier n'est pas flatté d'avoir été choisi. Deux ordres des mêmes gestes comptent pour un.
pub fn advise(net: &Net, g: &Game, known: &[Vec<u16>], worlds: usize, seed: u64) -> Vec<Advice> {
    let t = think(net, g, 0, Budget { plans: 32, worlds: 48, rollouts: 1, temp: 1.3, beam: 6, wide: 24, reply: 6, finals: 4, depth: 24 }, Some(known), seed);
    let (mut seen, mut plans) = (vec![], vec![]);
    for (p, _) in t.plans {
        let mut key = gestures(g, 0, &p);
        key.sort_unstable();
        if !seen.contains(&key) {
            seen.push(key);
            plans.push(p)
        }
        if plans.len() == 5 {
            break;
        }
    }
    let mut rng = Rng(seed ^ 0x7475_7465_7572);
    let mut score = vec![vec![]; plans.len()];
    for _ in 0..worlds {
        let mut w = g.imagine(0, rng.next(), Some(known));
        play_turn(net, &mut w, 1, &mut rng, 1.0);
        for (plan, s) in plans.iter().zip(&mut score) {
            let mut x = w.clone();
            for &a in plan {
                x.act(0, a)
            }
            if !x.done {
                play_turn(net, &mut x, 0, &mut rng, 1.0);
                play_turn(net, &mut x, 1, &mut rng, 1.0);
            }
            s.push(match (x.done, x.winner) {
                (true, Some(q)) => 1.0 - 2.0 * q as f64,
                (true, None) => 0.0,
                _ => (net.eval(&mut x, 0, false, true).1 - net.eval(&mut x, 1, false, true).1) as f64 / 2.0,
            })
        }
    }
    let n = worlds as f64;
    let mean = |v: &[f64]| v.iter().sum::<f64>() / n;
    let best = score.iter().max_by(|a, b| mean(a).total_cmp(&mean(b))).unwrap().clone();
    let mut out: Vec<Advice> = plans.into_iter().zip(&score).map(|(plan, s)| {
        let gaps: Vec<f64> = best.iter().zip(s).map(|(a, b)| a - b).collect();
        let gap = mean(&gaps);
        let var = gaps.iter().map(|x| (x - gap).powi(2)).sum::<f64>() / (n - 1.0).max(1.0);
        Advice { plan, q: mean(s), gap, err: (var / n).sqrt() }
    }).collect();
    out.sort_by(|a, b| b.q.total_cmp(&a.q));
    out
}

/// Faut-il snapper, faut-il fuir, au début de son tour ? `q` : chances de gagner, entre 0 et 1.
/// Au dernier tour, c'est un calcul : fuir perd la mise actuelle, rester joue la mise finale. Avant, rester ne coûte rien de plus tant que
/// personne n'a snappé, puisque l'on pourra fuir plus tard pour le même prix.
pub fn stakes(g: &Game, p: usize, q: f64, r: Rule) -> (bool, bool) {
    let last = g.turn >= g.last_turn();
    let flee = if last {
        (1.0 - 0.5f64.powi(g.pending as i32 + 1)) / 2.0
    } else {
        r.flee[(g.pending > 0) as usize]
    };
    (!g.snapped[p] && q > if last { r.last } else { r.snap }, q < flee)
}
/// Seuils : snapper avant le dernier tour, au dernier tour ; fuir avant le dernier tour, sans snap en attente puis avec.
pub const RULE: Rule = Rule { snap: 0.7, last: 0.6, flee: [0.1, 0.3] };
#[derive(Clone, Copy)]
pub struct Rule {
    pub snap: f64,
    pub last: f64,
    pub flee: [f64; 2],
}

// ================= avancer d'un tour =================
/// La carte adverse déclarée : une carte déjà vue qu'il a encore, sinon une de ses cartes inconnues, sinon une carte créée.
fn reveal_foe(g: &mut Game, d: u16, made: bool, used: &[Id]) -> Id {
    let hidden: Vec<Id> = g.hand[1].iter().chain(&g.deck[1]).copied().filter(|c| !used.contains(c)).collect();
    if let Some(&c) = hidden.iter().find(|&&c| g.c(c).d == d && g.c(c).seen) {
        return c;
    }
    let made = made || DEFS[d as usize].token || own_cards(1).any(|c| g.c(c).seen && g.c(c).d == d);
    if let Some(&c) = hidden.iter().find(|&&c| !g.c(c).seen && g.c(c).created == made && (12..24).contains(&c) != made) {
        *g.m(c) = Card::new(d, 1);
        (g.m(c).seen, g.m(c).created) = (true, made);
        if own_cards(1).any(|c| g.c(c).seen && rules(g.c(c).d) & rule::UNLOCKER != 0) {
            g.m(c).t = crate::cards::evolved(d).unwrap_or(d)
        }
        return c;
    }
    let c = g.created(d, 1);
    g.m(c).seen = true;
    g.deck[1].push(c); // sa main perd bien une carte : voir `turn`
    c
}
/// Pose les gestes déclarés sans vérifier l'énergie ni les règles : ils ont vraiment eu lieu.
fn stage(g: &mut Game, moves: &[(usize, &str, Id, usize)]) -> Result<(), String> {
    for &(p, kind, c, l) in moves {
        let who = if p == 0 { "de ton côté" } else { "du côté adverse" };
        if kind != "act" && g.free(l, p) <= 0 {
            return Err(format!("{} est plein {who} : {} n'y tient pas.", place_name(g, l), g.name(c)));
        }
        match kind {
            "play" => {
                let v = g.cost(c);
                if let Some(i) = g.hand[p].iter().position(|&y| y == c) {
                    g.hand[p].remove(i); // celles de l'adversaire en sont déjà sorties
                }
                g.energy[p] = (g.energy[p] - v).max(0);
                (g.m(c).loc, g.m(c).displaced) = (l as i8, false);
                g.board[l][p].push(c);
                g.staged[p].push((c, Plan::Play));
                g.dirty = true
            }
            "move" => {
                if g.c(c).loc == l as i8 {
                    return Err(format!("{} est déjà sur ce lieu.", g.name(c)));
                }
                g.staged[p].push((c, Plan::Move(l as u8)))
            }
            _ => g.staged[p].push((c, Plan::Activate)),
        }
    }
    Ok(())
}
/// Ce qui compte pour dire que deux tirages ont donné la même carte au même endroit.
fn trait_of(g: &Game, z: Option<(usize, char)>, c: Id) -> (Option<(usize, char)>, u16, u16, i64, i64, i64, bool) {
    let x = g.c(c);
    (z, x.d, x.t, x.perm, x.base, x.cost_mod, x.silenced)
}

struct Next {
    g: Game,
    d: Desc,
    /// Lignes de la description dues au hasard, et lieux dus au hasard.
    doubt: Vec<usize>,
    places: Vec<usize>,
    /// Cartes que j'ai piochées sans que l'on sache lesquelles, et cartes adverses à nommer (côté, zone).
    drawn: usize,
    todo: Vec<(usize, char)>,
    log: Vec<String>,
    /// La partie est finie, et tous les tirages donnent le même gagnant.
    sure: bool,
}

/// Résout le tour déclaré. Plusieurs tirages au sort : ce qui change de l'un à l'autre est dû au hasard, donc à vérifier.
fn turn(d: Desc, o: Order, known: &[Vec<u16>]) -> Result<Next, String> {
    let b = build(d)?;
    let (now, deck) = (b.g.turn as usize, b.d.deck.clone());
    let mut g0 = b.g;
    // les cartes adverses jouées ne sont plus à deviner
    let mut moves: Vec<(usize, &str, Id, usize)> = vec![];
    for m in &o.moves {
        let c = match (m.at, m.d) {
            (Some(i), _) => *b.ids.get(i).ok_or("Cette carte n'existe plus.")?,
            (_, Some(d)) if m.side == 1 && m.kind == "play" => {
                // ni celles déjà jouées, ni celles que l'utilisateur désigne lui-même
                let used: Vec<Id> = moves.iter().map(|x| x.2).chain(o.moves.iter().filter_map(|x| b.ids.get(x.at?).copied())).collect();
                reveal_foe(&mut g0, d, m.created, &used)
            }
            (None, None) if m.side == 1 && m.kind == "play" => {
                moves.push((1, "play", UNKNOWN, m.loc)); // une carte qu'il a posée sans la montrer
                continue;
            }
            _ => return Err("Il manque une carte dans les coups joués.".into()),
        };
        let (x, z) = (*g0.c(c), zones(&g0)[c as usize]);
        let ok = match m.kind.as_str() {
            "play" => z.is_some_and(|z| z.0 == m.side && (z.1 == 'h' || (m.side == 1 && z.1 == 'k'))),
            "move" | "act" => x.revealed && x.p() == m.side && g0.on_board(c),
            _ => false,
        };
        if !ok {
            return Err(format!("{} ne peut pas faire ça depuis là où elle est.", name(x.d)));
        }
        if moves.iter().any(|y| y.2 == c && y.1 == m.kind) {
            return Err(format!("{} est indiquée deux fois.", name(x.d)));
        }
        moves.push((m.side, m.kind.as_str(), c, m.loc))
    }
    let before = zones(&g0);
    let old = g0.cards.len();
    let ghost: Vec<Id> = g0.hand[1].iter().chain(&g0.deck[1]).copied().chain(g0.asleep.iter().map(|x| x.0).filter(|&c| g0.c(c).p() == 1))
        .filter(|&c| !g0.c(c).seen && !moves.iter().any(|m| m.2 == c)).collect();
    // elles quittent sa main avant les tirages, qui mélangent ce qu'il cache
    for &(p, kind, c, _) in &moves {
        if p == 0 || kind != "play" || c == UNKNOWN {
            continue;
        }
        if let Some(i) = g0.hand[1].iter().position(|&y| y == c) {
            g0.hand[1].remove(i);
        } else {
            // comptée dans le deck : une carte de la main prend sa place
            g0.deck[1].retain(|&y| y != c);
            let y = g0.hand[1].iter().copied().find(|&y| !moves.iter().any(|m| m.2 == y));
            if let Some(y) = y {
                g0.hand[1].remove_val(y);
                g0.deck[1].insert(0, y)
            }
        }
    }
    let mut rng = Rng(o.seed.wrapping_mul(0x9E37_79B9) ^ 0x746f_7572);
    let mut runs: Vec<Game> = vec![];
    let unknown_next = now < 3 && !g0.open[now] && o.next == 0;
    for i in 0..RUNS {
        let mut w = g0.guess(0, rng.next(), known);
        if now < 3 && !w.open[now] {
            w.locs[now] = if o.next > 0 { o.next } else { loc::RUINS }
        }
        // une carte cachée : l'une de celles que le tirage lui a données
        let mut moves = moves.clone();
        for m in moves.iter_mut().filter(|m| m.2 == UNKNOWN) {
            let v: Vec<Id> = w.hand[1].iter().copied().filter(|&c| !w.c(c).seen).collect();
            let c = w.any(&v).ok_or("L'adversaire n'a plus de carte inconnue en main.")?;
            w.hand[1].remove_val(c);
            m.2 = c
        }
        stage(&mut w, &moves)?;
        if i == 0 {
            w.trace = Some(vec![])
        }
        w.resolve();
        w.advance();
        if unknown_next && w.locs[now] == loc::RUINS {
            w.open[now] = false
        }
        runs.push(w)
    }
    let after: Vec<Vec<Option<(usize, char)>>> = runs.iter().map(zones).collect();
    let mut g = runs[0].clone();
    // journal, sans le nom des cartes inventées
    let mut log: Vec<String> = g.trace.take().unwrap_or_default().into_iter().map(|s| s.text).filter(|s| !s.is_empty()).collect();
    for s in &mut log {
        *s = s.replace("du côté de l'IA", "du côté adverse").replace("du deck de l'IA", "du deck adverse").replace("L'IA", "L'adversaire");
        for &c in &ghost {
            // si une vraie carte porte le même nom, seules les phrases sur l'adversaire parlent de la carte inventée
            let twin = (0..g.cards.len() as Id).any(|y| g.c(y).d == g.c(c).d && !ghost.contains(&y));
            if g.c(c).seen && (!twin || s.starts_with("L'adversaire :")) {
                *s = s.replace(name(g.c(c).d), "une carte inconnue")
            }
        }
    }
    if unknown_next {
        log.retain(|s| *s != format!("Lieu révélé : @{}@", loc::RUINS))
    }
    let sure = g.done && runs.iter().all(|r| r.winner == g.winner);
    // mes pioches au hasard : remises dans le deck, l'utilisateur dira lesquelles
    let drew = |z: &[Option<(usize, char)>], c: Id| before[c as usize] == Some((0, 'k')) && z[c as usize] == Some((0, 'h'));
    let back: Vec<Id> = (0..old as Id).filter(|&c| drew(&after[0], c) && !after.iter().all(|z| drew(z, c))).collect();
    // cartes adverses que le tirage a montrées : à nommer
    let out: Vec<Id> = ghost.iter().copied().filter(|&c| after[0][c as usize].is_none_or(|z| z != (1, 'h') && z != (1, 'k')) && (g.c(c).seen || g.c(c).p() == 0)).collect();
    let todo = out.iter().map(|&c| after[0][c as usize].unwrap_or((1, 'b'))).collect();
    let (d, rows) = export(&mut g, &deck, &out, &back);
    let mut doubt = vec![];
    for (i, &c) in rows.iter().enumerate() {
        if back.contains(&c) || after[0][c as usize].is_some_and(|z| z.1 == 'k') {
            continue;
        }
        let me = trait_of(&g, after[0][c as usize], c);
        let same = runs.iter().zip(&after).skip(1).all(|(r, z)| {
            if (c as usize) < old {
                trait_of(r, z[c as usize], c) == me
            } else {
                (old..r.cards.len()).any(|y| trait_of(r, z[y], y as Id) == me)
            }
        });
        if !same {
            doubt.push(i)
        }
    }
    let places = (0..3).filter(|&l| runs.iter().any(|r| r.open[l] && r.locs[l] != g.locs[l])).collect();
    Ok(Next { g, d, doubt, places, drawn: back.len(), todo, log, sure })
}
fn turn_json(n: Next) -> Result<String, String> {
    let log = list(&n.log.iter().map(|s| js(s)).collect::<Vec<_>>());
    if n.g.done {
        let mut g = n.g;
        let pw: Vec<String> = (0..3).map(|l| pair([g.loc_power(l, 0), g.loc_power(l, 1)])).collect();
        return Ok(format!("{{\"done\":true,\"winner\":{},\"sure\":{},\"pw\":{},\"log\":{log}}}", g.winner.map_or(-1, |w| w as i64), n.sure, list(&pw)));
    }
    let todo: Vec<String> = n.todo.iter().map(|(s, z)| format!("{{\"s\":{s},\"z\":\"{z}\"}}")).collect();
    let places: Vec<String> = n.places.iter().map(|l| l.to_string()).collect();
    let mut b = build(n.d)?;
    let s = show(&mut b, &n.doubt);
    Ok(format!("{{{s},\"drawn\":{},\"todo\":{},\"locDoubt\":{},\"log\":{log}}}", n.drawn, list(&todo), list(&places)))
}

// ================= commandes =================
/// Une commande du tuteur : « voir », « conseil [mondes] » ou « tour », puis la description à partir de la ligne suivante.
pub fn command(net: Option<&Net>, known: &[Vec<u16>], cmd: &str) -> String {
    let (head, text) = cmd.split_once('\n').unwrap_or((cmd, ""));
    let mut w = head.split(' ');
    let r = parse(text).and_then(|(d, o)| match w.next() {
        Some("tour") => turn(d, o, known).and_then(turn_json),
        Some("conseil") => {
            let mut b = build(d)?;
            let net = net.ok_or("L'IA n'est pas chargée.")?;
            let seed = b.g.turn as u64 ^ o.seed << 8;
            let v = advise(net, &b.g, known, w.next().and_then(|x| x.parse().ok()).unwrap_or(160).clamp(2, 2000), seed);
            let v0 = v[0].q;
            let row = |c: Id| b.ids.iter().position(|&y| y == c).unwrap_or(0);
            let v: Vec<String> = v.iter().take(3).map(|a| {
                let m: Vec<String> = gestures(&b.g, 0, &a.plan).iter().map(|&(c, k, l)| format!("{{\"s\":0,\"k\":\"{k}\",\"i\":{},\"l\":{l}}}", row(c))).collect();
                format!("{{\"q\":{:.4},\"gap\":{:.4},\"err\":{:.4},\"x\":{},\"moves\":{}}}", a.q, a.gap, a.err, js(&describe(&b.g, 0, &a.plan)), list(&m))
            }).collect();
            let (up, out) = stakes(&b.g, 0, (v0 + 1.0) / 2.0, RULE);
            Ok(format!("{{\"plans\":{},\"bet\":{{\"snap\":{up},\"flee\":{out}}},{}}}", list(&v), show(&mut b, &[])))
        }
        _ => build(d).map(|mut b| format!("{{{}}}", show(&mut b, &[]))),
    });
    r.unwrap_or_else(|e| format!("{{\"err\":{}}}", js(&e)))
}

/// Pour les tests en Python : une partie du moteur décrite comme la voit le joueur 0.
pub fn picture(g: &Game, deck: &[u16]) -> String {
    let mut g = g.clone();
    let (d, _) = export(&mut g, deck, &[], &[]);
    text(&d)
}
fn text(d: &Desc) -> String {
    let kv = |v: &Fields| v.iter().map(|(a, b)| format!("{a}={b}")).collect::<Vec<_>>().join(" ");
    let mut s = format!("g {}\ndeck {}\nlocs {}\n", kv(&d.g), d.deck.iter().map(|&x| DEFS[x as usize].key).collect::<Vec<_>>().join(","),
        d.locs.map(|l| if l == 0 { "?" } else { LOCS[l as usize].0 }).join(" "));
    for c in &d.cards {
        s += &format!("c {}\n", kv(c))
    }
    s
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::env::{greedy_action, random_action};

    const N: usize = 1500;
    fn decks() -> Vec<Vec<u16>> {
        // des cartes tirées au hasard : tous les effets passent
        let mut rng = Rng(5);
        (0..2 * N).map(|_| {
            let mut v = POOL.clone();
            rng.sample(&mut v, 12);
            v[..12].to_vec()
        }).collect()
    }
    fn play(g: &mut Game, rng: &mut Rng) {
        for p in 0..2 {
            while !g.done && !g.passed[p] {
                let a = if rng.below(2) == 0 { random_action(g, p, rng) } else { greedy_action(g, p, rng) };
                g.act(p, a);
                if a == END_TURN {
                    break;
                }
            }
        }
    }
    /// Tout ce que le joueur 0 voit, sans les numéros internes.
    fn sight(g: &mut Game) -> Vec<String> {
        let mut v = vec![format!("tour {} énergie {} adversaire {} {} lieux {:?} {:?}", g.turn, g.energy[0], g.hand[1].len(), g.deck[1].len(), g.open, [0, 1, 2].map(|l| if g.open[l] { g.locs[l] } else { 0 }))];
        v.push(format!("{:?}", [0, 1, 2].map(|l| (g.loc_power(l, 0), g.loc_power(l, 1), g.margin(l, 0)))));
        v.push(format!("priorité {} compteurs {:?} {:?} {:?} {} {}", g.priority, g.own_lost, g.discard_count, g.moved_count, g.destroyed_count, g.destroyed_power));
        v.push(format!("{:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?}", g.max_energy, g.made_cost, (g.full_turns, g.made_n, g.idle, g.multi, g.reveals, g.glides, g.disc_turns, g.lost_at), g.thieves, g.viruses, g.played_last_turn, g.unspent, g.stones));
        v.push(format!("lieux {:?} {:?} {} {:?} {:?}", g.loc_used, [0, 1, 2].map(|l| if g.open[l] { g.loc_mark[l] } else { 0 }), g.doze >= g.turn - 1, g.redraw, [0, 1].map(|p| g.held[p].filter(|c| g.discarded[p].contains(c)).map(|c| g.name(c)))));
        v.push(format!("{:?}", g.next_fx.iter().map(|f| f.iter().map(|&(t, x)| (t, if t == k::NICOMINORU { x % 8 } else { x })).collect::<Vec<_>>()).collect::<Vec<_>>()));
        v.push(format!("{:?}", g.legal(0, false).iter().enumerate().filter(|x| *x.1).map(|x| x.0).collect::<Vec<_>>()));
        let mut one = |g: &mut Game, c: Id, tag: &str| {
            let mut f = read(g.c(c));
            f[F.len() - 1] = 0;
            if g.c(c).p() == 1 || g.c(c).quick < g.turn {
                f[15] = 0 // pioche trop ancienne pour compter
            }
            if tag == "deck" {
                (f[24], f[25]) = (0, 0)
            }
            let died = F.iter().position(|&y| y == "died").unwrap();
            if tag != "détruite" || f[died] < g.turn as i64 - 1 {
                f[died] = 0 // Elixir ne regarde que le tour précédent
            }
            if c >= 12 {
                f[12] = 0 // choisie dans le deck de l'autre : sans effet pour moi
            }
            if g.c(c).p() == 1 {
                (f[12], f[20]) = (0, 0)
            }
            if g.c(c).t == k::GALACTUSFS {
                f[13] = (f[13] > 0) as i64
            }
            if g.c(c).t == k::PUNISHERWM && g.c(c).p() == 1 && !tag.starts_with("lieu") {
                f[13] = 0 // lieu marqué, encore caché
            }
            if tag != "main" {
                f[F.iter().position(|&k| k == "sh").unwrap()] = 0 // ne compte que dans une main
            }
            let (pw, x) = (g.power(c), *g.c(c));
            let cost = if tag == "main" || (tag == "deck" && x.t != k::MONSTRO) { g.cost(c) } else { x.cost() };
            v.push(format!("{tag} {} {} {} {pw} {cost} {f:?}", name(x.d), name(x.t), x.p()))
        };
        for l in 0..3 {
            for p in 0..2 {
                for c in g.revealed(l, p).to_vec() {
                    one(g, c, &format!("lieu {l}"))
                }
            }
        }
        for c in g.hand[0].to_vec() {
            one(g, c, "main")
        }
        let mut d = g.deck[0].clone();
        d.sort_by_key(|&c| (g.c(c).d, g.c(c).t, g.c(c).perm, g.c(c).cost_mod, g.c(c).chosen));
        d.retain(|&c| !g.c(c).fog); // ni nommées, ni comptées ici : voir _.fog
        for c in d {
            one(g, c, "deck")
        }
        for p in 0..2 {
            for c in g.discarded[p].clone() {
                one(g, c, "défausse")
            }
            for c in g.grave[p].clone() {
                one(g, c, "détruite")
            }
        }
        let order: Vec<&str> = g.in_play().iter().map(|&c| g.name(c)).collect();
        v.push(format!("{order:?}"));
        v
    }
    fn rebuilt(g: &Game, deck: &[u16]) -> Built {
        let t = picture(g, deck);
        build(parse(&t).unwrap().0).unwrap_or_else(|e| panic!("{e}\n{t}"))
    }

    /// De vraies parties, décrites puis reconstruites au début de chaque tour : tout ce qui se voit est identique.
    #[test]
    fn real_positions_come_back_the_same() {
        let decks = decks();
        let mut n = 0;
        for i in 0..N {
            let mut g = Game::new([&decks[2 * i], &decks[2 * i + 1]], i as u64, None).unwrap();
            let mut rng = Rng(i as u64);
            while !g.done {
                let mut b = rebuilt(&g, &decks[2 * i]);
                if (0..12).any(|c| g.c(c).p() == 1 && !g.c(c).seen)
                    || (g.at(0, loc::MINDSCAPE) || g.at(1, loc::MINDSCAPE) || g.at(2, loc::MINDSCAPE)) && g.turn >= 6 && PACKS.iter().any(|x| decks[2 * i].contains(&x.0)) // pierres échangées
                    || PACKS.iter().any(|x| decks[2 * i].contains(&x.0) && (x.1.iter().any(|t| g.cards.iter().filter(|y| y.d == *t).count() < 1 + decks[2 * i + 1].contains(&x.0) as usize)
                        || !decks[2 * i + 1].contains(&x.0) && g.cards.iter().any(|y| y.p() == 1 && !y.seen && x.1.contains(&y.d)))) {
                    break; // une pierre transformée, ou une carte volée dans mon deck sans être montrée : je la crois encore dans mon deck
                }
                let (x, y) = (sight(&mut g), sight(&mut b.g));
                for (x, y) in x.iter().zip(&y) {
                    assert_eq!(x, y, "partie {i} tour {}\n{}", g.turn, picture(&g, &decks[2 * i]))
                }
                assert_eq!(x.len(), y.len());
                n += 1;
                play(&mut g, &mut rng)
            }
        }
        assert!(n > 1000)
    }

    /// Changer la main et le deck cachés de l'adversaire ne change pas la description.
    #[test]
    fn nothing_hidden_leaks() {
        let decks = decks();
        for i in 0..N {
            let mut g = Game::new([&decks[2 * i], &decks[2 * i + 1]], i as u64, None).unwrap();
            let mut rng = Rng(i as u64);
            while !g.done {
                let t = picture(&g, &decks[2 * i]);
                let mut other = g.determinize(0, 99);
                for c in 12..24 {
                    if !other.c(c).seen && other.c(c).p() == 1 && !other.c(c).created {
                        let l = other.c(c).loc;
                        *other.m(c) = Card::new(k::HULK, 1);
                        other.m(c).loc = l
                    }
                }
                (other.energy, other.priority) = (g.energy, g.priority);
                assert_eq!(t, picture(&other, &decks[2 * i]), "partie {i}");
                play(&mut g, &mut rng)
            }
        }
    }

    /// Un vrai tour, raconté au tuteur : ce qu'il annonce sans le marquer « à vérifier » est ce qui s'est vraiment passé.
    #[test]
    fn a_told_turn_matches_the_real_one() {
        let decks = decks();
        let (mut rows, mut bad, mut unsure, mut games) = (0, 0, 0, 0);
        for i in 0..N {
            let deck = &decks[2 * i];
            let mut g = Game::new([deck, &decks[2 * i + 1]], i as u64, None).unwrap();
            let mut rng = Rng(i as u64);
            while !g.done {
                let (d, ids) = export(&mut g.clone(), deck, &[], &[]);
                let mut o = Order { seed: i as u64, ..Default::default() };
                let start = g.clone();
                let hidden = g.asleep.len();
                for p in 0..2 {
                    let mut plan = vec![];
                    let mut w = start.clone();
                    while !plan.ends_with(&[END_TURN]) {
                        let a = if rng.below(2) == 0 { random_action(&mut w, p, &mut rng) } else { greedy_action(&mut w, p, &mut rng) };
                        plan.push(a);
                        w.act(p, a)
                    }
                    for (c, kind, loc) in gestures(&start, p, &plan) {
                        let at = ids.iter().position(|&y| y == c);
                        o.moves.push(Move { side: p, kind: kind.into(), at, d: at.is_none().then(|| start.c(c).d), created: start.c(c).created, loc })
                    }
                    for a in plan {
                        g.act(p, a)
                    }
                }
                if g.turn < 4 {
                    o.next = g.locs[g.turn as usize - 1]
                }
                if g.turn < 4 && o.next == loc::DESTROYED {
                    break; // le lieu révélé s'est détruit aussitôt : l'utilisateur donnerait son vrai nom
                }
                if hidden > 0 || (0..12).any(|c| g.c(c).p() == 1 && !g.c(c).seen) {
                    break;
                }
                let n = turn(d, o, &decks[..40]).unwrap_or_else(|e| panic!("{e} : partie {i}"));
                games += 1;
                if g.done {
                    assert!(n.g.done);
                    if n.sure {
                        rows += 1;
                        bad += (n.g.winner != g.winner) as i32
                    }
                    break;
                }
                build(n.d.clone()).unwrap_or_else(|e| panic!("{e} : partie {i}"));
                let (real, _) = export(&mut g.clone(), deck, &[], &[]);
                let key = |e: &Fields| ["s", "z", "d", "t", "perm", "cm", "sil"].map(|k| get(e, k).unwrap_or("").to_string());
                let truth: Vec<_> = real.cards.iter().map(key).collect();
                for (j, e) in n.d.cards.iter().enumerate() {
                    if n.doubt.contains(&j) {
                        unsure += 1
                    } else if get(e, "z") != Some("k") {
                        rows += 1;
                        if !truth.contains(&key(e)) {
                            bad += 1;
                            if std::env::var("VOIR").is_ok() {
                                println!("FAUX {:?} {e:?}", start.locs.map(|l| LOCS[l as usize].0))
                            }
                        }
                    }
                }
            }
        }
        println!("{games} tours, {rows} lignes sûres dont {bad} fausses, {unsure} à vérifier");
        assert!(bad * 50 < rows, "{bad} lignes fausses sur {rows}")
    }

    /// Mesure des règles de mise, avec réflexion des deux côtés : cubes par partie contre « snap à 70 %, fuite à 25 % ».
    /// POIDS=modèle.bin PARTIES=1000 cargo test --release bets -- --ignored --nocapture
    #[test]
    #[ignore]
    fn bets() {
        let net = Net::parse(&std::fs::read(std::env::var("POIDS").unwrap()).unwrap()).unwrap();
        let n: usize = std::env::var("PARTIES").map_or(200, |x| x.parse().unwrap());
        let known: Vec<Vec<u16>> = std::fs::read_to_string(std::env::var("DECKS").unwrap()).unwrap().lines()
            .map(|l| l.split(',').map(|k| card_key(k).unwrap()).collect()).collect();
        let rules: Vec<Rule> = std::env::var("REGLES").unwrap().split(';').map(|r| {
            let v: Vec<f64> = r.split(',').map(|x| x.parse().unwrap()).collect();
            Rule { snap: v[0], last: v[1], flee: [v[2], v[3]] }
        }).collect();
        for rule in rules {
            let (net, known) = (&net, &known);
            let res: Vec<f64> = std::thread::scope(|s| (0..2).map(|t| s.spawn(move || (0..n / 2).map(|i| {
                let i = (2 * i + t) as u64;
                let mut r = Rng(7 ^ (i / 2).wrapping_mul(0xD134_2543_DE82_EF95)); // la même partie, chacun son côté
                let me = (i % 2) as usize;
                let d = [0, 1].map(|_| known[r.below(known.len())].clone());
                let mut g = Game::new([&d[0], &d[1]], r.next(), None).unwrap();
                while !g.done {
                    let first = r.below(2);
                    let mut plan = [vec![], vec![]];
                    for p in [first, 1 - first] {
                        let t = think(net, &g, p, Budget { plans: 6, worlds: 16, rollouts: 1, temp: 1.3, beam: 4, wide: 0, reply: 0, finals: 0, depth: 0 }, Some(known), r.next());
                        let q = (t.plans[0].1 + 1.0) / 2.0;
                        let (up, out) = if p == me { stakes(&g, p, q, rule) } else { (q > 0.7 && !g.snapped[p], q < 0.25) };
                        if out {
                            g.act(p, RETREAT);
                            break;
                        }
                        if up {
                            g.act(p, SNAP)
                        }
                        plan[p] = t.plans[0].0.clone()
                    }
                    if !g.done {
                        for p in 0..2 {
                            for &a in &plan[p] {
                                g.act(p, a)
                            }
                        }
                    }
                }
                g.winner.map_or(0.0, |w| if w == me { g.cubes as f64 } else { -(g.cubes as f64) })
            }).collect::<Vec<_>>())).collect::<Vec<_>>().into_iter().flat_map(|h| h.join().unwrap()).collect());
            let m = res.iter().sum::<f64>() / res.len() as f64;
            let sd = (res.iter().map(|x| (x - m).powi(2)).sum::<f64>() / res.len() as f64).sqrt();
            println!("snap {} / {} au dernier tour, fuite {:?} : {m:+.3} ±{:.3}", rule.snap, rule.last, rule.flee, 1.96 * sd / (res.len() as f64).sqrt())
        }
    }
}
