//! Le réseau de python/snapsim/model.py, en Rust, pour réfléchir sans PyTorch (page web, lots de parties).
//! Les poids sont stockés par colonne : y += x[j] * colonne j, ce que le compilateur vectorise bien.
use crate::engine::{Game, ACTIVATE0, END_TURN, MOVE0, N_ACTIONS, RETREAT, SNAP};
use crate::env::*;
use crate::look::{look, BLOCK, N_LOOK};

struct Lin {
    i: usize,
    o: usize,
    w: Vec<f32>,
    b: Vec<f32>,
}
impl Lin {
    /// y += W[:, at..at+len(x)] x
    #[inline]
    fn add(&self, x: &[f32], at: usize, y: &mut [f32]) {
        for (j, &v) in x.iter().enumerate() {
            if v != 0.0 {
                let col = &self.w[(at + j) * self.o..(at + j + 1) * self.o];
                for (a, &c) in y.iter_mut().zip(col) {
                    *a += v * c
                }
            }
        }
    }
    fn run(&self, x: &[f32]) -> Vec<f32> {
        let mut y = self.b.clone();
        self.add(x, 0, &mut y);
        y
    }
}
fn relu(v: &mut [f32]) {
    for x in v {
        *x = x.max(0.0)
    }
}

pub struct Net {
    d: usize,
    card: Vec<f32>,
    text: Vec<f32>,
    loc: Vec<f32>,
    zone: Vec<f32>,
    feat: Lin,
    card_mlp: [Lin; 2],
    loc_mlp: [Lin; 2],
    trunk: [Lin; 2],
    q: [Lin; 3],
    pair: [Lin; 2],
    mv: [Lin; 2],
    act: [Lin; 2],
    misc: Lin,
    value: [Lin; 2],
    /// Aperçu des coups, si le modèle en a un.
    look: Option<Look>,
    /// Snap et fuite, si le modèle a appris à miser. Sa valeur est alors en cubes (±1 = 8 cubes).
    bet: Option<[Lin; 2]>,
}
struct Look {
    depth: u8,
    h: [Lin; 2],
    a: [Lin; 2],
    q: Lin,
}

fn half(b: [u8; 2]) -> f32 {
    let h = u16::from_le_bytes(b) as u32;
    let (s, e, m) = (h >> 15 << 31, h >> 10 & 31, h & 1023);
    if e == 0 {
        return f32::from_bits(s | 0x3f80_0000) * m as f32 / 16_777_216.0;
    }
    f32::from_bits(s | (e + 112) << 23 | m << 13)
}

impl Net {
    /// Format écrit par snapsim.model.export : 4 entiers u32 (d + 65536 x aperçu + 2^24 si mise, h, cartes, lieux), puis les poids en demi-précision.
    pub fn parse(bytes: &[u8]) -> Option<Net> {
        let int = |i: usize| Some(u32::from_le_bytes(bytes.get(i * 4..i * 4 + 4)?.try_into().ok()?) as usize);
        let (d, h, nc, nl) = (int(0)?, int(1)?, int(2)?, int(3)?);
        let (d, depth, cubes) = (d & 0xffff, d >> 16 & 0xff, d >> 24 > 0);
        let mut it = bytes[16..].chunks_exact(2).map(|b| half([b[0], b[1]]));
        let mut take = |n: usize| -> Option<Vec<f32>> {
            let v: Vec<f32> = it.by_ref().take(n).collect();
            (v.len() == n).then_some(v)
        };
        let (card, text, loc, zone) = (take(nc * d)?, take(nc * d)?, take(nl * d)?, take(3 * d)?);
        let mut lin = |i: usize, o: usize| -> Option<Lin> {
            let w = take(i * o)?; // déjà transposé à l'export
            Some(Lin { i, o, w, b: take(o)? })
        };
        let feat = lin(N_FEATS, d)?;
        let card_mlp = [lin(d, d)?, lin(d, d)?];
        let loc_mlp = [lin(3 * d + N_LOC_FEATS + 3, 2 * d)?, lin(2 * d, d)?];
        let trunk = [lin(6 * d + N_GLOB, h)?, lin(h, h)?];
        let q = [lin(h, d)?, lin(h, d)?, lin(h, d)?];
        let pair = [lin(3 * d, d)?, lin(d, 1)?];
        let mv = [lin(3 * d, d)?, lin(d, 1)?];
        let act = [lin(2 * d, d)?, lin(d, 1)?];
        let misc = lin(h, 3)?;
        let value = [lin(h, h / 2)?, lin(h / 2, 1)?];
        let look = if depth > 0 {
            let k = depth * BLOCK;
            Some(Look { depth: depth as u8, h: [lin(2 * k, 64)?, lin(64, h)?], a: [lin(2 * k + d, d)?, lin(d, 1)?], q: lin(h, d)? })
        } else {
            None
        };
        let bet = if cubes { Some([lin(h + 1, 64)?, lin(64, 2)?]) } else { None };
        Some(Net { d, card, text, loc, zone, feat, card_mlp, loc_mlp, trunk, q, pair, mv, act, misc, value, look, bet })
    }
    /// 0 : pas d'aperçu, 1 : aperçu, 2 : aperçu et plan.
    pub fn depth(&self) -> u8 {
        self.look.as_ref().map_or(0, |k| k.depth)
    }
    pub fn bets(&self) -> bool {
        self.bet.is_some()
    }
    /// Chances que le modèle snappe, et qu'il fuie, au début du tour de p.
    pub fn stake(&self, g: &mut Game, p: usize) -> (f64, f64) {
        let (lg, _) = self.run(g, p, true, true, true);
        let top = lg.iter().copied().fold(f32::NEG_INFINITY, f32::max);
        let w = |x: f32| ((x - top) as f64).exp();
        let all: f64 = lg.iter().map(|&x| w(x)).sum();
        (w(lg[SNAP]) / all, w(lg[RETREAT]) / all)
    }

    /// Notes des actions (illégales : -inf) et valeur entre -1 et 1. Calcule seulement ce qui est demandé.
    pub fn eval(&self, g: &mut Game, p: usize, policy: bool, value: bool) -> ([f32; N_ACTIONS], f32) {
        self.run(g, p, policy, value, false)
    }
    fn run(&self, g: &mut Game, p: usize, policy: bool, value: bool, snap: bool) -> ([f32; N_ACTIONS], f32) {
        let d = self.d;
        let (mut ids, mut tids, mut f) = ([0i32; N_CARDS], [0i32; N_CARDS], [0f32; N_CARDS * N_FEATS]);
        let (mut lids, mut lf, mut gl, mut mask) = ([0i32; 3], [0f32; 3 * N_LOC_FEATS], [0f32; N_GLOB], [false; N_ACTIONS]);
        observe(g, p, snap, &mut ObsOut {
            card_ids: &mut ids, text_ids: &mut tids, card_feats: &mut f, loc_ids: &mut lids, loc_feats: &mut lf,
            glob: &mut gl, mask: &mut mask,
        });
        let emb = |t: &[f32], i: i32| -> std::ops::Range<usize> { debug_assert!(!t.is_empty()); i as usize * d..(i as usize + 1) * d };
        let mut x = vec![0f32; 31 * d];
        for i in (0..31).filter(|&i| ids[i] > 0) {
            let z = if i < 7 { 0 } else if i < 19 { 1 } else { 2 };
            let mut v: Vec<f32> = self.feat.b.clone();
            self.feat.add(&f[i * N_FEATS..(i + 1) * N_FEATS], 0, &mut v);
            let (a, b, c) = (&self.card[emb(&self.card, ids[i])], &self.text[emb(&self.text, tids[i])], &self.zone[z * d..(z + 1) * d]);
            for k in 0..d {
                v[k] += a[k] + b[k] + c[k]
            }
            let mut y = self.card_mlp[0].run(&v);
            relu(&mut y);
            let y = self.card_mlp[1].run(&y);
            for k in 0..d {
                x[i * d + k] = v[k] + y[k]
            }
        }
        let row = |i: usize| &x[i * d..(i + 1) * d];
        let sum = |r: std::ops::Range<usize>, s: f32| {
            let mut v = vec![0f32; d];
            for i in r {
                for (a, b) in v.iter_mut().zip(row(i)) {
                    *a += b * s
                }
            }
            v
        };
        let bag = |r: std::ops::Range<usize>| {
            let mut v = vec![0f32; d];
            // les emplacements vides comptent aussi : depuis v4, le modèle leur donne une valeur
            for i in r {
                for (a, b) in v.iter_mut().zip(&self.card[emb(&self.card, ids[i])]) {
                    *a += b * 0.2
                }
            }
            v
        };
        let mut l = Vec::with_capacity(3 * d);
        for s in 0..3 {
            let mut v = self.loc[emb(&self.loc, lids[s])].to_vec();
            v.extend(sum(7 + s * 4..11 + s * 4, 0.5));
            v.extend(sum(19 + s * 4..23 + s * 4, 0.5));
            v.extend(&lf[s * N_LOC_FEATS..(s + 1) * N_LOC_FEATS]);
            v.extend((0..3).map(|k| (k == s) as u8 as f32));
            let mut y = self.loc_mlp[0].run(&v);
            relu(&mut y);
            l.extend(self.loc_mlp[1].run(&y))
        }
        let mut h = l.clone();
        h.extend(sum(0..7, 0.3));
        h.extend(bag(31..51));
        h.extend(bag(51..N_CARDS));
        h.extend(gl);
        debug_assert_eq!(h.len(), self.trunk[0].i);
        let mut h = self.trunk[0].run(&h);
        relu(&mut h);
        let mut h = self.trunk[1].run(&h);
        relu(&mut h);
        let mut see = vec![];
        if let Some(k) = &self.look {
            see = vec![0f32; N_ACTIONS * N_LOOK];
            look(g, p, k.depth, &mut see);
            let n = k.depth as usize * BLOCK;
            let line = |a: usize| &see[a * N_LOOK..a * N_LOOK + n];
            let mut top = (f32::NEG_INFINITY, 0); // le coup qui promet le plus
            for a in (0..N_ACTIONS).filter(|&a| mask[a]) {
                if line(a)[n - 1] > top.0 {
                    top = (line(a)[n - 1], a)
                }
            }
            let mut y = k.h[0].b.clone();
            k.h[0].add(line(END_TURN), 0, &mut y);
            k.h[0].add(line(top.1), n, &mut y);
            relu(&mut y);
            k.h[1].add(&y, 0, &mut h);
            for (a, b) in h.iter_mut().zip(&k.h[1].b) {
                *a += b
            }
        }

        let v = if value {
            let mut y = self.value[0].run(&h);
            relu(&mut y);
            self.value[1].run(&y)[0]
        } else {
            0.0
        };
        let mut lg = [f32::NEG_INFINITY; N_ACTIONS];
        if policy {
            let m = self.misc.run(&h);
            for k in 0..3 {
                if mask[END_TURN + k] {
                    lg[END_TURN + k] = m[k]
                }
            }
            // couche d'entrée découpée : la part commune n'est calculée qu'une fois
            let score = |net: &[Lin; 2], base: &[f32], parts: &[(&[f32], usize)]| {
                let mut y = base.to_vec();
                for (x, at) in parts {
                    net[0].add(x, *at, &mut y)
                }
                relu(&mut y);
                net[1].run(&y)[0]
            };
            let base = |net: &[Lin; 2], q: &Lin, at: usize| {
                let mut y = net[0].b.clone();
                net[0].add(&q.run(&h), at, &mut y);
                y
            };
            if mask[..21].contains(&true) {
                let b = base(&self.pair, &self.q[0], 2 * d);
                for a in (0..21).filter(|&a| mask[a]) {
                    let s = a % 3;
                    lg[a] = score(&self.pair, &b, &[(row(a / 3), 0), (&l[s * d..(s + 1) * d], d)])
                }
            }
            if mask[MOVE0..ACTIVATE0].contains(&true) {
                let b = base(&self.mv, &self.q[1], 2 * d);
                for a in (MOVE0..ACTIVATE0).filter(|&a| mask[a]) {
                    let (i, s) = ((a - MOVE0) / 3, (a - MOVE0) % 3);
                    lg[a] = score(&self.mv, &b, &[(row(7 + i), 0), (&l[s * d..(s + 1) * d], d)])
                }
            }
            if mask[ACTIVATE0..].contains(&true) {
                let b = base(&self.act, &self.q[2], d);
                for a in (ACTIVATE0..N_ACTIONS).filter(|&a| mask[a]) {
                    lg[a] = score(&self.act, &b, &[(row(7 + a - ACTIVATE0), 0)])
                }
            }
            if let Some(k) = &self.look {
                let n = k.depth as usize * BLOCK;
                let (b, end) = (base(&k.a, &k.q, 2 * n), &see[END_TURN * N_LOOK..END_TURN * N_LOOK + n]);
                for a in (0..N_ACTIONS).filter(|&a| mask[a]) {
                    let s = &see[a * N_LOOK..a * N_LOOK + n];
                    let gain: Vec<f32> = s.iter().zip(end).map(|(x, y)| x - y).collect();
                    lg[a] += score(&k.a, &b, &[(s, 0), (&gain, n)])
                }
            }
        }
        if let (Some(k), true) = (&self.bet, snap) {
            (lg[SNAP], lg[RETREAT]) = (f32::NEG_INFINITY, f32::NEG_INFINITY);
            let top = lg.iter().copied().fold(f32::NEG_INFINITY, f32::max);
            let rest = top + lg.iter().map(|&x| (x - top).exp()).sum::<f32>().ln();
            h.push(v);
            let mut y = k[0].run(&h);
            relu(&mut y);
            let y = k[1].run(&y);
            for i in 0..2 {
                if mask[SNAP + i] {
                    lg[SNAP + i] = rest + y[i]
                }
            }
        }
        let v = if self.bet.is_some() { v / 4.0 } else { v };
        (lg, v.clamp(-1.0, 1.0))
    }
}
