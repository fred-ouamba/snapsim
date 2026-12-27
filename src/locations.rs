//! Lieux. Pour en ajouter un : une ligne à la fin de `locs!`, puis un bras dans la ou les fonctions concernées.
use crate::cards::{k, rule, rules as card_rules, DEFS, POOL, STONES};
use crate::engine::{By, Card, Game, Id};
use crate::util::List;
use std::sync::LazyLock;

macro_rules! locs {
    ($($id:ident $key:literal $odds:literal),* $(,)?) => {
        #[allow(non_camel_case_types, clippy::upper_case_acronyms)]
        #[repr(u8)]
        enum Idx { _NONE, $($id),* }
        $(pub const $id: u8 = Idx::$id as u8;)*
        /// (clé, poids au tirage selon sa rareté ; 0 = jamais tiré, voir RARITY dans reference/pysnap/locations.py). L'index 0 = pas encore révélé.
        pub static LOCS: &[(&str, u8)] = &[("", 0), $(($key, $odds)),*];
    };
}
locs! {
    RUINS "ruins" 115, XANDAR "xandar" 115, NIDAVELLIR "nidavellir" 115, NEGATIVE_ZONE "negative_zone" 72,
    CENTRAL_PARK "central_park" 115, DEATHS_DOMAIN "deaths_domain" 72, ALTAR "altar" 43, ELYSIUM "elysium" 115,
    DREAM "dream" 115, CITADEL "citadel" 115, BIG_HOUSE "big_house" 115, NOVA_ROMA "nova_roma" 72,
    OLYMPIA "olympia" 43, PEGASUS "pegasus" 72, KAMAR_TAJ "kamar_taj" 115, KNOWHERE "knowhere" 72,
    WAKANDA "wakanda" 115, ISLE_OF_SILENCE "isle_of_silence" 72, ATLANTIS "atlantis" 115, NECROSHA "necrosha" 115,
    SEWER "sewer" 115, LAKE_HELLAS "lake_hellas" 115, WASHINGTON "washington" 115,
    MONSTER_METROPOLIS "monster_metropolis" 115, MOJOWORLD "mojoworld" 115, BAXTER "baxter" 115,
    BAR_NO_NAME "bar_no_name" 43, MUIR_ISLAND "muir_island" 115, JOTUNHEIM "jotunheim" 72,
    STARK_TOWER "stark_tower" 115, MURDERWORLD "murderworld" 115, ASGARD "asgard" 115, HALA "hala" 115,
    WARRIOR_FALLS "warrior_falls" 43, RICKETY_BRIDGE "rickety_bridge" 43, OSCORP "oscorp" 72,
    BIFROST "bifrost" 115, GAMMA_LAB "gamma_lab" 72, TVA "tva" 9, LIMBO "limbo" 72,
    FLOODING "flooding" 0, FLOODED "flooded" 0, SANCTUM "sanctum" 72, CRIMSON_COSMOS "crimson_cosmos" 115,
    HELLFIRE "hellfire" 115, PLUNDER "plunder" 0, VAULT "vault" 115, KYLN "kyln" 115, SANDBAR "sandbar" 72,
    NEW_YORK "new_york" 115, KUN_LUN "kun_lun" 115, FISK_TOWER "fisk_tower" 115, SHURI_LAB "shuri_lab" 72,
    DANGER_ROOM "danger_room" 115, LUKES_BAR "lukes_bar" 43, CLONING_VATS "cloning_vats" 115,
    QUANTUM_REALM "quantum_realm" 72, BAR_SINISTER "bar_sinister" 72, MONSTER_ISLAND "monster_island" 115,
    SHADOWLAND "shadowland" 115, SOKOVIA "sokovia" 72, HELLS_KITCHEN "hells_kitchen" 72,
    CAMP_LEHIGH "camp_lehigh" 72, HUB "hub" 115, EMBASSY "embassy" 115, SUBTERRANEA "subterranea" 43,
    TINKERER "tinkerer" 115, SUPERFLOW "superflow" 72, TITAN "titan" 115, DESTROYED "destroyed" 0,
    // ajoutés le 24 déc. 2026
    ASGARD_BESIEGED "asgard_besieged" 43, ASTEROID_M "asteroid_m" 115, ASTRAL_PLANE "astral_plane" 43,
    ATTILAN "attilan" 72, AUNT_MAYS "aunt_mays" 115, AVENGERS_COMPOUND "avengers_compound" 115, BLACK_VORTEX "black_vortex" 0,
    BOARDWALK "boardwalk" 72, BROOKLYN_BRIDGE "brooklyn_bridge" 43, CAMELOT "camelot" 72, CANCUN "cancun" 9,
    CASTLE_BLACKSTONE "castle_blackstone" 115, CASTLE_ZEMO "castle_zemo" 43, CAVE_DRAGON "cave_dragon" 43, BURIAL_GROUND "burial_ground" 43,
    CELESTIAL_CIRCUIT "celestial_circuit" 43, SPHINX "sphinx" 72, CLUBHOUSE "clubhouse" 43, COLLAPSED_MINE "collapsed_mine" 43,
    CRIMSON_CITADEL "crimson_citadel" 43, CROWN_CITY "crown_city" 43, DAILY_BUGLE "daily_bugle" 115, DARK_DIMENSION "dark_dimension" 115,
    DEEP_SPACE "deep_space" 43, DESTROYED_MANSION "destroyed_mansion" 72, DISTRICT_X "district_x" 0, EBONSHIRE "ebonshire" 72,
    EGO "ego" 9, EMPIRE_STATE "empire_state" 72, ESSEX_LAB "essex_lab" 43, ETERNALS_ARK "eternals_ark" 43,
    ETERNITY_RANGE "eternity_range" 115, FEAST "feast" 72, FRACTURED_FRONTIER "fractured_frontier" 72, FRACTURED_OUTPOST "fractured_outpost" 43,
    GENOSHA "genosha" 115, GRAND_CENTRAL "grand_central" 72, GREAT_PORTAL "great_portal" 72, GREAT_WEB "great_web" 43,
    HOSPICE "hospice" 72, HOTEL_INFERNO "hotel_inferno" 72, ISLAND_PRISON "island_prison" 43, JEAN_GREY_SCHOOL "jean_grey_school" 72,
    JOSIES "josies" 72, KLYNTAR "klyntar" 72, KRAKOA "krakoa" 72, KVCH "kvch" 43,
    LAMENTIS "lamentis" 0, LECHUGUILLA "lechuguilla" 72, LEMURIA "lemuria" 115, LOS_DIABLOS "los_diablos" 72,
    MACHINEWORLD "machineworld" 72, MADRIPOOR "madripoor" 72, MILANO "milano" 43, MINDSCAPE "mindscape" 72,
    MINIATURIZED_LAB "miniaturized_lab" 115, MIRROR_DIMENSION "mirror_dimension" 115, MORAG "morag" 43, MOSH_PIT "mosh_pit" 115,
    MOUNT_VESUVIUS "mount_vesuvius" 43, NIAMHS_LAKE "niamhs_lake" 43, NOOR_DIMENSION "noor_dimension" 43, ORCHIS_FORGE "orchis_forge" 72,
    OTTOS_LAB "ottos_lab" 43, LADY_OF_SAINTS "lady_of_saints" 43, PANOPTICHRON "panoptichron" 72, PARKER_INDUSTRIES "parker_industries" 72,
    PET_MANSION "pet_mansion" 115, PIT_OF_EXILE "pit_of_exile" 115, PIZZA_PLACE "pizza_place" 72, PROSCENIUM "proscenium" 115,
    RAMA_TUT "rama_tut" 72, QUANTUM_TUNNEL "quantum_tunnel" 43, REEDS_LAB "reeds_lab" 72, ROCKET_PAD "rocket_pad" 115,
    ROUND_TABLE "round_table" 43, SACRED_TIMELINE "sacred_timeline" 43, SAKAAR "sakaar" 115, SAKAAR_GRAND_PRIX "sakaar_grand_prix" 72,
    SANCTUARY "sanctuary" 43, SANCTUM_INFINITUM "sanctum_infinitum" 43, SANDCASTLE "sandcastle" 43, SAVAGE_LAND "savage_land" 72,
    SINISTER_LONDON "sinister_london" 115, SMITHSONIAN "smithsonian" 43, SPIDER_ISLAND "spider_island" 43, STAR_BRAND "star_brand" 115,
    STARK_INDUSTRIES "stark_industries" 115, STARK_ISLAND "stark_island" 115, STARLIGHT_CITADEL "starlight_citadel" 72, STRANGE_ACADEMY "strange_academy" 115,
    SURVIVORS_CAMP "survivors_camp" 72, TA_LO "ta_lo" 72, TACO_TRUCK "taco_truck" 72, TARNAX "tarnax" 43,
    ABBEY "abbey" 72, DEADLANDS "deadlands" 72, ICE_BOX "ice_box" 72, NEXUS "nexus" 72,
    PEAK "peak" 43, RAFT "raft" 115, SEVENTH_COSMOS "seventh_cosmos" 43, SPACE_THRONE "space_throne" 43,
    TRISKELION "triskelion" 43, THRONE_OF_DOOM "throne_of_doom" 72, THRONE_ROOM "throne_room" 72, THUNDERBOLTS_TOWER "thunderbolts_tower" 72,
    TIME_THEATER "time_theater" 72, TOKYO "tokyo" 43, UNDEAD_METROPOLIS "undead_metropolis" 43, UTOPIA "utopia" 43,
    VALHALLA "valhalla" 43, VALLEY_OF_THE_HAND "valley_of_the_hand" 43, VIBRANIUM_MINES "vibranium_mines" 115, VORMIR "vormir" 72,
    WEAPON_X "weapon_x" 43, WEIRDWORLD "weirdworld" 43, WESTVIEW "westview" 115, WHITE_HOT_ROOM "white_hot_room" 115,
    WHITE_PALACE "white_palace" 115, WORLD_FORGE "world_forge" 9, WORLDSHIP "worldship" 9, X_MANSION "x_mansion" 115,
    X_MANSION_RUINS "x_mansion_ruins" 72, YGGDRASIL "yggdrasil" 43, ZENN_LA "zenn_la" 72,
}
pub static DRAFT: LazyLock<Vec<u8>> = LazyLock::new(|| (1..LOCS.len() as u8).filter(|&i| LOCS[i as usize].1 > 0).collect());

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

/// Cartes jouables qui conviennent, dans l'ordre de la liste ; `people_pool` : sans les sorts.
fn card_pool(ok: impl Fn(u16) -> bool) -> Vec<u16> {
    POOL.iter().copied().filter(|&d| ok(d)).collect()
}
fn people_pool(ok: impl Fn(u16) -> bool) -> Vec<u16> {
    card_pool(|d| card_rules(d) & rule::SKILL == 0 && ok(d))
}

impl Game {
    pub fn loc_cost_mod(&self, key: u8, x: &Card) -> i64 {
        match key {
            ELYSIUM => -1,
            DREAM => (self.turn == 5) as i64,
            TITAN => -((x.base == 6) as i64),
            SANDBAR => (x.created && x.cost() < 6) as i64,
            ROUND_TABLE => -((x.base >= 4) as i64),
            UTOPIA => -(matches!(x.base, 3 | 4) as i64),
            _ => 0,
        }
    }
    pub fn loc_can_play(&self, key: u8, cost: i64, l: usize, p: usize, power: i64) -> bool {
        match key {
            BROOKLYN_BRIDGE => self.loc_used[l][p] == 0 || self.loc_used[l][p] != self.turn - 1,
            MINIATURIZED_LAB => !(3..=5).contains(&self.turn),
            MORAG => !self.played_cards(p).is_empty(),
            PIT_OF_EXILE => power < 10,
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
            CLUBHOUSE => {
                for p in 0..2 {
                    if self.revealed(l, p).len() == 4 {
                        for x in (0..3).filter(|&x| x != l) {
                            for &c in self.revealed(x, p).iter() {
                                self.acc(c, 1)
                            }
                        }
                    }
                }
            }
            PANOPTICHRON => self.acc_all(l, 2, |x| x.created),
            SMITHSONIAN => {
                for p in 0..2 {
                    let r = self.revealed(l, p);
                    let n = r.iter().filter(|&&c| self.c(c).is_ongoing()).count() as i64;
                    if n > 0 {
                        for &c in r.iter() {
                            self.acc(c, n)
                        }
                    }
                }
            }
            THRONE_OF_DOOM => {
                let r = self.here(l);
                let top = r.iter().map(|&c| self.c(c).base).max();
                for &c in r.iter() {
                    if Some(self.c(c).base) == top {
                        self.acc(c, 5)
                    }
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
            CROWN_CITY => {
                let d = self.raw_total(l, 0) - self.raw_total(l, 1);
                if d != 0 {
                    for x in (0..3).filter(|&x| x + 1 == l || l + 1 == x) {
                        self.side[x][(d < 0) as usize] += 4
                    }
                }
            }
            NEXUS => {
                let v = [self.raw_total(l, 0), self.raw_total(l, 1)];
                for x in (0..3).filter(|&x| x != l) {
                    for p in 0..2 {
                        self.side[x][p] += v[p]
                    }
                }
            }
            THRONE_ROOM => {
                let r = self.here(l);
                if let Some(top) = r.iter().map(|&c| self.c(c).perm + self.c(c).add).max().filter(|&v| v > 0) {
                    let best: List<8> = r.iter().copied().filter(|&c| self.c(c).perm + self.c(c).add == top).collect();
                    for &c in best.iter() {
                        self.acc(c, top)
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
            PARKER_INDUSTRIES => self.energy = self.energy.map(|e| e + 2),
            DAILY_BUGLE | WHITE_PALACE => {
                // chacun choisit avant que l'une ou l'autre main change
                let v = [1, 0].map(|o| {
                    let h = self.hand[o];
                    if self.locs[l] == DAILY_BUGLE { self.any(&h) } else { self.pick(&h, Game::cost, true) }
                });
                for p in 0..2 {
                    if let Some(c) = v[p] {
                        let y = self.copy_card(c, p);
                        self.to_hand(y)
                    }
                }
            }
            LAMENTIS => {
                for p in 0..2 {
                    for _ in 0..3 {
                        self.draw(p)
                    }
                }
                self.deck = Default::default(); // bannis sans être montrés
                self.dirty = true;
                self.say("Les deux decks sont bannis".into())
            }
            LEMURIA => self.doze = self.turn,
            SEVENTH_COSMOS => {
                let ls: Vec<usize> = (0..3).filter(|&x| self.open[x] && !self.gone(x)).collect();
                for x in ls {
                    self.random_location(x)
                }
            }
            TIME_THEATER => self.redraw = [true; 2],
            PEAK => {
                let v = [1, 0].map(|o: usize| self.hand[o].first().copied());
                for p in 0..2 {
                    if v[p].is_some() {
                        self.hand[1 - p].remove(0);
                    }
                }
                for p in 0..2 {
                    if let Some(c) = v[p] {
                        (self.m(c).owner, self.m(c).created) = (p as u8, true);
                        self.to_hand(c)
                    }
                }
            }
            WORLDSHIP => self.destroy_others(l),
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
            HELLS_KITCHEN | FRACTURED_OUTPOST | NIAMHS_LAKE => {
                let cost = match key { HELLS_KITCHEN => 1, FRACTURED_OUTPOST => 3, _ => 4 };
                let pool: Vec<Id> = self.deck[p].iter().copied().filter(|&c| self.c(c).base == cost).collect();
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
            BURIAL_GROUND => {
                let h = self.hand[p];
                if !h.is_empty() && !self.anywhere_at(TOKYO) {
                    let c = self.rng.choice(&h);
                    let cost = self.c(c).base;
                    self.discard(p, &[c]);
                    let pool = card_pool(|d| DEFS[d as usize].cost == cost);
                    if !pool.is_empty() {
                        let d = self.rng.choice(&pool);
                        self.create_in_hand(d, p)
                    }
                }
            }
            SPHINX => {
                let d = self.deck[p].clone();
                if let Some(c) = self.pick(&d, |g, c| g.c(c).base, true) {
                    let y = self.copy_card(c, p);
                    self.to_hand(y)
                }
            }
            COLLAPSED_MINE => {
                while self.can_add(l, p) {
                    self.spawn(k::ROCK, p, l, None)
                }
            }
            DESTROYED_MANSION => {
                self.spawn(k::ROCK, p, l, None);
                self.create_in_hand(k::VIBRANIUM, p)
            }
            DISTRICT_X => {
                self.deck[p].clear();
                for _ in 0..10 {
                    let d = self.rng.choice(&POOL);
                    let c = self.created(d, p);
                    self.m(c).fog = true;
                    self.deck[p].push(c)
                }
                (self.wild, self.dirty) = (true, true)
            }
            EBONSHIRE => {
                if !self.deck[p].is_empty() {
                    self.draw_at(p, 0)
                }
            }
            GREAT_PORTAL => {
                let d = self.rng.choice(&card_pool(|d| DEFS[d as usize].power >= 10));
                self.create_in_hand(d, p)
            }
            KVCH => self.spawn_random(l, p, |d| DEFS[d as usize].activate),
            MILANO => {
                let d = self.rng.choice(&[k::STARLORD, k::GAMORA, k::DRAX, k::GROOT, k::ROCKET, k::MANTIS, k::NEBULA]);
                self.create_in_hand(d, p)
            }
            PIZZA_PLACE => {
                self.create_in_hand(k::PIZZASLICE, p);
                self.create_in_hand(k::PIZZASLICE, p)
            }
            SANCTUARY => {
                let d = self.rng.choice(&STONES);
                self.create_in_hand(d, p)
            }
            SANCTUM_INFINITUM => {
                let h = self.hand[p];
                if !h.is_empty() && !self.anywhere_at(TOKYO) {
                    let c = self.rng.choice(&h);
                    self.discard(p, &[c]);
                    self.held[p] = Some(c)
                }
            }
            SAVAGE_LAND => {
                self.spawn(k::RAPTOR, p, l, None);
                self.spawn(k::RAPTOR, p, l, None)
            }
            TACO_TRUCK => self.create_in_hand(k::CHIMICHANGA, p),
            ICE_BOX => {
                let h = self.hand[p];
                if let Some(c) = self.any(&h) {
                    self.m(c).cost_mod += 1;
                    self.dirty = true
                }
            }
            TRISKELION => {
                while self.hand[p].len() < 7 {
                    let d = self.random_card(None);
                    self.create_in_hand(d, p)
                }
            }
            WEAPON_X => {
                let h = self.hand[p];
                if !h.is_empty() && !self.anywhere_at(TOKYO) {
                    let c = self.rng.choice(&h);
                    self.discard(p, &[c]);
                    self.draw(p)
                }
            }
            WEIRDWORLD => {
                for _ in 0..2 {
                    if !self.deck[1 - p].is_empty() && self.can_draw(p) {
                        let c = self.deck[1 - p].pop().unwrap();
                        (self.m(c).owner, self.m(c).created) = (p as u8, true);
                        self.drawn(c);
                        self.to_hand(c)
                    }
                }
            }
            ZENN_LA => {
                let pool: Vec<Id> = self.deck[p].iter().copied().filter(|&c| self.c(c).base == 3 && !self.c(c).skill()).collect();
                if !pool.is_empty() && self.can_add(l, p) {
                    let c = self.rng.choice(&pool);
                    self.deck[p].retain(|&x| x != c);
                    self.place(c, l);
                }
            }
            _ => {}
        }
    }
    /// Une carte au hasard parmi celles qui conviennent arrive ici, sans être jouée.
    fn spawn_random(&mut self, l: usize, p: usize, ok: impl Fn(u16) -> bool) {
        if self.can_add(l, p) {
            let pool = people_pool(ok);
            if !pool.is_empty() {
                let d = self.rng.choice(&pool);
                self.spawn(d, p, l, None)
            }
        }
    }
    /// Une carte de la main au hasard arrive ici, sans être jouée.
    fn hand_here(&mut self, l: usize, p: usize) {
        let pool: Vec<Id> = self.hand[p].iter().copied().filter(|&c| !self.c(c).skill()).collect();
        if !pool.is_empty() && self.can_add(l, p) {
            let c = self.rng.choice(&pool);
            self.hand[p].remove_val(c);
            self.place(c, l);
        }
    }
    /// Les cartes de p ici fusionnent en un Symbiote.
    pub fn symbiote(&mut self, l: usize, p: usize) {
        let r = self.revealed(l, p);
        if !r.is_empty() && self.can_swap(l, p) {
            let v = r.iter().map(|&c| self.c(c).perm).sum();
            for &c in r.iter() {
                self.remove(c);
                self.m(c).seen = true
            }
            self.say("Les cartes fusionnent en un Symbiote".into());
            self.under(By::Loc(l), |g| g.spawn(k::SYMBIOTE, p, l, Some(v)))
        }
    }
    /// Lieux qui récompensent un côté plein, ou exactement 2 cartes.
    pub fn fill(&mut self) {
        for l in 0..3 {
            if !self.live(l) {
                continue;
            }
            match self.locs[l] {
                key @ (RAFT | WHITE_HOT_ROOM | SACRED_TIMELINE | ABBEY) if self.loc_used[l][0] == 0 => {
                    for p in [self.priority, 1 - self.priority] {
                        let n = self.revealed_all(l, p).len();
                        if if key == ABBEY { n != 2 } else { n < 4 } {
                            continue;
                        }
                        self.loc_used[l][0] = 1;
                        match key {
                            ABBEY => self.draw(p),
                            RAFT => {
                                let d = self.random_card(Some(6));
                                let c = self.created(d, p);
                                self.m(c).cost_mod = -6;
                                self.to_hand(c)
                            }
                            WHITE_HOT_ROOM => self.max_energy[p] += 3,
                            _ => {
                                for c in self.opening[p].to_vec() {
                                    let y = self.fresh_copy(c, p);
                                    self.to_hand(y)
                                }
                            }
                        }
                        break;
                    }
                }
                SANCTUM_INFINITUM => {
                    for p in 0..2 {
                        if let (Some(c), true) = (self.held[p], self.revealed_all(l, p).len() >= 4) {
                            self.held[p] = None;
                            if self.discarded[p].contains(&c) {
                                self.to_hand(c);
                                if self.hand[p].contains(&c) {
                                    self.under(By::Loc(l), |g| g.gain(c, 5))
                                }
                            }
                        }
                    }
                }
                LADY_OF_SAINTS => {
                    for p in 0..2 {
                        if self.revealed_all(l, p).len() >= 4 {
                            self.symbiote(l, p)
                        }
                    }
                }
                _ => {}
            }
        }
    }
    pub fn loc_start_turn(&mut self, l: usize) {
        match self.locs[l] {
            SUPERFLOW => {
                for p in 0..2 {
                    self.energy[p] += self.board[l][p].is_empty() as i64
                }
            }
            REEDS_LAB => {
                for p in 0..2 {
                    self.energy[p] += (self.board[l][p].len() == 4) as i64
                }
            }
            STAR_BRAND => {
                for p in 0..2 {
                    self.energy[p] += (self.loc_power(l, p) >= 10) as i64
                }
            }
            CASTLE_BLACKSTONE => {
                let m = self.margin(l, 0);
                if m != 0 {
                    self.energy[(m < 0) as usize] += 1
                }
            }
            EMPIRE_STATE if self.turn == 6 => self.energy = self.energy.map(|e| e + 2),
            MINDSCAPE if self.turn == 6 => {
                self.hand.swap(0, 1);
                for p in 0..2 {
                    for &c in self.hand[p].clone().iter() {
                        // chacun connaît la main qu'il vient de donner
                        self.m(c).owner = p as u8;
                        self.expose(c)
                    }
                }
                self.dirty = true;
                self.say("Les mains sont échangées".into())
            }
            MIRROR_DIMENSION if self.turn == 4 => {
                let ls = self.other_locs(l);
                if !ls.is_empty() {
                    let x = self.rng.choice(&ls);
                    self.set_location(l, self.locs[x])
                }
            }
            WESTVIEW if self.turn == 4 => self.random_location(l),
            WORLD_FORGE => {
                let ls = self.other_locs(l);
                if !ls.is_empty() {
                    let x = self.rng.choice(&ls);
                    self.random_location(x)
                }
            }
            _ => {}
        }
    }
    fn other_locs(&self, l: usize) -> Vec<usize> {
        (0..3).filter(|&x| x != l && self.open[x] && !self.gone(x)).collect()
    }
    /// « La prochaine carte que tu joues ici » : une fois par joueur.
    fn first_here(&mut self, l: usize, p: usize) -> bool {
        std::mem::replace(&mut self.loc_used[l][p], 1) == 0
    }

    /// Bar Sinister remplit le côté de p de copies, Sinister London en pose une ailleurs. Même si la carte a bougé, est détruite ou est un sort déjà
    /// banni. Toutes les copies arrivent, puis se révèlent l'une après l'autre ; elles n'en créent pas d'autres.
    pub fn clones(&mut self, l: usize, c: Id, p: usize) {
        let mut new = vec![];
        if self.locs[l] == BAR_SINISTER {
            while self.can_add(l, p) {
                let y = self.copy_card(c, p);
                self.place(y, l);
                new.push(y)
            }
        } else {
            let ls: Vec<usize> = (0..3).filter(|&x| x != l && self.can_add(x, p)).collect();
            if !ls.is_empty() {
                let y = self.copy_card(c, p);
                let x = self.rng.choice(&ls);
                self.place(y, x);
                new.push(y)
            }
        }
        for y in new {
            self.trigger_reveal(y)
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
            CLONING_VATS => {
                let y = self.fresh_copy(c, x.p());
                self.to_hand(y)
            }
            QUANTUM_REALM => {
                if !self.c(c).skill() {
                    self.set_root(c, 2)
                }
                self.dirty = true
            }
            key => self.loc_after_play_new(key, l, c, x.p()),
        }
    }
    fn loc_after_play_new(&mut self, key: u8, l: usize, c: Id, p: usize) {
        let o = 1 - p;
        let next = matches!(key, AUNT_MAYS | BLACK_VORTEX | CASTLE_ZEMO | CRIMSON_CITADEL | KRAKOA | OTTOS_LAB | VORMIR);
        if next && !self.first_here(l, p) {
            return;
        }
        match key {
            AUNT_MAYS => {
                self.buff(c, 3);
                self.move_random(c);
            }
            BLACK_VORTEX => {
                let d = self.rng.choice(&people_pool(|d| DEFS[d as usize].cost == 6));
                self.transform(c, d);
                self.trigger_reveal(c)
            }
            CASTLE_ZEMO => {
                self.switch_side(c);
            }
            CRIMSON_CITADEL => {
                if let Some(t) = self.any(&self.allies(o)) {
                    self.steal(c, &[t], 2)
                }
            }
            KRAKOA => {
                if let Some(&t) = self.deck[p].last() {
                    let v = self.power(c);
                    self.gain(t, v)
                }
            }
            OTTOS_LAB => {
                if !self.hand[o].is_empty() && self.can_add(l, o) {
                    let h = self.hand[o];
                    let t = self.rng.choice(&h);
                    self.hand[o].remove_val(t);
                    self.place(t, l);
                }
            }
            VORMIR => {
                self.destroy(&[c]);
            }
            FEAST => self.next_energy = self.next_energy.map(|e| e + 1),
            HOTEL_INFERNO if self.loc_mark[l] == self.turn => {
                if let Some(t) = self.deck[o].pop() {
                    self.banish(t);
                    self.dirty = true
                }
            }
            LECHUGUILLA => self.shuffle_in(k::ROCK, p, 3),
            VIBRANIUM_MINES => self.shuffle_in(k::VIBRANIUM, p, 3),
            MACHINEWORLD => {
                let y = self.fresh_copy(c, o);
                self.to_hand(y)
            }
            NOOR_DIMENSION => self.create_in_hand(k::DJINN, p),
            ORCHIS_FORGE => self.create_in_hand(k::SENTINEL, p),
            QUANTUM_TUNNEL => {
                let pool: Vec<Id> = self.deck[p].iter().copied().filter(|&t| !self.c(t).skill()).collect();
                if !pool.is_empty() && self.can_swap(l, p) {
                    let t = self.rng.choice(&pool);
                    self.deck[p].retain(|&y| y != t);
                    self.remove(c);
                    (self.m(c).loc, self.m(c).revealed, self.m(c).shown) = (-1, false, false);
                    let i = self.rng.below(self.deck[p].len() + 1);
                    self.deck[p].insert(i, c);
                    self.place(t, l);
                    self.trigger_reveal(t)
                }
            }
            SPIDER_ISLAND => {
                self.move_random(c);
            }
            TARNAX => {
                let x = *self.c(c);
                let pool = if x.skill() { vec![] } else { people_pool(|d| DEFS[d as usize].cost == x.base && d != x.d) };
                if !pool.is_empty() {
                    let d = self.rng.choice(&pool);
                    self.transform(c, d)
                }
            }
            UNDEAD_METROPOLIS => {
                self.horde(p, 1, l);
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
    pub fn loc_end_turn(&mut self, l: usize) {
        match (self.locs[l], self.turn) {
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
            (key, turn) => self.loc_end_turn_new(key, l, turn),
        }
    }
    fn loc_end_turn_new(&mut self, key: u8, l: usize, turn: i32) {
        let new = self.loc_mark[l] == turn;
        // le joueur en tête ici, pour les lieux qui en ont besoin
        let lead = |g: &mut Game| { let m = g.margin(l, 0); (m != 0).then_some((m < 0) as usize) };
        match (key, turn) {
            (ASGARD_BESIEGED, 3) => {
                if let Some(p) = lead(self) {
                    self.spawn(k::DESTROYER, p, l, None)
                }
            }
            (ETERNITY_RANGE, 3) => {
                if let Some(p) = lead(self) {
                    self.spawn(k::ROCK, 1 - p, l, None)
                }
            }
            (ROCKET_PAD, 4) => {
                if let Some(p) = lead(self) {
                    for &c in self.revealed(l, p).iter() {
                        self.buff(c, 1)
                    }
                }
            }
            (SAKAAR_GRAND_PRIX, 4) => {
                if let Some(p) = lead(self) {
                    self.max_energy[p] += 1
                }
            }
            (SURVIVORS_CAMP, 4) => {
                let m = self.margin(l, 0);
                for p in 0..2 {
                    if (if p == 0 { m } else { -m }) > 0 {
                        self.draw(p)
                    } else {
                        self.horde(p, 2, l);
                    }
                }
            }
            (ASTRAL_PLANE, _) if new => {
                for p in 0..2 {
                    let pool: Vec<Id> = self.hand[p].iter().copied().filter(|&c| !self.c(c).skill()).collect();
                    if !pool.is_empty() && self.can_add(l, p) {
                        let c = self.rng.choice(&pool);
                        let y = self.copy_card(c, p);
                        self.m(y).set_power(0, true);
                        self.place(y, l);
                    }
                }
            }
            (ATTILAN, 3) => {
                for p in 0..2 {
                    let mut d = std::mem::take(&mut self.deck[p]);
                    d.extend(self.hand[p].iter().copied());
                    self.hand[p].clear();
                    self.rng.shuffle(&mut d);
                    self.deck[p] = d;
                    self.dirty = true;
                    for _ in 0..3 {
                        self.draw(p)
                    }
                }
            }
            (BOARDWALK, _) => {
                let r = self.here(l);
                let v: Vec<i64> = r.iter().map(|&c| self.power(c)).collect();
                let low = v.iter().min().copied();
                for (&c, &x) in r.iter().zip(&v) {
                    if Some(x) == low {
                        self.buff(c, 1)
                    }
                }
            }
            (CAMELOT, 5) => {
                for &c in self.here(l).iter() {
                    let x = self.m(c);
                    if x.perm < 5 || !x.has(rule::NO_REDUCE) {
                        x.set_power(5, false)
                    }
                }
                self.dirty = true
            }
            (CAVE_DRAGON, 4) => (0..2).for_each(|p| self.spawn_random(l, p, |d| DEFS[d as usize].cost >= 5)),
            (X_MANSION, 3) => (0..2).for_each(|p| self.spawn_random(l, p, |_| true)),
            (CELESTIAL_CIRCUIT, 4) => {
                for p in 0..2 {
                    if self.loc_power(l, p) >= 12 {
                        for &c in self.hand[p].clone().iter() {
                            self.m(c).cost_mod -= 1
                        }
                        self.dirty = true
                    }
                }
            }
            (COLLAPSED_MINE, _) => {
                for p in 0..2 {
                    if self.played_cards(p).is_empty() {
                        let v: Vec<Id> = self.revealed(l, p).iter().copied().filter(|&c| self.c(c).d == k::ROCK).collect();
                        self.destroy(&v);
                    }
                }
            }
            (ESSEX_LAB, 4) => {
                for p in 0..2 {
                    if let Some(c) = self.any(&self.revealed(l, p)) {
                        let v = self.power(c);
                        if !self.destroy(&[c]).is_empty() && v > 0 {
                            let r = self.revealed(l, p);
                            let n = r.len() as i64;
                            for (i, &x) in r.iter().enumerate() {
                                self.buff(x, v / n + ((i as i64) < v % n) as i64)
                            }
                        }
                    }
                }
            }
            (ETERNALS_ARK, 5) => {
                for x in 0..3 {
                    if x != l && !self.gone(x) {
                        self.set_location(x, FLOODED)
                    }
                }
            }
            (GENOSHA, 5) => {
                let mut v = vec![];
                for p in 0..2 {
                    let r = self.revealed(l, p);
                    let top = r.iter().map(|&c| self.c(c).base).max();
                    v.extend(r.iter().copied().filter(|&c| Some(self.c(c).base) < top))
                }
                self.destroy(&v);
            }
            (GRAND_CENTRAL, 5) => (0..2).for_each(|p| self.hand_here(l, p)),
            (SAKAAR, _) if new => (0..2).for_each(|p| self.hand_here(l, p)),
            (GREAT_WEB, _) => {
                let pool: Vec<Id> = (0..2).flat_map(|p| self.allies(p).to_vec()).filter(|&c| self.c(c).l() != l).collect();
                if let Some(c) = self.any(&pool) {
                    self.move_to(c, l);
                }
            }
            (KLYNTAR, 4) => (0..2).for_each(|p| self.symbiote(l, p)),
            (LOS_DIABLOS, 3) => {
                let ls: Vec<usize> = (0..3).filter(|&x| !self.gone(x)).collect();
                let x = self.rng.choice(&ls);
                self.set_location(x, RUINS)
            }
            (MADRIPOOR, _) => {
                let r = self.here(l);
                let top = r.iter().map(|&c| self.c(c).base).max();
                let r: List<8> = r.iter().copied().filter(|&c| Some(self.c(c).base) == top).collect();
                for &c in r.iter() {
                    self.buff(c, 2)
                }
            }
            (MOSH_PIT, _) => {
                let v: Vec<Id> = (0..2).flat_map(|p| self.board[l][p].iter().copied().take(2).collect::<Vec<_>>()).filter(|&c| self.c(c).revealed).collect();
                for c in v {
                    self.buff(c, 1)
                }
            }
            (RAMA_TUT, _) => {
                for p in 0..2 {
                    if !self.hand[p].iter().any(|&c| self.c(c).d == k::ROCK) {
                        let c = self.created(k::ROCK, p);
                        self.m(c).set_power(3, true);
                        self.to_hand(c)
                    }
                }
            }
            (STARK_INDUSTRIES, 4) => {
                let mut r = self.here(l);
                self.rng.shuffle(&mut r);
                let n = r.len() as i64;
                for (i, &c) in r.iter().enumerate() {
                    let v = 8 / n + ((i as i64) < 8 % n) as i64;
                    if v > 0 {
                        self.buff(c, v)
                    }
                }
            }
            (STARK_ISLAND, _) => {
                for p in 0..2 {
                    let h = self.hand[p];
                    if let Some(c) = self.any(&h) {
                        self.m(c).cost_mod -= 1;
                        self.dirty = true
                    }
                }
            }
            (TA_LO, _) => {
                for p in 0..2 {
                    let h: List<7> = self.hand[p].iter().copied().filter(|&c| !self.c(c).skill()).collect();
                    if let Some(c) = self.any(&h) {
                        self.gain(c, 1)
                    }
                }
            }
            (STARLIGHT_CITADEL, 4) if self.loc_used[l][0] == 0 => {
                self.loc_used[l][0] = 1; // déplacé plus loin, il ne recommence pas
                let k = 1 + self.rng.below(2);
                let at = [0, 1, 2].map(|x| (x + k) % 3);
                (self.locs, self.open, self.loc_mark, self.loc_used) =
                    (at.map(|x| self.locs[x]), at.map(|x| self.open[x]), at.map(|x| self.loc_mark[x]), at.map(|x| self.loc_used[x]));
                self.dirty = true;
                self.say("Les lieux changent de place".into())
            }
            (STRANGE_ACADEMY, 5) => {
                for &c in self.here(l).iter() {
                    self.move_random(c);
                }
            }
            (DEADLANDS, _) => {
                for p in 0..2 {
                    self.horde(p, 1, l);
                }
            }
            (THUNDERBOLTS_TOWER, 5) => self.buff_all(l, -2),
            (VALHALLA, 4) => {
                for &c in self.here(l).iter() {
                    if self.on_board(c) {
                        self.trigger_reveal(c)
                    }
                }
            }
            (VALLEY_OF_THE_HAND, 5) => {
                for p in 0..2 {
                    while self.can_add(l, p) {
                        let pool: Vec<Id> = self.grave[p].iter().copied().filter(|&c| !self.c(c).skill()).collect();
                        let Some(c) = self.any(&pool) else { break };
                        self.grave[p].retain(|&x| x != c);
                        self.place(c, l);
                    }
                }
            }
            (X_MANSION_RUINS, 4) => {
                for p in 0..2 {
                    if let Some(c) = self.any(&self.revealed(l, p)) {
                        let cost = self.c(c).base;
                        if !self.destroy(&[c]).is_empty() {
                            let pool = people_pool(|d| DEFS[d as usize].cost > cost);
                            if !pool.is_empty() && self.can_add(l, p) {
                                let d = self.rng.choice(&pool);
                                self.spawn(d, p, l, None)
                            }
                        }
                    }
                }
            }
            (YGGDRASIL, _) => {
                let ls: Vec<usize> = (0..3).filter(|&x| x != l && !self.gone(x)).collect();
                if !ls.is_empty() {
                    let x = self.rng.choice(&ls);
                    self.buff_all(x, 1)
                }
            }
            _ => {}
        }
    }
}
