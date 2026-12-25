//! Génère la table des cartes depuis cards.json : une constante par clé (k::DEADPOOL) et leurs stats.
use std::{env, fmt::Write, fs, path::Path};

fn main() {
    let src = "python/snapsim/cards.json";
    println!("cargo:rerun-if-changed={src}");
    let v: serde_json::Value = serde_json::from_str(&fs::read_to_string(src).unwrap()).unwrap();
    let (mut keys, mut defs) = (String::new(), String::new());
    for (i, c) in v.as_array().unwrap().iter().enumerate() {
        let (key, text) = (c["key"].as_str().unwrap(), c["text"].as_str().unwrap());
        let token = c["token"].as_bool().unwrap();
        writeln!(keys, "    pub const {}: u16 = {};", key.to_uppercase(), i + 1).unwrap();
        writeln!(
            defs,
            "    CardDef {{ key: {key:?}, name: {:?}, cost: {}, power: {}, token: {token}, ongoing: {}, on_reveal: {}, activate: {}, ability: {}, end_turn: {}, objective: {}, opening: {} }},",
            c["name"].as_str().unwrap(), c["cost"], c["power"],
            text.starts_with("Continu") || text.contains(". Continu :"), text.starts_with("Révélation"), text.starts_with("Activation") || text.contains(". Activation :"),
            !text.is_empty() && text != "jeton", text.starts_with("Fin de tour") || key == "galactusfs", text.starts_with("Objectif"), text.starts_with("Début de partie"),
        ).unwrap();
    }
    let out = format!(
        "#[allow(dead_code)]\npub mod k {{\n{keys}}}\npub static DEFS: &[CardDef] = &[\n    CardDef {{ key: \"\", name: \"\", cost: 0, power: 0, token: true, ongoing: false, on_reveal: false, activate: false, ability: false, end_turn: false, objective: false, opening: false }},\n{defs}];\n"
    );
    fs::write(Path::new(&env::var("OUT_DIR").unwrap()).join("cards_gen.rs"), out).unwrap();
}
