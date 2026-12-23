"""SplitMix64 : mêmes tirages en Python et en Rust, pour comparer les deux moteurs coup par coup."""
import os
M = (1 << 64) - 1


class Rng:
    __slots__ = ("s",)

    def __init__(self, seed=None):
        self.s = (int.from_bytes(os.urandom(8), "little") if seed is None else seed) & M

    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & M
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M
        return z ^ (z >> 31)

    def randrange(self, n):
        return ((self.next() >> 32) * n) >> 32

    def randint(self, a, b):
        return a + self.randrange(b - a + 1)

    def random(self):
        return (self.next() >> 11) * 2.0 ** -53

    def getrandbits(self, k):
        return self.next() >> (64 - k)

    def choice(self, xs):
        return xs[self.randrange(len(xs))]

    def shuffle(self, xs):
        for i in range(len(xs) - 1, 0, -1):
            j = self.randrange(i + 1)
            xs[i], xs[j] = xs[j], xs[i]

    def sample(self, xs, k):
        xs = list(xs)
        for i in range(k):
            j = i + self.randrange(len(xs) - i)
            xs[i], xs[j] = xs[j], xs[i]
        return xs[:k]
