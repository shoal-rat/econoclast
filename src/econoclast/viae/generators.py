"""What NumPy, Python, R and Stata hand out after ``seed(42)``, rebuilt draw by draw.

A generator with a known seed is a tape: anybody can play it again. ``bank`` returns the tapes of many seeds at once.
Each family has its tapes ("normal", "uniform", ...), and a ``phase``, because a column may start halfway through the
handful of machine words one draw takes.

NumPy's tapes come from NumPy. Python's and R's follow their published sources and are checked against both programs;
R means version 3.6 or later. Stata's 64-bit Mersenne Twister is the reference algorithm of Nishimura and Matsumoto and
matches the values printed in the Stata manual. MATLAB's rand() equals NumPy's old uniform tape. Stata's rnormal() is
undocumented: ``stata_normal.py`` holds the reconstruction made by the Metascience Observatory.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Sequence

import numpy as np

_U64 = np.uint64
TWO32 = 4294967296

# family: {tape: phases}. "integers" depends on the range asked for and is made by ``integers``.
TAPES: dict[str, dict[str, int]] = {
    "numpy": {"normal": 4, "uniform": 2},
    "default_rng": {"normal": 1, "uniform": 1, "uniform32": 1},
    "python": {"uniform": 2, "gauss": 4, "normalvariate": 4},
    "R": {"normal": 2, "uniform": 1},
    "stata": {"normal": 3, "uniform": 1},
}

HOW = {
    ("numpy", "normal"): "np.random.seed({seed}); np.random.normal()",
    ("numpy", "uniform"): "np.random.seed({seed}); np.random.rand()",
    ("numpy", "integers"): "np.random.seed({seed}); np.random.randint()",
    ("default_rng", "normal"): "np.random.default_rng({seed}).normal()",
    ("default_rng", "uniform"): "np.random.default_rng({seed}).random()",
    ("default_rng", "uniform32"): "np.random.default_rng({seed}).integers()",
    ("python", "uniform"): "random.seed({seed}); random.random()",
    ("python", "gauss"): "random.seed({seed}); random.gauss()",
    ("python", "normalvariate"): "random.seed({seed}); random.normalvariate()",
    ("python", "integers"): "random.seed({seed}); random.randint()",
    ("R", "normal"): "set.seed({seed}); rnorm()",
    ("R", "uniform"): "set.seed({seed}); runif()",
    ("R", "integers"): "set.seed({seed}); sample(replace = TRUE)",
    ("stata", "normal"): "set seed {seed}; rnormal()",
    ("stata", "uniform"): "set seed {seed}; runiform()",
    ("stata", "integers"): "set seed {seed}; runiformint()",
}


# ------------------------------------------------------------------ machine words
def _r_keys(seeds: np.ndarray) -> np.ndarray:
    """R scrambles a seed with fifty steps of x -> 69069 x + 1, then fills the Mersenne Twister's 625 words with more."""
    a, c, step = 1, 0, []
    for _ in range(50 + 625):
        a, c = a * 69069 % TWO32, (c * 69069 + 1) % TWO32
        step.append((a, c))
    mul, add = (np.array(v, dtype=_U64) for v in zip(*step[50:], strict=True))
    return ((seeds.astype(_U64)[:, None] * mul + add) % _U64(TWO32)).astype(np.uint32)[:, 1:]  # the first word is the position


def _twister(family: str, seeds: np.ndarray):  # noqa: ANN202 - yields one RandomState per seed
    if family == "R":
        state = np.random.RandomState()
        for key in _r_keys(seeds):
            state.set_state(("MT19937", key, 624))
            yield state
    else:
        state = np.random.RandomState(0)
        for s in seeds:
            state.seed([int(s)] if family == "python" else int(s))
            yield state


def _words(state: np.random.RandomState, n: int) -> np.ndarray:
    return state.randint(0, TWO32, size=n, dtype=np.uint32)


_READ: OrderedDict[tuple, np.ndarray] = OrderedDict()


def _machine(family: str, seeds: np.ndarray, n: int) -> np.ndarray:
    """The generator's raw words, at least ``n`` for every seed. Seeding is the slow part, so the tapes made from one
    set of seeds share one reading, and the last few readings are kept."""
    key = (family, seeds.tobytes())
    out = _READ.get(key)
    if out is None or out.shape[1] < n:
        n = max(n, 192)
        if family == "stata":
            out = _stata(seeds, n)
        else:
            out = np.empty((len(seeds), n), dtype=np.uint32)
            for row, state in zip(out, _twister(family, seeds), strict=True):
                row[:] = _words(state, n)
        _READ[key] = out
        while sum(v.nbytes for v in _READ.values()) > 100_000_000:
            _READ.popitem(last=False)
    if key in _READ:
        _READ.move_to_end(key)
    return out


def _doubles(words: np.ndarray) -> np.ndarray:
    return ((words[..., 0::2] >> np.uint32(5)) * 67108864.0 + (words[..., 1::2] >> np.uint32(6))) / 9007199254740992.0


def _temper(x: np.ndarray) -> np.ndarray:
    x = x ^ ((x >> _U64(29)) & _U64(0x5555555555555555))
    x = x ^ ((x << _U64(17)) & _U64(0x71D67FFFEDA60000))
    x = x ^ ((x << _U64(37)) & _U64(0xFFF7EEE000000000))
    return x ^ (x >> _U64(43))


def _stata(seeds: np.ndarray, n: int) -> np.ndarray:
    """The 64-bit outputs behind Stata 14 and later (MT19937-64, init_genrand64), one row per seed."""
    size, half = 312, 156
    mt = np.empty((len(seeds), size), dtype=_U64)
    mt[:, 0] = np.asarray(seeds, dtype=_U64)
    for i in range(1, size):
        before = mt[:, i - 1]
        mt[:, i] = _U64(6364136223846793005) * (before ^ (before >> _U64(62))) + _U64(i)
    high, low = _U64(0xFFFFFFFF80000000), _U64(0x7FFFFFFF)

    def mix(a, b, far):  # noqa: ANN001, ANN202
        y = (a & high) | (b & low)
        return far ^ (y >> _U64(1)) ^ np.where(y & _U64(1), _U64(0xB5026F5AA96619E9), _U64(0))

    out = np.empty((len(seeds), -(-n // size) * size), dtype=_U64)
    for at in range(0, out.shape[1], size):
        mt[:, :half] = mix(mt[:, :half], mt[:, 1:half + 1], mt[:, half:])
        mt[:, half:-1] = mix(mt[:, half:-1], mt[:, half + 1:], mt[:, :half - 1])
        mt[:, -1] = mix(mt[:, -1], mt[:, 0], mt[:, half - 1])
        out[:, at:at + size] = _temper(mt)
    return out


def _stata_uniform(words: np.ndarray) -> np.ndarray:
    return ((words >> _U64(11)) | _U64(1)).astype(np.float64) * 2.0**-53


# ------------------------------------------------------------------ tapes
def bank(family: str, tape: str, seeds: Sequence[int], length: int, phase: int = 0) -> np.ndarray:
    """The first ``length`` draws after each seed, one row per seed, starting ``phase`` machine words in."""
    from scipy.special import ndtri

    seeds = np.asarray(seeds, dtype=np.int64)
    if family == "stata":
        if tape == "uniform":
            return _stata_uniform(_machine(family, seeds, length + phase)[:, phase:phase + length])
        from econoclast.viae.stata_normal import rnormal

        return rnormal(lambda n: _machine(family, seeds, n)[:, :n], length, phase)
    out = np.empty((len(seeds), length))
    if family == "default_rng":
        for row, s in zip(out, seeds, strict=True):
            g = np.random.default_rng(int(s))
            row[:] = g.normal(size=length) if tape == "normal" else \
                g.random(length) if tape == "uniform" else g.random(length, dtype=np.float32)
        return out
    if family == "numpy" and tape == "normal":
        for row, state in zip(out, _twister(family, seeds), strict=True):
            if phase:
                _words(state, phase)
            row[:] = state.normal(size=length)
        return out
    if family == "R":
        u = _machine(family, seeds, phase + 2 * length)[:, phase:phase + (length if tape == "uniform" else 2 * length)] * 2.3283064365386963e-10
        return u if tape == "uniform" else ndtri((np.floor(134217728 * u[:, 0::2]) + u[:, 1::2]) / 134217728)
    count = 2 * int(1.5 * length + 64) if tape == "normalvariate" else 2 * (length // 2 + 1)  # 27% are thrown away
    u = _doubles(_machine(family, seeds, phase + 2 * count)[:, phase:phase + 2 * count])
    if tape == "uniform":
        return u[:, :length]
    if tape == "gauss":
        angle, radius = u[:, 0::2] * 2 * np.pi, np.sqrt(-2 * np.log(1 - u[:, 1::2]))
        return np.stack([np.cos(angle) * radius, np.sin(angle) * radius], axis=2).reshape(len(seeds), -1)[:, :length]
    z = 4 * np.exp(-0.5) / np.sqrt(2) * (u[:, 0::2] - .5) / (1 - u[:, 1::2])
    good = z * z / 4 <= -np.log(1 - u[:, 1::2])
    return _kept(z, good, length)


def _kept(values: np.ndarray, good: np.ndarray, length: int) -> np.ndarray:
    """The first ``length`` accepted values of every row; zeros where a row ran out."""
    place = np.cumsum(good, axis=1) - 1
    row, col = np.nonzero(good & (place < length))
    out = np.zeros((len(values), length))
    out[row, place[row, col]] = values[row, col]
    return out


def integers(family: str, seeds: Sequence[int], length: int, high: int, low: int = 0) -> np.ndarray:
    """Whole numbers from 0 to ``high``, drawn the way each program does it: take a few bits, throw away what is too
    large. ``low`` also throws away the smallest ones, for a column that never happened to show them."""
    seeds = np.asarray(seeds, dtype=np.int64)
    n = high + 1
    bits = {"python": n.bit_length()}.get(family, high.bit_length())
    need = int(length * 2**bits / (n - low) * 1.15) + 12 * 2**bits // (n - low) + 64
    w = _machine(family, seeds, need)[:, :need]
    if family == "numpy":
        v = w & np.uint32(2**bits - 1)
    elif family == "python":
        v = w >> np.uint32(32 - bits)
    elif family == "R":
        v = np.floor(w * 2.3283064365386963e-10 * 65536).astype(np.int64) & (2**bits - 1)
    else:
        v = w >> _U64(64 - bits)
    return _kept(v, (v >= low) & (v <= high), length)
