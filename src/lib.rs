//! snapsim : moteur rapide. `reference/pysnap` est la version lisible, les tests comparent les deux coup par coup.
pub mod cards;
pub mod engine;
pub mod env;
pub mod locations;
#[cfg(feature = "python")]
mod py;
pub mod util;
