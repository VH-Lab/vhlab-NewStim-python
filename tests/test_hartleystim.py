"""hartleystim, against the numbers MATLAB made from the same parameters."""

import json
import os

import numpy as np
import pytest

from vhlab_newstim.stimuli import hartleystim
from vhlab_newstim.stimuli.hartleystim import _rand_state

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'hartleynumbers.json')


@pytest.fixture(scope='module')
def matlab():
    with open(DATA) as handle:
        return json.load(handle)


def seed_state(seed_register=2 ** 31):
    """The state after MATLAB's rand('state',0): each bit is one of the register."""
    j, cache = seed_register, []
    for _ in range(32):
        x = 0
        for _bit in range(53):
            j ^= (j << 13) & 0xFFFFFFFF
            j ^= j >> 17
            j ^= (j << 5) & 0xFFFFFFFF
            x = 2 * x + ((j >> 19) & 1)
        cache.append(x * 2.0 ** -53)
    return cache + [0, 0, 2.0 ** -21]


def test_generator_gives_the_known_numbers():
    # rand('state',0); rand(1,10), as widely published for MATLAB 5 to 7.3
    known = [0.95012928514718, 0.23113851357429, 0.60684258354179, 0.48598246870930,
             0.89129896614890, 0.76209683302739, 0.45646766516834, 0.01850364324822,
             0.82140716429525, 0.44470336435319]
    np.testing.assert_allclose(_rand_state(seed_state()).random(10), known, atol=1e-14)


def test_generator_continues():
    whole = _rand_state(seed_state()).random(100)
    parts = _rand_state(seed_state())
    np.testing.assert_array_equal(np.append(parts.random(37), parts.random(63)), whole)
    assert np.all((whole > 0) & (whole < 1))


def test_hartleynumbers_against_matlab(matlab):
    stim = hartleystim(matlab['Hparams'])
    s, kxv, kyv, order = stim.hartleynumbers(pixels_per_cm=matlab['pixels_per_cm'])
    np.testing.assert_array_equal(order, matlab['ORDER'])
    assert s.size == kxv.size == kyv.size == order.size == 16800
    for ours, key in ((s, 'S'), (kxv, 'KXV'), (kyv, 'KYV')):
        np.testing.assert_array_equal(ours[:3360], matlab[key])


def test_hartleyrange_limits_spatial_frequency():
    p = {'M': 100, 'K_absmax': 2, 'L_absmax': 1, 'sfmax': np.inf, 'distance': 57}
    s, kxv, kyv = hartleystim(p).hartleyrange(pixels_per_cm=20)
    # all but (0,0), columns (KX) in order, with KY fastest, and both signs
    np.testing.assert_array_equal(kxv[:14], [-2] * 3 + [-1] * 3 + [0] * 2 + [1] * 3 + [2] * 3)
    np.testing.assert_array_equal(kyv[:8], [-1, 0, 1, -1, 0, 1, -1, 1])
    np.testing.assert_array_equal(s, [-1] * 14 + [1] * 14)
    # at 57 cm and 20 pixels/cm a degree is 19.9 pixels: KX=1 is 0.199 cycles/degree
    p['sfmax'] = 0.25
    stim = hartleystim({**p, 'reps': 3})
    s, kxv, kyv = stim.hartleyrange(pixels_per_cm=20)
    assert set(zip(kxv.tolist(), kyv.tolist())) == {(-1, 0), (1, 0), (0, -1), (0, 1)}
    assert stim.numframes(pixels_per_cm=20) == 24
    # the scale of the monitor changes which are shown
    assert stim.numframes(pixels_per_cm=10) > 24


def test_parameters_are_copied(matlab):
    p = {'M': 100, 'rect': [0, 0, 1, 1]}
    stim = hartleystim(p)
    stim.getparameters()['rect'][0] = 5
    p['rect'][1] = 5
    assert stim.getparameters() == {'M': 100, 'rect': [0, 0, 1, 1]}


def test_other_random_states_are_refused(matlab):
    stim = hartleystim({**matlab['Hparams'], 'randState': [0.5] * 625})
    with pytest.raises(ValueError, match='35 elements'):
        stim.hartleynumbers(pixels_per_cm=20)
