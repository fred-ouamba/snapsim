//! Lieux. Pour en ajouter un : une ligne à la fin de `locs!`, puis un bras dans la ou les fonctions concernées.
use crate::cards::{k, rule};
use crate::engine::{Card, Game, Id};
use crate::util::List;
use std::sync::LazyLock;

macro_rules! locs {
    ($($id:ident $key:literal $draft:literal),* $(,)?) => {
        #[allow(non_camel_case_types, clippy::upper_case_acronyms)]
        #[repr(u8)]
        enum Idx { _NONE, $($id),* }
        $(pub const $id: u8 = Idx::$id as u8;)*
        /// (clé, peut être tiré en début de partie). L'index 0 = pas encore révélé.
        pub static LOCS: &[(&str, bool)] = &[("", false), $(($key, $draft)),*];
    };
}
locs! {
    RUINS "ruins" true, XANDAR "xandar" true, NIDAVELLIR "nidavellir" true, NEGATIVE_ZONE "negative_zone" true,
    CENTRAL_PARK "central_park" true, DEATHS_DOMAIN "deaths_domain" true, ALTAR "altar" true, ELYSIUM "elysium" true,
    DREAM "dream" true, CITADEL "citadel" true, BIG_HOUSE "big_house" true, NOVA_ROMA "nova_roma" true,
    OLYMPIA "olympia" true, PEGASUS "pegasus" true, KAMAR_TAJ "kamar_taj" true, KNOWHERE "knowhere" true,
    WAKANDA "wakanda" true, ISLE_OF_SILENCE "isle_of_silence" true, ATLANTIS "atlantis" true, NECROSHA "necrosha" true,
    SEWER "sewer" true, LAKE_HELLAS "lake_hellas" true, WASHINGTON "washington" true,
    MONSTER_METROPOLIS "monster_metropolis" true, MOJOWORLD "mojoworld" true, BAXTER "baxter" true,
    BAR_NO_NAME "bar_no_name" true, MUIR_ISLAND "muir_island" true, JOTUNHEIM "jotunheim" true,
    STARK_TOWER "stark_tower" true, MURDERWORLD "murderworld" true, ASGARD "asgard" true, HALA "hala" true,
    WARRIOR_FALLS "warrior_falls" true, RICKETY_BRIDGE "rickety_bridge" true, OSCORP "oscorp" true,
    BIFROST "bifrost" true, GAMMA_LAB "gamma_lab" true, TVA "tva" true, LIMBO "limbo" true,
    FLOODING "flooding" false, FLOODED "flooded" false, SANCTUM "sanctum" true, CRIMSON_COSMOS "crimson_cosmos" true,
    HELLFIRE "hellfire" true, PLUNDER "plunder" true, VAULT "vault" true, KYLN "kyln" true, SANDBAR "sandbar" true,
    NEW_YORK "new_york" true, KUN_LUN "kun_lun" true, FISK_TOWER "fisk_tower" true, SHURI_LAB "shuri_lab" true,
    DANGER_ROOM "danger_room" true, LUKES_BAR "lukes_bar" true, CLONING_VATS "cloning_vats" true,
    QUANTUM_REALM "quantum_realm" true, BAR_SINISTER "bar_sinister" true, MONSTER_ISLAND "monster_island" true,
    SHADOWLAND "shadowland" true, SOKOVIA "sokovia" true, HELLS_KITCHEN "hells_kitchen" true,
    CAMP_LEHIGH "camp_lehigh" true, HUB "hub" true, EMBASSY "embassy" true, SUBTERRANEA "subterranea" true,
    TINKERER "tinkerer" true, SUPERFLOW "superflow" true, TITAN "titan" true, DESTROYED "destroyed" false,
}
pub static DRAFT: LazyLock<Vec<u8>> = LazyLock::new(|| (1..LOCS.len() as u8).filter(|&i| LOCS[i as usize].1).collect());

pub fn rules(l: u8) -> u64 {
    match l {
        KAMAR_TAJ => rule::REPEAT_REVEAL,
        KNOWHERE => rule::NO_REVEAL,
        WAKANDA => rule::PROTECT,
        BAR_NO_NAME => rule::INVERTED,
        _ => 0,
    }
}
/// Multiplicateur des Continu (0 = désactivés).
pub fn ongoing_mult(l: u8) -> i64 {
    match l {
        CITADEL => 2,
        ISLE_OF_SILENCE => 0,
        _ => 1,
    }
}

impl Game {
    pub fn loc_cost_mod(&self, key: u8, x: &Card) -> i64 {
        match key {
            ELYSIUM => -1,
            DREAM => (self.turn == 5) as i64,
            TITAN => -((x.base == 6) as i64),
            SANDBAR => (x.created && x.cost() < 6) as i64,
            _ => 0,
        }
    }
    pub fn loc_can_play(&self, key: u8, cost: i64) -> bool {
        match key {
            BIG_HOUSE => cost < 4,
            FLOODED | SANCTUM | DESTROYED => false,
            CRIMSON_COSMOS => cost > 3,
            HELLFIRE => cost != 1,
            PLUNDER => cost == 6,
            VAULT => self.turn != 6,
            KYLN => self.turn <= 4,
            _ => true,
        }
    }

    fn acc_all(&mut self, l: usize, v: i64, cond: fn(&Card) -> bool) {
        for &c in self.here(l).iter() {
            if cond(self.c(c)) {
                self.acc(c, v)
            }
        }
    }
    pub fn loc_ongoing(&mut self, l: usize) {
        match self.locs[l] {
            XANDAR => self.acc_all(l, 1, |_| true),
            NIDAVELLIR => self.acc_all(l, 5, |_| true),
            NEGATIVE_ZONE => self.acc_all(l, -3, |_| true),
            NECROSHA => self.acc_all(l, -2, |_| true),
            SEWER => self.acc_all(l, -1, |_| true),
            LAKE_HELLAS => self.acc_all(l, 2, |x| x.base == 1),
            WASHINGTON => self.acc_all(l, 3, Card::vanilla),
            ATLANTIS => {
                for p in 0..2 {
                    if let [c] = self.revealed(l, p)[..] {
                        self.acc(c, 5)
                    }
                }
            }
            MOJOWORLD => {
                let (a, b) = (self.revealed(l, 0).len(), self.revealed(l, 1).len());
                if a != b {
                    self.side[l][(a < b) as usize] += 100
                }
            }
            _ => {}
        }
    }
    pub fn loc_ongoing_late(&mut self, l: usize) {
        match self.locs[l] {
            MONSTER_METROPOLIS => {
                let r = self.here(l);
                if let Some(top) = r.iter().map(|&c| self.c(c).perm + self.c(c).add).max() {
                    let best: List<8> = r.iter().copied().filter(|&c| self.c(c).perm + self.c(c).add == top).collect();
                    for &c in best.iter() {
                        self.acc(c, 3)
                    }
                }
            }
            BAXTER => {
                let d = self.raw_total(l, 0) - self.raw_total(l, 1);
                if d != 0 {
                    for x in 0..3 {
                        if x != l {
                            self.side[x][(d < 0) as usize] += 4
                        }
                    }
                }
            }
            _ => {}
        }
    }

    pub fn loc_open(&mut self, l: usize) {
        match self.locs[l] {
            PEGASUS => self.energy = self.energy.map(|e| e + 5),
            TINKERER => self.energy = self.energy.map(|e| e + 1),
            key => {
                for p in 0..2 {
                    self.loc_open_for(key, l, p)
                }
            }
        }
    }
    fn loc_open_for(&mut self, key: u8, l: usize, p: usize) {
        match key {
            CENTRAL_PARK => {
                for x in 0..3 {
                    self.spawn(k::SQUIRREL, p, x, None)
                }
            }
            NOVA_ROMA => self.draw(p),
            OLYMPIA => {
                self.draw(p);
                self.draw(p)
            }
            MONSTER_ISLAND => self.spawn(k::MONSTER, p, l, None),
            SHADOWLAND => self.spawn(k::NINJA, p, l, None),
            SOKOVIA => {
                let h = self.hand[p];
                if !h.is_empty() {
                    let c = self.rng.choice(&h);
                    self.discard(p, &[c])
                }
            }
            HELLS_KITCHEN => {
                let pool: Vec<Id> = self.deck[p].iter().copied().filter(|&c| self.c(c).base == 1).collect();
                if !pool.is_empty() && self.can_draw(p) {
                    let c = self.rng.choice(&pool);
                    self.deck[p].retain(|&x| x != c);
                    self.hand[p].push(c);
                    self.drawn(c);
                    self.dirty = true
                }
            }
            CAMP_LEHIGH => {
                let d = self.random_card(Some(3));
                self.create_in_hand(d, p)
            }
            HUB => {
                let d = self.random_card(None);
                self.create_in_hand(d, p)
            }
            EMBASSY => {
                for i in 0..self.hand[p].len() {
                    self.gain(self.hand[p][i], 2)
                }
            }
            SUBTERRANEA => self.shuffle_in(k::ROCK, p, 4),
            _ => {}
        }
    }
    pub fn loc_start_turn(&mut self, l: usize) {
        if self.locs[l] == SUPERFLOW {
            for p in 0..2 {
                self.energy[p] += self.board[l][p].is_empty() as i64
            }
        }
    }

    pub fn loc_after_play(&mut self, l: usize, c: Id) {
        let x = *self.c(c);
        match self.locs[l] {
            DEATHS_DOMAIN => {
                self.destroy(&[c]);
            }
            ALTAR => {
                if !self.destroy(&[c]).is_empty() {
                    self.next_energy[self.c(c).p()] += 2
                }
            }
            DANGER_ROOM => {
                if self.rng.random() < 0.25 {
                    self.destroy(&[c]);
                }
            }
            SHURI_LAB => self.double(c),
            LUKES_BAR => {
                self.remove(c);
                self.to_hand(c)
            }
            CLONING_VATS => self.create_in_hand(x.d, x.p()),
            QUANTUM_REALM => {
                if !self.c(c).skill() {
                    self.set_root(c, 2)
                }
                self.dirty = true
            }
            BAR_SINISTER => {
                while self.can_add(l, x.p()) {
                    let y = self.copy_card(c, x.p());
                    self.place(y, l);
                }
            }
            _ => {}
        }
    }
    pub fn loc_arrival(&mut self, l: usize, c: Id) {
        match self.locs[l] {
            KUN_LUN => self.buff(c, 2),
            FISK_TOWER => self.buff(c, -4),
            _ => {}
        }
    }

    fn buff_all(&mut self, l: usize, v: i64) {
        for &c in self.here(l).iter() {
            self.buff(c, v)
        }
    }
    /// Snowguard Bear : l'effet du lieu, comme si c'était le bon tour.
    pub fn loc_force(&mut self, l: usize) {
        let turn = match self.locs[l] {
            FLOODING => return,
            STARK_TOWER => 5,
            MURDERWORLD | OSCORP | GAMMA_LAB => 3,
            ASGARD | HALA | BIFROST => 4,
            _ => self.turn,
        };
        self.loc_open(l);
        self.loc_end_turn(l, turn)
    }
    pub fn loc_end_turn(&mut self, l: usize, turn: i32) {
        match (self.locs[l], turn) {
            (MUIR_ISLAND, _) => self.buff_all(l, 1),
            (JOTUNHEIM, _) => self.buff_all(l, -1),
            (STARK_TOWER, 5) => self.buff_all(l, 2),
            (MURDERWORLD, 3) => {
                self.destroy(&self.here(l));
            }
            (ASGARD, 4) => {
                let m = self.margin(l, 0);
                if m != 0 {
                    self.draw((m < 0) as usize);
                    self.draw((m < 0) as usize)
                }
            }
            (HALA, 4) => {
                let m = self.margin(l, 0);
                if m != 0 {
                    self.destroy(&self.revealed(l, (m > 0) as usize));
                }
            }
            (WARRIOR_FALLS, _) => {
                let r = self.here(l);
                let pw: Vec<i64> = r.iter().map(|&c| self.power(c)).collect();
                // toutes à égalité : personne ne perd
                if let Some(&low) = pw.iter().min().filter(|&low| pw.iter().any(|v| v != low)) {
                    let t: List<8> = r.iter().zip(&pw).filter(|x| *x.1 == low).map(|x| *x.0).collect();
                    self.destroy(&t);
                }
            }
            (RICKETY_BRIDGE, _) => {
                let r = self.here(l);
                if r.len() > 1 {
                    self.destroy(&r);
                }
            }
            (OSCORP, 3) => {
                self.board[l].swap(0, 1);
                for p in 0..2 {
                    for &c in self.board[l][p].clone().iter() {
                        self.m(c).owner = p as u8
                    }
                }
                self.dirty = true
            }
            (BIFROST, 4) => {
                for x in [1, 0] {
                    for &c in self.here(x).iter() {
                        self.move_to(c, x + 1);
                    }
                }
            }
            (GAMMA_LAB, 3) => {
                for p in 0..2 {
                    let r = self.revealed(l, p);
                    for &c in r.iter() {
                        self.remove(c)
                    }
                    for _ in 0..r.len() {
                        self.spawn(k::HULK, p, l, None)
                    }
                }
            }
            (FLOODING, t) if t > self.loc_mark[l] => self.set_location(l, FLOODED),
            _ => {}
        }
    }
}
