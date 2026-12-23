//! snapsim : moteur rapide. `reference/pysnap` est la version lisible, les tests comparent les deux coup par coup.
pub mod bots;
pub mod cards;
pub mod engine;
pub mod env;
pub mod locations;
pub mod look;
pub mod nn;
pub mod search;
#[cfg(target_arch = "wasm32")]
mod web;
#[cfg(feature = "python")]
mod py;
pub mod util;
