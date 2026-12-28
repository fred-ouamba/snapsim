//! Liaison Python : `Game` (une partie, pour tester ou jouer) et `VecEnv` (des milliers en parallèle).
use crate::cards::DEFS;
use crate::engine::{self, Game, N_ACTIONS};
use crate::env::*;
use crate::locations::LOCS;
use crate::look::{look, N_LOOK};
use crate::util::Rng;
use numpy::{PyArray1, PyArrayMethods, PyReadonlyArray1, PyReadonlyArray2, PyUntypedArrayMethods};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use rayon::prelude::*;

fn card_index(key: &str) -> PyResult<u16> {
    DEFS.iter().skip(1).position(|d| d.key == key).map(|i| i as u16 + 1)
        .ok_or_else(|| PyValueError::new_err(format!("carte inconnue : {key}")))
}
fn deck_index(d: &[String]) -> PyResult<Vec<u16>> {
    d.iter().map(|k| card_index(k)).collect()
}

/// Observations de n parties, à plat.
struct Buf {
    n: usize,
    card_ids: Vec<i32>,
    text_ids: Vec<i32>,
    card_feats: Vec<f32>,
    loc_ids: Vec<i32>,
    loc_feats: Vec<f32>,
    glob: Vec<f32>,
    mask: Vec<bool>,
    /// Aperçus, vide si on ne les demande pas.
    look: Vec<f32>,
}
impl Buf {
    fn new(n: usize) -> Buf {
        Buf {
            n,
            card_ids: vec![0; n * N_CARDS],
            text_ids: vec![0; n * N_CARDS],
            card_feats: vec![0.0; n * N_CARDS * N_FEATS],
            loc_ids: vec![0; n * 3],
            loc_feats: vec![0.0; n * 3 * N_LOC_FEATS],
            glob: vec![0.0; n * N_GLOB],
            mask: vec![false; n * N_ACTIONS],
            look: vec![],
        }
    }
    fn rows(&mut self) -> Vec<ObsOut<'_>> {
        let mut a = self.card_ids.chunks_mut(N_CARDS);
        let mut b = self.text_ids.chunks_mut(N_CARDS);
        let mut c = self.card_feats.chunks_mut(N_CARDS * N_FEATS);
        let mut d = self.loc_ids.chunks_mut(3);
        let mut e = self.loc_feats.chunks_mut(3 * N_LOC_FEATS);
        let mut f = self.glob.chunks_mut(N_GLOB);
        let mut g = self.mask.chunks_mut(N_ACTIONS);
        (0..self.n)
            .map(|_| ObsOut {
                card_ids: a.next().unwrap(), text_ids: b.next().unwrap(), card_feats: c.next().unwrap(),
                loc_ids: d.next().unwrap(), loc_feats: e.next().unwrap(), glob: f.next().unwrap(), mask: g.next().unwrap(),
            })
            .collect()
    }
    fn dict<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let (d, n) = (PyDict::new(py), self.n);
        d.set_item("card_ids", PyArray1::from_slice(py, &self.card_ids).reshape([n, N_CARDS])?)?;
        d.set_item("text_ids", PyArray1::from_slice(py, &self.text_ids).reshape([n, N_CARDS])?)?;
        d.set_item("card_feats", PyArray1::from_slice(py, &self.card_feats).reshape([n, N_CARDS, N_FEATS])?)?;
        d.set_item("loc_ids", PyArray1::from_slice(py, &self.loc_ids).reshape([n, 3])?)?;
        d.set_item("loc_feats", PyArray1::from_slice(py, &self.loc_feats).reshape([n, 3, N_LOC_FEATS])?)?;
        d.set_item("glob", PyArray1::from_slice(py, &self.glob).reshape([n, N_GLOB])?)?;
        d.set_item("mask", PyArray1::from_slice(py, &self.mask).reshape([n, N_ACTIONS])?)?;
        if !self.look.is_empty() {
            d.set_item("look", PyArray1::from_slice(py, &self.look).reshape([n, N_ACTIONS, N_LOOK])?)?;
        }
        Ok(d)
    }
}

#[pyclass(name = "Game")]
struct PyGame {
    g: Game,
    rng: [Rng; 2],
}

#[pymethods]
impl PyGame {
    #[new]
    #[pyo3(signature = (deck0, deck1, seed, locations=None))]
    fn new(deck0: Vec<String>, deck1: Vec<String>, seed: u64, locations: Option<Vec<String>>) -> PyResult<Self> {
        let locs = match locations {
            None => None,
            Some(v) if v.len() == 3 => {
                let mut o = [0; 3];
                for (a, key) in o.iter_mut().zip(&v) {
                    *a = engine::loc_index(key).filter(|&i| i > 0).ok_or_else(|| PyValueError::new_err(format!("lieu inconnu : {key}")))?
                }
                Some(o)
            }
            _ => return Err(PyValueError::new_err("il faut 3 lieux")),
        };
        let g = Game::new([&deck_index(&deck0)?, &deck_index(&deck1)?], seed, locs).map_err(PyValueError::new_err)?;
        Ok(PyGame { g, rng: [Rng(seed), Rng(!seed)] })
    }
    #[pyo3(signature = (p, snap=true))]
    fn legal_actions(&mut self, p: usize, snap: bool) -> PyResult<Vec<usize>> {
        check_player(p)?;
        let m = self.g.legal(p, snap);
        Ok((0..N_ACTIONS).filter(|&a| m[a]).collect())
    }
    fn act(&mut self, p: usize, a: usize) -> PyResult<()> {
        check_player(p)?;
        if a >= N_ACTIONS || !self.g.legal(p, true)[a] {
            return Err(PyValueError::new_err(format!("action illégale {a} pour le joueur {p}")));
        }
        self.g.act(p, a);
        Ok(())
    }
    #[pyo3(signature = (p, snap=true))]
    fn obs<'py>(&mut self, py: Python<'py>, p: usize, snap: bool) -> PyResult<Bound<'py, PyDict>> {
        check_player(p)?;
        let mut b = Buf::new(1);
        observe(&mut self.g, p, snap, &mut b.rows()[0]);
        b.dict(py)
    }
    fn seed_bots(&mut self, a: u64, b: u64) {
        self.rng = [Rng(a), Rng(b)]
    }
    fn greedy(&mut self, p: usize) -> PyResult<usize> {
        check_player(p)?;
        Ok(greedy_action(&mut self.g, p, &mut self.rng[p]))
    }
    /// Tour complet choisi par un bot, sans le jouer.
    fn bot_turn(&mut self, p: usize, bot: &str) -> PyResult<Vec<usize>> {
        check_player(p)?;
        let (g, r) = (&self.g, &mut self.rng[p]);
        match bot {
            "planner" => Ok(crate::bots::planner_turn(g, p, r, None)),
            "finisher" => Ok(crate::bots::finisher_turn(g, p, r, None)),
            _ => Err(PyValueError::new_err("bot : planner ou finisher")),
        }
    }
    fn random(&mut self, p: usize) -> PyResult<usize> {
        check_player(p)?;
        Ok(random_action(&mut self.g, p, &mut self.rng[p]))
    }
    /// Aperçu (depth 1), et plan (depth 2), de chaque action : tableau (72, 14). Voir src/look.rs.
    #[pyo3(signature = (p, depth=2))]
    fn look<'py>(&self, py: Python<'py>, p: usize, depth: u8) -> PyResult<Bound<'py, PyAny>> {
        check_player(p)?;
        let mut v = vec![0f32; N_ACTIONS * N_LOOK];
        look(&self.g, p, depth, &mut v);
        Ok(PyArray1::from_vec(py, v).reshape([N_ACTIONS, N_LOOK])?.into_any())
    }
    /// Un monde imaginé par p : même vue, cartes cachées retirées au sort.
    fn determinize(&self, p: usize, seed: u64) -> PyResult<PyGame> {
        check_player(p)?;
        Ok(PyGame { g: self.g.determinize(p, seed), rng: self.rng.clone() })
    }
    /// La partie décrite comme la voit le joueur 0, pour le tuteur (src/setup.rs).
    fn picture(&self, deck: Vec<String>) -> PyResult<String> {
        Ok(engine::setup::picture(&self.g, &deck_index(&deck)?))
    }
    /// Pour les tests : état complet, énergie forcée, carte ajoutée en main.
    fn state(&mut self) -> Vec<Vec<i64>> {
        self.g.state()
    }
    fn set_energy(&mut self, e: i64) {
        self.g.energy = [e; 2]
    }
    fn passed(&self, p: usize) -> bool {
        self.g.passed[p]
    }
    #[getter]
    fn done(&self) -> bool {
        self.g.done
    }
    #[getter]
    fn winner(&self) -> Option<usize> {
        self.g.winner
    }
    #[getter]
    fn turn(&self) -> i32 {
        self.g.turn
    }
    #[getter]
    fn cubes(&self) -> i64 {
        self.g.cubes
    }
    /// Texte lisible du plateau.
    fn __str__(&mut self) -> String {
        let g = &mut self.g;
        let mut s = format!("Tour {} | cubes {} | énergie {:?}\n", g.turn, g.cubes, g.energy);
        for l in 0..3 {
            let name = if g.open[l] { LOCS[g.locs[l] as usize].0 } else { "?" };
            s += &format!("  {name} : {} - {}\n", g.loc_power(l, 0), g.loc_power(l, 1));
            for p in 0..2 {
                let v: Vec<String> = g.board[l][p].iter().copied().collect::<Vec<_>>().into_iter()
                    .map(|c| { let pw = g.power(c); let x = g.c(c); format!("{}{} {pw}", if x.revealed { "" } else { "?" }, DEFS[x.d as usize].name) }).collect();
                s += &format!("    J{p} [{}]\n", v.join(", "))
            }
        }
        for p in 0..2 {
            let v: Vec<&str> = g.hand[p].iter().map(|&c| DEFS[g.c(c).d as usize].name).collect();
            s += &format!("  main J{p} : {}\n", v.join(", "))
        }
        s
    }
}
/// "self", "greedy"... ou un mélange pondéré : "self:0.7,planner:0.2,finisher:0.1".
fn parse_mix(s: &str) -> PyResult<Mix> {
    let v: Option<Mix> = s.split(',').map(|x| {
        let (k, w) = x.split_once(':').unwrap_or((x, "1"));
        Some((Opponent::parse(k.trim())?, w.trim().parse().ok().filter(|w: &f64| *w >= 0.0)?))
    }).collect();
    v.filter(|v| v.iter().map(|x| x.1).sum::<f64>() > 0.0)
        .ok_or_else(|| PyValueError::new_err("opponent : self, random, greedy, planner, finisher, ou un mélange comme self:0.7,planner:0.3"))
}
fn check_player(p: usize) -> PyResult<()> {
    if p > 1 { Err(PyValueError::new_err("joueur 0 ou 1")) } else { Ok(()) }
}

#[pyclass]
struct VecEnv {
    envs: Vec<Env>,
    pool: Vec<Vec<u16>>,
    snap: bool,
    look: u8,
    mix: Mix,
    how: Shuffle,
    threads: rayon::ThreadPool,
    buf: Buf,
}

#[pymethods]
impl VecEnv {
    #[new]
    #[pyo3(signature = (n, decks, snap=false, seed=0, opponent="self", threads=0, random_decks=0.0, mutate_decks=0.0, look=0))]
    #[allow(clippy::too_many_arguments)]
    fn new(n: usize, decks: Vec<Vec<String>>, snap: bool, seed: u64, opponent: &str, threads: usize, random_decks: f64, mutate_decks: f64, look: u8) -> PyResult<Self> {
        let pool = decks.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        if pool.is_empty() || n == 0 {
            return Err(PyValueError::new_err("il faut au moins un deck et une partie"));
        }
        for d in &pool {
            Game::new([d, d], 0, None).map_err(PyValueError::new_err)?;
        }
        let mix = parse_mix(opponent)?;
        let how = Shuffle { random: random_decks, mutate: mutate_decks };
        if random_decks < 0.0 || mutate_decks < 0.0 || random_decks + mutate_decks > 1.0 {
            return Err(PyValueError::new_err("random_decks + mutate_decks doit être entre 0 et 1"));
        }
        let threads = rayon::ThreadPoolBuilder::new().num_threads(threads).build().map_err(|e| PyValueError::new_err(e.to_string()))?;
        let mut r = Rng(seed);
        let envs = (0..n).map(|_| Env::new(&pool, r.next(), &mix, how)).collect();
        Ok(VecEnv { envs, pool, snap, look, mix, how, threads, buf: Buf { look: vec![0.0; if look > 0 { n * N_ACTIONS * N_LOOK } else { 0 }], ..Buf::new(n) } })
    }
    /// Change les adversaires des prochaines parties, par exemple "self:0.7,planner:0.3".
    fn set_opponent(&mut self, opponent: &str) -> PyResult<()> {
        self.mix = parse_mix(opponent)?;
        Ok(())
    }
    /// Observations actuelles, sans rien changer.
    fn observe<'py>(&mut self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        py.detach(|| self.run(None));
        self.info(py, vec![0.0; self.envs.len() * 2], vec![false; self.envs.len()])
    }
    /// Une action par partie. Les parties finies redémarrent toutes seules.
    fn step<'py>(&mut self, py: Python<'py>, actions: PyReadonlyArray1<'py, i64>) -> PyResult<Bound<'py, PyDict>> {
        let a = actions.as_slice()?;
        if a.len() != self.envs.len() {
            return Err(PyValueError::new_err("il faut une action par partie"));
        }
        // vérifié avant de toucher à quoi que ce soit
        for (i, (e, &x)) in self.envs.iter_mut().zip(a).enumerate() {
            if x < 0 || x as usize >= N_ACTIONS || !e.g.legal(e.player, self.snap)[x as usize] {
                return Err(PyValueError::new_err(format!("action illégale {x} dans la partie {i}")));
            }
        }
        let (r, d) = py.detach(|| self.run(Some(a)));
        self.info(py, r, d)
    }
    /// Pour chaque partie de `idx`, `copies` mondes possibles vus par le joueur qui doit décider : la main adverse,
    /// l'ordre des decks et les lieux non révélés sont retirés au sort, le plan adverse est effacé.
    fn worlds(&self, py: Python<'_>, idx: Vec<usize>, copies: usize, seed: u64) -> PyResult<Games> {
        if idx.iter().any(|&i| i >= self.envs.len()) {
            return Err(PyValueError::new_err("partie inconnue"));
        }
        let envs = &self.envs;
        let games = py.detach(|| {
            (0..idx.len() * copies).into_par_iter().with_min_len(32).map(|j| {
                let e = &envs[idx[j / copies]];
                let s = Rng(seed.wrapping_add((j as u64).wrapping_mul(0xD1342543DE82EF95))).next();
                (e.g.determinize(e.player, s), e.player as u8)
            }).collect()
        });
        Ok(Games { games })
    }
    #[getter]
    fn n(&self) -> usize {
        self.envs.len()
    }
}

/// Un lot de parties imaginées, pour la recherche. Chaque partie a son « moi » : le joueur qui réfléchit.
#[pyclass]
struct Games {
    games: Vec<(Game, u8)>,
}
impl Games {
    fn check(&self, idx: &[i64]) -> PyResult<()> {
        // strictement croissant : pas de doublon, donc accès parallèle sans conflit
        if idx.windows(2).any(|w| w[0] >= w[1]) || idx.first().is_some_and(|&i| i < 0) || idx.last().is_some_and(|&i| i as usize >= self.games.len()) {
            return Err(PyValueError::new_err("index croissants et valides attendus"));
        }
        Ok(())
    }
    fn pick(&mut self, idx: &[i64]) -> Vec<&mut (Game, u8)> {
        let mut want = idx.iter().peekable();
        self.games.iter_mut().enumerate().filter_map(|(i, g)| (want.peek() == Some(&&(i as i64))).then(|| { want.next(); g })).collect()
    }
}
#[pymethods]
impl Games {
    #[getter]
    fn n(&self) -> usize {
        self.games.len()
    }
    /// Observations des parties `idx`, vues par « moi » ou par l'adversaire.
    #[pyo3(signature = (idx, me, depth=0))]
    fn observe<'py>(&mut self, py: Python<'py>, idx: PyReadonlyArray1<'py, i64>, me: bool, depth: u8) -> PyResult<Bound<'py, PyDict>> {
        let idx = idx.as_slice()?;
        self.check(idx)?;
        let mut b = Buf::new(idx.len());
        let mut gs = self.pick(idx);
        let mut rows = b.rows();
        py.detach(|| {
            gs.par_iter_mut().zip(rows.par_iter_mut()).with_min_len(64).for_each(|(g, o)| {
                let p = g.1 as usize;
                observe(&mut g.0, if me { p } else { 1 - p }, false, o)
            })
        });
        drop(rows);
        if depth > 0 {
            b.look = vec![0.0; idx.len() * N_ACTIONS * N_LOOK];
            let out = &mut b.look;
            py.detach(|| {
                gs.par_iter().zip(out.par_chunks_mut(N_ACTIONS * N_LOOK)).with_min_len(4).for_each(|(g, o)| {
                    let p = g.1 as usize;
                    look(&g.0, if me { p } else { 1 - p }, depth, o)
                })
            })
        }
        b.dict(py)
    }
    /// Une action par partie de `idx`. Elle doit venir du masque d'`observe`.
    fn act(&mut self, py: Python<'_>, idx: PyReadonlyArray1<'_, i64>, me: bool, actions: PyReadonlyArray1<'_, i64>) -> PyResult<()> {
        let (idx, a) = (idx.as_slice()?, actions.as_slice()?);
        self.check(idx)?;
        if a.len() != idx.len() {
            return Err(PyValueError::new_err("il faut une action par partie"));
        }
        let mut gs = self.pick(idx);
        let bad = py.detach(|| {
            gs.par_iter_mut().zip(a.par_iter()).with_min_len(64).map(|(g, &x)| {
                let p = if me { g.1 as usize } else { 1 - g.1 as usize };
                let ok = x >= 0 && (x as usize) < N_ACTIONS && g.0.legal(p, false)[x as usize];
                if ok { g.0.act(p, x as usize) }
                !ok
            }).any(|b| b)
        });
        if bad { Err(PyValueError::new_err("action illégale")) } else { Ok(()) }
    }
    /// Pour chaque k : copie la partie src[k], y joue le plan plans[k] (complété par des -1) pour « moi », et résout.
    fn play_plans(&self, py: Python<'_>, src: PyReadonlyArray1<'_, i64>, plans: PyReadonlyArray2<'_, i64>) -> PyResult<Games> {
        let (src, w, flat) = (src.as_slice()?, plans.shape()[1], plans.as_slice()?);
        if w == 0 || flat.len() != src.len() * w || src.iter().any(|&i| i < 0 || i as usize >= self.games.len()) {
            return Err(PyValueError::new_err("plans et parties incompatibles"));
        }
        let games = &self.games;
        let out: Option<Vec<_>> = py.detach(|| {
            src.par_iter().zip(flat.par_chunks(w)).with_min_len(32).map(|(&i, plan)| {
                let mut g = games[i as usize].clone();
                let p = g.1 as usize;
                for &a in plan.iter().take_while(|&&a| a >= 0) {
                    if a as usize >= N_ACTIONS || !g.0.legal(p, false)[a as usize] {
                        return None;
                    }
                    g.0.act(p, a as usize)
                }
                Some(g)
            }).collect()
        });
        out.map(|games| Games { games }).ok_or_else(|| PyValueError::new_err("plan illégal"))
    }
    /// (finie, résultat pour « moi » : -1, 0, 1)
    fn results<'py>(&self, py: Python<'py>) -> (Bound<'py, PyArray1<bool>>, Bound<'py, PyArray1<f32>>) {
        let done = self.games.iter().map(|g| g.0.done).collect();
        let r = self.games.iter().map(|g| match g.0.winner { Some(w) => if w == g.1 as usize { 1.0 } else { -1.0 }, None => 0.0 }).collect();
        (PyArray1::from_vec(py, done), PyArray1::from_vec(py, r))
    }
    fn turns<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        PyArray1::from_vec(py, self.games.iter().map(|g| g.0.turn as i64).collect())
    }
}
impl VecEnv {
    fn run(&mut self, actions: Option<&[i64]>) -> (Vec<f32>, Vec<bool>) {
        let n = self.envs.len();
        let (mut rew, mut done) = (vec![0f32; n * 2], vec![false; n]);
        let (pool, snap, mix, how) = (&self.pool, self.snap, &self.mix, self.how);
        let mut rows = self.buf.rows();
        let envs = &mut self.envs;
        self.threads.install(|| {
            envs.par_iter_mut().zip(rows.par_iter_mut()).zip(rew.par_chunks_mut(2)).zip(done.par_iter_mut()).enumerate().with_min_len(16)
                .for_each(|(i, (((e, o), r), d))| {
                    if let Some(a) = actions {
                        if e.step(a[i] as usize) {
                            r.copy_from_slice(&e.rewards(snap));
                            *d = true;
                            e.reset(pool, mix, how)
                        }
                    }
                    observe(&mut e.g, e.player, snap, o);
                    if !e.g.staged[e.player].is_empty() {
                        // snap et fuite se décident au début du tour, avant de poser quoi que ce soit
                        (o.mask[engine::SNAP], o.mask[engine::RETREAT]) = (false, false)
                    }
                })
        });
        if self.look > 0 {
            let (envs, depth) = (&self.envs, self.look);
            let out = &mut self.buf.look;
            self.threads.install(|| {
                envs.par_iter().zip(out.par_chunks_mut(N_ACTIONS * N_LOOK)).with_min_len(4).for_each(|(e, o)| look(&e.g, e.player, depth, o))
            })
        }
        (rew, done)
    }
    fn info<'py>(&self, py: Python<'py>, rew: Vec<f32>, done: Vec<bool>) -> PyResult<Bound<'py, PyDict>> {
        let (d, n) = (self.buf.dict(py)?, self.envs.len());
        let player: Vec<i64> = self.envs.iter().map(|e| e.player as i64).collect();
        let decks: Vec<i64> = self.envs.iter().flat_map(|e| e.decks.map(|x| x as i64)).collect();
        d.set_item("player", PyArray1::from_vec(py, player))?;
        d.set_item("bot", PyArray1::from_vec(py, self.envs.iter().map(|e| e.opp != Opponent::SelfPlay).collect()))?;
        d.set_item("decks", PyArray1::from_vec(py, decks).reshape([n, 2])?)?;
        d.set_item("cubes", PyArray1::from_vec(py, self.envs.iter().map(|e| e.g.cubes).collect()))?;
        d.set_item("reward", PyArray1::from_vec(py, rew).reshape([n, 2])?)?;
        d.set_item("done", PyArray1::from_vec(py, done))?;
        Ok(d)
    }
}

/// Le modèle et la réflexion en Rust, sans PyTorch : `Brain(snapsim.model.export(net, None))`.
#[pyclass]
struct Brain {
    net: crate::nn::Net,
}
#[pymethods]
impl Brain {
    #[new]
    fn new(weights: Vec<u8>) -> PyResult<Self> {
        crate::nn::Net::parse(&weights).map(|net| Brain { net }).ok_or_else(|| PyValueError::new_err("poids illisibles"))
    }
    fn eval(&self, g: &mut PyGame, p: usize) -> PyResult<(Vec<f32>, f32)> {
        check_player(p)?;
        let (l, v) = self.net.eval(&mut g.g, p, true, true);
        Ok((l.to_vec(), v))
    }
    /// Une commande du tuteur (src/setup.rs), comme la page : la réponse est en JSON.
    fn tutor(&self, py: Python<'_>, known: Vec<Vec<String>>, cmd: &str) -> PyResult<String> {
        let known = known.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        Ok(py.detach(|| engine::setup::command(Some(&self.net), &known, cmd)))
    }
    /// Chances de snapper et de fuir pour p, au début de son tour.
    fn stake(&self, g: &mut PyGame, p: usize) -> PyResult<(f64, f64)> {
        check_player(p)?;
        Ok(self.net.stake(&mut g.g, p))
    }
    /// Justesse des chances annoncées `turns` tours avant la fin : les deux joueurs réfléchissent comme `smart`. Pour chaque partie et chaque joueur :
    /// la chance annoncée par `before`, celle de `smart`, et le résultat (1, 0,5 ou 0).
    #[pyo3(signature = (decks, known, n, before, smart, plans=32, worlds=48, seed=0, turns=1))]
    #[allow(clippy::too_many_arguments)]
    fn last_turn(&self, py: Python<'_>, decks: Vec<Vec<String>>, known: Vec<Vec<String>>, n: u64, before: (usize, usize, usize, usize), smart: (usize, usize, usize, usize), plans: usize, worlds: usize, seed: u64, turns: i32) -> PyResult<Vec<(f32, f32, f32)>> {
        let pool = decks.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        let known = known.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        let quick = crate::search::Budget { plans: 8, worlds: 8, rollouts: 1, temp: 1.3, beam: 6, wide: 0, reply: 0, finals: 0, depth: 0 };
        let way = |(wide, reply, finals, depth): (usize, usize, usize, usize)| crate::search::Budget { plans, worlds, wide, reply, finals, depth, ..quick };
        let (plain, deep) = (way(before), way(smart));
        Ok(py.detach(|| (0..n).into_par_iter().flat_map_iter(|i| {
            let mut r = Rng(seed ^ i.wrapping_mul(0xD1342543DE82EF95));
            let d = [&pool[r.below(pool.len())], &pool[r.below(pool.len())]];
            let mut g = Game::new([d[0], d[1]], r.next(), None).unwrap();
            let mut said = [(0.5, 0.5); 2];
            while !g.done {
                let (last, here) = (g.turn + turns > g.last_turn(), g.turn + turns - 1 == g.last_turn());
                let mut plan = [vec![], vec![]];
                for p in 0..2 {
                    let t = crate::search::think(&self.net, &g, p, if last { deep } else { quick }, Some(&known[..]), r.next());
                    if here {
                        let u = crate::search::think(&self.net, &g, p, plain, Some(&known[..]), r.next());
                        said[p] = ((u.plans[0].1 as f32 + 1.0) / 2.0, (t.plans[0].1 as f32 + 1.0) / 2.0)
                    }
                    plan[p] = t.plans[0].0.clone()
                }
                for p in 0..2 { for &a in &plan[p] { g.act(p, a) } }
            }
            let w = g.winner;
            (0..2).map(move |p| (said[p].0, said[p].1, match w { Some(q) if q == p => 1.0, Some(_) => 0.0, None => 0.5 }))
        }).collect()))
    }
    /// Ce que l'IA annonce à chaque tour, réglée comme sur la page (wide, reply, finals, depth), contre elle-même. Pour chaque tour et chaque joueur :
    /// (numéro de la partie, tours restants après celui-ci, note annoncée entre 0 et 1, résultat 1, 0,5 ou 0).
    #[pyo3(signature = (decks, known, n, smart, plans=32, worlds=48, seed=0))]
    #[allow(clippy::too_many_arguments)]
    fn said(&self, py: Python<'_>, decks: Vec<Vec<String>>, known: Vec<Vec<String>>, n: u64, smart: (usize, usize, usize, usize), plans: usize, worlds: usize, seed: u64) -> PyResult<Vec<(f32, f32, f32, f32)>> {
        let pool = decks.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        let known = known.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        let (wide, reply, finals, depth) = smart;
        let b = crate::search::Budget { plans, worlds, rollouts: 1, temp: 1.3, beam: 6, wide, reply, finals, depth };
        Ok(py.detach(|| (0..n).into_par_iter().flat_map_iter(|i| {
            let mut r = Rng(seed ^ i.wrapping_mul(0xD1342543DE82EF95));
            let d = [&pool[r.below(pool.len())], &pool[r.below(pool.len())]];
            let mut g = Game::new([d[0], d[1]], r.next(), None).unwrap();
            let mut v = vec![];
            while !g.done {
                let t = [0, 1].map(|p| crate::search::think(&self.net, &g, p, b, Some(&known[..]), r.next()));
                for p in 0..2 { v.push((p, (g.last_turn() - g.turn) as f32, (t[p].plans[0].1 as f32 + 1.0) / 2.0)) }
                for p in 0..2 { for &a in &t[p].plans[0].0 { g.act(p, a) } }
            }
            let w = g.winner;
            v.into_iter().map(move |(p, left, q)| (i as f32, left, q, match w { Some(x) if x == p => 1.0, Some(_) => 0.0, None => 0.5 }))
        }).collect()))
    }
    /// Les `turns` derniers tours seulement, deux façons de les jouer (`a` et `b` : wide, reply, finals, depth de Budget) : depuis la même situation, a joue le joueur 0 contre b, puis
    /// le joueur 1. Résultat de a, moyenne des deux (1 = gagne les deux). `quick` mène la partie jusque-là.
    #[pyo3(signature = (decks, known, n, a, b, plans=32, worlds=48, seed=0, turns=1))]
    #[allow(clippy::too_many_arguments)]
    fn last_duel(&self, py: Python<'_>, decks: Vec<Vec<String>>, known: Vec<Vec<String>>, n: u64, a: (usize, usize, usize, usize), b: (usize, usize, usize, usize), plans: usize, worlds: usize, seed: u64, turns: i32) -> PyResult<Vec<f32>> {
        let pool = decks.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        let known = known.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        let quick = crate::search::Budget { plans: 6, worlds: 6, rollouts: 1, temp: 1.3, beam: 6, wide: 0, reply: 0, finals: 0, depth: 0 };
        let way = |(wide, reply, finals, depth): (usize, usize, usize, usize)| crate::search::Budget { plans, worlds, wide, reply, finals, depth, ..quick };
        Ok(py.detach(|| (0..n).into_par_iter().map(|i| {
            let mut r = Rng(seed ^ i.wrapping_mul(0xD1342543DE82EF95));
            let d = [&pool[r.below(pool.len())], &pool[r.below(pool.len())]];
            let mut g = Game::new([d[0], d[1]], r.next(), None).unwrap();
            while !g.done && g.turn + turns <= g.last_turn() {
                let plan = [0, 1].map(|p| crate::search::think(&self.net, &g, p, quick, Some(&known[..]), r.next()).plans[0].0.clone());
                for p in 0..2 { for &x in &plan[p] { g.act(p, x) } }
            }
            if g.done { return 0.5 }
            let mut sum = 0.0;
            let luck = r.next();
            for me in 0..2 {
                let (mut x, mut r) = (g.clone(), Rng(luck));
                while !x.done {
                    let plan = [0, 1].map(|p| crate::search::think(&self.net, &x, p, way(if p == me { a } else { b }), Some(&known[..]), r.next()).plans[0].0.clone());
                    for p in 0..2 { for &y in &plan[p] { x.act(p, y) } }
                }
                sum += match x.winner { Some(w) if w == me => 1.0, Some(_) => 0.0, None => 0.5 }
            }
            sum / 2.0
        }).collect()))
    }
    /// Cubes gagnés contre une autre IA, les deux avec réflexion, deck adverse à deviner. `cards` : le modèle qui choisit
    /// les cartes, si ce n'est pas celui qui mise. `rule` : (snap, fuite), des seuils sur la note du meilleur plan.
    /// foes : decks de l'autre IA (par défaut, les mêmes) ; `changed` ne touche alors que ceux-là.
    /// Chaque côté = (modèle qui mise, modèle des cartes, règle ou None).
    /// back : parties aller-retour. Les parties 2i et 2i+1 ont les mêmes decks aux mêmes sièges, le même mélange et les mêmes lieux ; seules les
    /// deux IA changent de siège.
    /// smart : (largeur, réponses) du dernier tour, pour ce côté-ci seulement (voir Budget).
    /// mine : (plans, mondes, tours simulés, plans du planner) pour ce côté-ci seulement, pour comparer deux façons de réfléchir.
    #[pyo3(signature = (cards, rule, other, other_cards, other_rule, decks, known, n, plans=16, worlds=16, changed=3, seed=0, foes=None, mine=None, back=false, smart=None))]
    #[allow(clippy::too_many_arguments)]
    fn cubes(&self, py: Python<'_>, cards: PyRef<'_, Brain>, rule: Option<(f64, f64)>, other: PyRef<'_, Brain>, other_cards: PyRef<'_, Brain>, other_rule: Option<(f64, f64)>,
             decks: Vec<Vec<String>>, known: Vec<Vec<String>>, n: u64, plans: usize, worlds: usize, changed: usize, seed: u64, foes: Option<Vec<Vec<String>>>, mine: Option<(usize, usize, usize, usize)>, back: bool, smart: Option<(usize, usize)>) -> PyResult<Vec<f32>> {
        let pool = decks.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        let field = foes.map(|f| f.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()).transpose()?.filter(|f| !f.is_empty());
        let known = known.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        if pool.is_empty() || plans == 0 || worlds == 0 || changed > 12 {
            return Err(PyValueError::new_err("réglages invalides"));
        }
        let b = crate::search::Budget { plans, worlds, rollouts: 1, temp: 1.3, beam: 6, wide: 0, reply: 0, finals: 0, depth: 0 };
        let sides = [(&self.net, &cards.net, rule), (&other.net, &other_cards.net, other_rule)];
        Ok(py.detach(|| (0..n).into_par_iter().map(|i| {
            let mut r = Rng(seed ^ (if back { i / 2 } else { i }).wrapping_mul(0xD1342543DE82EF95));
            let me = (i % 2) as usize;
            let mut d = [pool[r.below(pool.len())].clone(), pool[r.below(pool.len())].clone()];
            if let Some(f) = &field {
                d[1 - me] = f[r.below(f.len())].clone()
            }
            for (q, x) in d.iter_mut().enumerate() {
                for _ in 0..if field.is_some() && q == me { 0 } else { changed } {
                    let k = r.below(12);
                    let c = r.choice(&crate::cards::POOL);
                    if !x.contains(&c) { x[k] = c }
                }
            }
            let mut g = Game::new([&d[0], &d[1]], r.next(), None).unwrap();
            if back { r = Rng(r.next() ^ i.wrapping_mul(0x9E3779B97F4A7C15)) }
            while !g.done {
                let first = r.below(2);
                let mut plan = [vec![], vec![]];
                for p in [first, 1 - first] {
                    let (bet, net, rule) = sides[(p != me) as usize];
                    let b = match mine {
                        Some((plans, worlds, rollouts, beam)) if p == me => crate::search::Budget { plans, worlds, rollouts, beam, ..b },
                        _ => b,
                    };
                    let b = match smart { Some((wide, reply)) if p == me => crate::search::Budget { wide, reply, ..b }, _ => b };
                    let t = crate::search::think(net, &g, p, b, Some(&known[..]), r.next());
                    let m = g.legal(p, true);
                    let u = r.random();
                    let (s, f) = match rule {
                        Some((s, f)) => (t.plans[0].1 > s, t.plans[0].1 < f),
                        None => { let (s, f) = bet.stake(&mut g, p); let _ = u; (s > 0.5, f > 0.5) }
                    };
                    if f { g.act(p, engine::RETREAT); break }
                    if s && m[engine::SNAP] { g.act(p, engine::SNAP) }
                    plan[p] = t.plans[0].0.clone()
                }
                if !g.done {
                    for p in 0..2 { for &a in &plan[p] { g.act(p, a) } }
                }
            }
            match g.winner { Some(w) if w == me => g.cubes as f32, Some(_) => -g.cubes as f32, None => 0.0 }
        }).collect()))
    }
    /// n parties de l'IA contre elle-même, avec réflexion et sans mise, decks tirés comme dans `cubes`. Pour chacune : le siège du premier deck, le
    /// gagnant (-1 si nul) et, à chaque tour, (tours restants, note du siège 0, note du siège 1). Les mises se rejouent ensuite (`bets.py`).
    /// other, back : l'autre IA, et des parties aller-retour, comme dans `cubes`. Le premier siège rendu est celui de cette IA-ci.
    #[pyo3(signature = (decks, known, n, plans=8, worlds=12, changed=0, seed=0, foes=None, other=None, back=false))]
    #[allow(clippy::too_many_arguments, clippy::type_complexity)]
    fn tracks(&self, py: Python<'_>, decks: Vec<Vec<String>>, known: Vec<Vec<String>>, n: u64, plans: usize, worlds: usize, changed: usize, seed: u64, foes: Option<Vec<Vec<String>>>, other: Option<PyRef<'_, Brain>>, back: bool) -> PyResult<Vec<(usize, i64, Vec<(i32, f64, f64)>)>> {
        let index = |v: Vec<Vec<String>>| v.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>();
        let (pool, known, field) = (index(decks)?, index(known)?, index(foes.unwrap_or_default())?);
        if pool.is_empty() || plans == 0 || worlds == 0 || changed > 12 {
            return Err(PyValueError::new_err("réglages invalides"));
        }
        let b = crate::search::Budget { plans, worlds, rollouts: 1, temp: 1.3, beam: 6, wide: 0, reply: 0, finals: 0, depth: 0 };
        let nets = [&self.net, other.as_ref().map_or(&self.net, |x| &x.net)];
        Ok(py.detach(|| (0..n).into_par_iter().map(|i| {
            let mut r = Rng(seed ^ (if back { i / 2 } else { i }).wrapping_mul(0xD1342543DE82EF95));
            let me = (i % 2) as usize;
            let mut d = [pool[r.below(pool.len())].clone(), pool[r.below(pool.len())].clone()];
            if !field.is_empty() {
                d[1 - me] = field[r.below(field.len())].clone()
            }
            for (q, x) in d.iter_mut().enumerate() {
                for _ in 0..if !field.is_empty() && q == me { 0 } else { changed } {
                    let k = r.below(12);
                    let c = r.choice(&crate::cards::POOL);
                    if !x.contains(&c) { x[k] = c }
                }
            }
            let mut g = Game::new([&d[0], &d[1]], r.next(), None).unwrap();
            if back { r = Rng(r.next() ^ i.wrapping_mul(0x9E3779B97F4A7C15)) }
            let mut t = vec![];
            while !g.done {
                let v: Vec<_> = (0..2).map(|p| crate::search::think(nets[(p != me) as usize], &g, p, b, Some(&known[..]), r.next()).plans[0].clone()).collect();
                t.push((g.last_turn() - g.turn, v[0].1, v[1].1));
                for p in 0..2 { for &a in &v[p].0 { g.act(p, a) } }
            }
            (me, g.winner.map_or(-1, |w| w as i64), t)
        }).collect()))
    }
    /// Leçons tirées de la réflexion : n parties de l'IA contre elle-même, une ligne par décision du plan joué. En plus de
    /// l'observation : `pi` = part de chaque action parmi les plans retenus par la réflexion (note / tau), `note` = ce qu'elle
    /// en attend, `result` = l'issue de la partie pour ce joueur, `game` = le numéro de la partie. Le plan joué est tiré selon ces parts.
    #[pyo3(signature = (decks, known, n, plans=8, worlds=8, tau=0.1, random_decks=0.2, mutate_decks=0.4, seed=0))]
    #[allow(clippy::too_many_arguments)]
    fn lessons<'py>(&self, py: Python<'py>, decks: Vec<Vec<String>>, known: Vec<Vec<String>>, n: u64, plans: usize, worlds: usize, tau: f64, random_decks: f64, mutate_decks: f64, seed: u64) -> PyResult<Bound<'py, PyDict>> {
        let pool = decks.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        let known = known.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        if pool.is_empty() || plans == 0 || worlds == 0 || tau <= 0.0 {
            return Err(PyValueError::new_err("réglages invalides"));
        }
        let b = crate::search::Budget { plans, worlds, rollouts: 1, temp: 1.3, beam: 6, wide: 0, reply: 0, finals: 0, depth: 0 };
        let how = Shuffle { random: random_decks, mutate: mutate_decks };
        type Row = (Game, usize, [f32; N_ACTIONS], f32);
        let rows: Vec<(Row, f32, i32)> = py.detach(|| (0..n).into_par_iter().flat_map_iter(|i| {
            let mut r = Rng(seed ^ i.wrapping_mul(0xD1342543DE82EF95));
            let d = [draw_deck(&pool, how, &mut r).0, draw_deck(&pool, how, &mut r).0];
            let mut g = Game::new([&d[0], &d[1]], r.next(), None).unwrap();
            let mut rows: Vec<Row> = vec![];
            while !g.done {
                let first = r.below(2);
                let mut turn = [vec![], vec![]];
                for p in [first, 1 - first] {
                    let t = crate::search::think(&self.net, &g, p, b, Some(&known[..]), r.next()).plans;
                    let mut w: Vec<f64> = t.iter().map(|x| ((x.1 - t[0].1) / tau).exp()).collect();
                    let all: f64 = w.iter().sum();
                    w.iter_mut().for_each(|x| *x /= all);
                    let note = t.iter().zip(&w).map(|(x, w)| x.1 * w).sum::<f64>() as f32;
                    let mut u = r.random();
                    let k = w.iter().position(|w| { u -= w; u < 0.0 }).unwrap_or(0);
                    let plan = &t[k].0;
                    let mut x = g.clone();
                    for (j, &a) in plan.iter().enumerate() {
                        let mut pi = [0f32; N_ACTIONS];
                        for (y, w) in t.iter().zip(&w).filter(|(y, _)| y.0.len() > j && y.0[..j] == plan[..j]) {
                            pi[y.0[j]] += *w as f32
                        }
                        let s: f32 = pi.iter().sum();
                        pi.iter_mut().for_each(|x| *x /= s);
                        if x.legal(p, false).iter().filter(|&&m| m).count() > 1 {
                            rows.push((x.clone(), p, pi, note))
                        }
                        if j + 1 < plan.len() { x.act(p, a) }
                    }
                    turn[p] = plan.clone()
                }
                for p in 0..2 { for &a in &turn[p] { g.act(p, a) } }
            }
            let won = g.winner;
            rows.into_iter().map(move |x| { let z = won.map_or(0.0, |w| if w == x.1 { 1.0 } else { -1.0 }); (x, z, i as i32) })
        }).collect());
        let mut buf = Buf::new(rows.len());
        let depth = self.net.depth();
        buf.look = vec![0.0; rows.len() * N_ACTIONS * N_LOOK];
        let mut see = std::mem::take(&mut buf.look);
        let mut out = buf.rows();
        py.detach(|| rows.par_iter().zip(out.par_iter_mut()).zip(see.par_chunks_mut(N_ACTIONS * N_LOOK)).for_each(|((x, o), l)| {
            let mut g = x.0 .0.clone();
            observe(&mut g, x.0 .1, false, o);
            look(&g, x.0 .1, depth, l)
        }));
        drop(out);
        buf.look = see;
        let d = buf.dict(py)?;
        let pi: Vec<f32> = rows.iter().flat_map(|x| x.0 .2).collect();
        d.set_item("pi", PyArray1::from_vec(py, pi).reshape([rows.len(), N_ACTIONS])?)?;
        d.set_item("note", PyArray1::from_vec(py, rows.iter().map(|x| x.0 .3).collect()))?;
        d.set_item("result", PyArray1::from_vec(py, rows.iter().map(|x| x.1).collect()))?;
        d.set_item("game", PyArray1::from_vec(py, rows.iter().map(|x| x.2).collect()))?;
        Ok(d)
    }
    /// Parties contre un bot : 1 gagnée, 0 perdue, 0,5 nulle, une par partie.
    /// known vide : l'IA connaît la liste adverse ; sinon elle devine à partir de ces decks.
    /// foes : decks du bot (par défaut, les mêmes que ceux de l'IA).
    /// changed : nombre de cartes du deck adverse remplacées au hasard (même coût à 1 près), pour qu'il soit inconnu.
    #[pyo3(signature = (decks, known, n, plans=16, worlds=16, rollouts=1, beam=6, changed=0, seed=0, bot="greedy", foes=None))]
    #[allow(clippy::too_many_arguments)]
    fn versus(&self, py: Python<'_>, decks: Vec<Vec<String>>, known: Vec<Vec<String>>, n: u64, plans: usize, worlds: usize, rollouts: usize, beam: usize, changed: usize, seed: u64, bot: &str, foes: Option<Vec<Vec<String>>>) -> PyResult<Vec<f32>> {
        let bot = Opponent::parse(bot).filter(|&o| o != Opponent::SelfPlay).ok_or_else(|| PyValueError::new_err("bot inconnu"))?;
        let pool = decks.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        let field = foes.map(|f| f.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()).transpose()?.filter(|f| !f.is_empty());
        let known = known.iter().map(|d| deck_index(d)).collect::<PyResult<Vec<_>>>()?;
        if pool.is_empty() || plans == 0 || worlds == 0 || changed > 12 {
            return Err(PyValueError::new_err("réglages invalides"));
        }
        let b = crate::search::Budget { plans, worlds, rollouts, temp: 1.3, beam, wide: 0, reply: 0, finals: 0, depth: 0 };
        Ok(py.detach(|| (0..n).into_par_iter().map(|i| {
            let mut r = Rng(seed ^ i.wrapping_mul(0xD1342543DE82EF95));
            let me = (i % 2) as usize;
            let mut d = [pool[r.below(pool.len())].clone(), pool[r.below(pool.len())].clone()];
            if let Some(f) = &field {
                d[1 - me] = f[r.below(f.len())].clone()
            }
            let foe = &mut d[1 - me];
            r.shuffle(foe);
            for k in 0..changed {
                let cost = DEFS[foe[k] as usize].cost;
                // même coût à 1 près, ou le plus proche possible (Death est la seule carte à 8)
                let near = (1..).map(|gap| crate::cards::POOL.iter().copied()
                    .filter(|&c| (DEFS[c as usize].cost - cost).abs() <= gap && !foe.contains(&c)).collect::<Vec<u16>>())
                    .find(|v| !v.is_empty()).unwrap();
                foe[k] = r.choice(&near)
            }
            let mut g = Game::new([&d[0], &d[1]], r.next(), None).unwrap();
            let (mut mine, mut theirs) = (Rng(r.next()), Rng(r.next()));
            while !g.done {
                let t = crate::search::think(&self.net, &g, me, b, (!known.is_empty()).then_some(&known[..]), mine.next());
                for &a in &t.plans[0].0 { g.act(me, a) }
                bot.turn(&mut g, 1 - me, &mut theirs)
            }
            match g.winner { Some(w) if w == me => 1.0, Some(_) => 0.0, None => 0.5 }
        }).collect()))
    }
}

/// Parties entre deux bots (random, greedy, planner, finisher), en parallèle : [victoires j0, j1, nuls].
#[pyfunction]
#[pyo3(signature = (deck0, deck1, agent0, agent1, n, seed=0))]
fn play_many(py: Python<'_>, deck0: Vec<String>, deck1: Vec<String>, agent0: &str, agent1: &str, n: u64, seed: u64) -> PyResult<[u64; 3]> {
    let (d0, d1) = (deck_index(&deck0)?, deck_index(&deck1)?);
    Game::new([&d0, &d1], 0, None).map_err(PyValueError::new_err)?;
    let bot = |s: &str| Opponent::parse(s).filter(|&o| o != Opponent::SelfPlay).ok_or_else(|| PyValueError::new_err("bot inconnu"));
    let bots = [bot(agent0)?, bot(agent1)?];
    Ok(py.detach(|| {
        (0..n).into_par_iter().map(|i| {
            let mut r = Rng(seed ^ i.wrapping_mul(0xD1342543DE82EF95));
            let mut g = Game::new([&d0, &d1], r.next(), None).unwrap();
            let mut rng = [Rng(r.next()), Rng(r.next())];
            while !g.done {
                let p = g.passed[0] as usize;
                bots[p].turn(&mut g, p, &mut rng[p])
            }
            let mut o = [0u64; 3];
            o[g.winner.unwrap_or(2)] = 1;
            o
        }).reduce(|| [0; 3], |a, b| [a[0] + b[0], a[1] + b[1], a[2] + b[2]])
    }))
}

#[pymodule]
fn _core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<PyGame>()?;
    m.add_class::<VecEnv>()?;
    m.add_class::<Games>()?;
    m.add_class::<Brain>()?;
    m.add_function(wrap_pyfunction!(play_many, m)?)?;
    m.add("CARD_KEYS", DEFS.iter().map(|d| d.key).collect::<Vec<_>>())?;
    m.add("LOC_KEYS", LOCS.iter().map(|x| x.0).collect::<Vec<_>>())?;
    m.add("DRAFT_LOCS", LOCS.iter().filter(|x| x.1 > 0).map(|x| x.0).collect::<Vec<_>>())?;
    m.add("LOC_ODDS", LOCS.iter().map(|x| x.1 as usize).collect::<Vec<_>>())?;
    m.add("N_ACTIONS", N_ACTIONS)?;
    m.add("N_CARDS_OBS", N_CARDS)?;
    m.add("N_FEATS", N_FEATS)?;
    m.add("N_LOC_FEATS", N_LOC_FEATS)?;
    m.add("N_GLOB", N_GLOB)?;
    m.add("N_LOOK", N_LOOK)?;
    Ok(())
}
