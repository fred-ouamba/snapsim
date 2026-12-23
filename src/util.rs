//! Générateur aléatoire (identique à reference/pysnap/rng.py) et petite liste sans allocation.
use std::ops::{Deref, DerefMut};

#[derive(Clone)]
pub struct Rng(pub u64);

impl Rng {
    #[inline]
    pub fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    #[inline]
    pub fn below(&mut self, n: usize) -> usize {
        (((self.next() >> 32) * n as u64) >> 32) as usize
    }
    pub fn random(&mut self) -> f64 {
        (self.next() >> 11) as f64 * (1.0 / (1u64 << 53) as f64)
    }
    pub fn bits(&mut self, k: u32) -> u64 {
        self.next() >> (64 - k)
    }
    pub fn choice<T: Copy>(&mut self, xs: &[T]) -> T {
        xs[self.below(xs.len())]
    }
    pub fn shuffle<T>(&mut self, xs: &mut [T]) {
        for i in (1..xs.len()).rev() {
            let j = self.below(i + 1);
            xs.swap(i, j);
        }
    }
    /// Place un échantillon de taille k au début de xs.
    pub fn sample<T>(&mut self, xs: &mut [T], k: usize) {
        for i in 0..k {
            let j = i + self.below(xs.len() - i);
            xs.swap(i, j);
        }
    }
}

#[derive(Clone, Copy)]
pub struct List<const N: usize> {
    len: u8,
    d: [u16; N],
}

impl<const N: usize> Default for List<N> {
    fn default() -> Self {
        List { len: 0, d: [0; N] }
    }
}

impl<const N: usize> List<N> {
    #[inline]
    pub fn push(&mut self, x: u16) {
        self.d[self.len as usize] = x;
        self.len += 1;
    }
    pub fn remove(&mut self, i: usize) -> u16 {
        let x = self[i];
        let n = self.len as usize;
        self.d.copy_within(i + 1..n, i);
        self.len -= 1;
        x
    }
    pub fn remove_val(&mut self, x: u16) {
        let i = self.iter().position(|&y| y == x).unwrap();
        self.remove(i);
    }
    pub fn clear(&mut self) {
        self.len = 0
    }
}

impl<const N: usize> Deref for List<N> {
    type Target = [u16];
    #[inline]
    fn deref(&self) -> &[u16] {
        &self.d[..self.len as usize]
    }
}
impl<const N: usize> DerefMut for List<N> {
    fn deref_mut(&mut self) -> &mut [u16] {
        &mut self.d[..self.len as usize]
    }
}
impl<const N: usize> FromIterator<u16> for List<N> {
    fn from_iter<I: IntoIterator<Item = u16>>(it: I) -> Self {
        let mut l = List::default();
        for x in it {
            l.push(x)
        }
        l
    }
}
