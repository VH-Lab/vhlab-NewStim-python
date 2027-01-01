"""The Hartley subspace stimulus of Ringach et al. 1997, as it is read back.

MATLAB equivalent: ``Stimuli/@hartleystim`` in vhlab-NewStim-matlab
"""

import copy

import numpy as np
from vlt.stats.pseudorandomorder import pseudorandomorder

__all__ = ['hartleystim']


class _rand_state:
    """The random generator MATLAB uses after ``rand('state', state)``.

    MATLAB equivalent: none; it is built into MATLAB, where it was the default
    before version 7.4. It is Marsaglia's subtract-with-borrow generator with
    a cache of 32 numbers, whose results have their 52 fraction bits combined
    by exclusive-or with those of a shift register generator.

    The 35-element state consists of the 32 cached numbers, the borrow, the
    position in the cache and the register.
    """

    def __init__(self, state):
        state = [float(v) for v in np.ravel(state)]
        if len(state) != 35:
            raise ValueError(
                'randState must have the 35 elements of MATLAB\'s rand(\'state\'); '
                'it has %d.' % len(state))
        # integers, in units of 2^-53, keep the subtraction exact
        self._cache = [round(v * 2 ** 53) for v in state[:32]]
        self._borrow = 1 if state[32] else 0
        self._position = int(state[33]) % 32
        self._register = round(state[34] * 2 ** 52)

    def random(self, n):
        """The next N numbers, as MATLAB's ``rand(1,n)`` returns them."""
        z, i, borrow, j = self._cache, self._position, self._borrow, self._register
        fractions = np.empty(n, dtype=np.uint64)
        numbers = np.empty(n, dtype=float)
        for k in range(n):
            x = z[(i + 20) % 32] - z[(i + 5) % 32] - borrow
            borrow = 1 if x < 0 else 0
            x += borrow << 53
            z[i] = x
            i = (i + 1) % 32
            previous = j
            j ^= (j << 13) & 0xFFFFFFFF
            j ^= j >> 17
            j ^= (j << 5) & 0xFFFFFFFF
            numbers[k] = x
            fractions[k] = ((j & 0xFFFFF) << 32) | previous
        self._position, self._borrow, self._register = i, borrow, j
        numbers *= 2.0 ** -53
        return (numbers.view(np.uint64) ^ fractions).view(float)


class hartleystim:
    """A Hartley stimulus, made from its parameters.

    MATLAB equivalent: ``hartleystim``

    It answers what was shown; it cannot show anything. Only the parameters
    that the methods use have to be present.

    Args:
        Hparams: A dict of the parameters, with the MATLAB names. See the help
            of MATLAB's ``hartleystim``.
    """

    def __init__(self, Hparams):
        self.Hparams = copy.deepcopy(dict(Hparams))

    def getparameters(self):
        """The parameters of the stimulus, as a dict.

        MATLAB equivalent: ``hartleystim/getparameters``
        """
        return copy.deepcopy(self.Hparams)

    def hartleyrange(self, *, pixels_per_cm):
        """The values of S, KX and KY that are shown, each once.

        MATLAB equivalent: ``hartleystim/hartleyrange``

        They are all combinations of -K_absmax..K_absmax and
        -L_absmax..L_absmax with a spatial frequency above 0 and not above
        sfmax, each with both signs.

        Args:
            pixels_per_cm: The scale of the monitor that showed the stimulus.
                MATLAB reads it from NewStimGlobals. It decides which spatial
                frequencies are left out and it is not one of the stimulus
                parameters, so a wrong value gives a wrong sequence.

        Returns:
            ``(s, kxv, kyv)``, three arrays of integers.
        """
        Hp = self.Hparams
        kxv = np.arange(-Hp['K_absmax'], Hp['K_absmax'] + 1).astype(int)
        kyv = np.arange(-Hp['L_absmax'], Hp['L_absmax'] + 1).astype(int)
        kx_mesh, ky_mesh = np.meshgrid(kxv, kyv)
        F = np.sqrt(kx_mesh ** 2 + ky_mesh ** 2) / Hp['M']  # cycles per pixel
        pixels_per_degree = pixels_per_cm * Hp['distance'] * np.tan(np.pi / 180)
        F_ = F * pixels_per_degree  # cycles per degree of visual angle

        # MATLAB's find goes down the columns
        J, I = np.nonzero(((F_ <= Hp['sfmax']) & (F_ > 0)).T)
        s = np.repeat([-1, 1], I.size)
        return s, np.tile(kxv[J], 2), np.tile(kyv[I], 2)

    def hartleynumbers(self, *, pixels_per_cm):
        """The Hartley numbers of every frame, in the order they were shown.

        MATLAB equivalent: ``hartleystim/hartleynumbers``

        Args:
            pixels_per_cm: See :meth:`hartleyrange`.

        Returns:
            ``(s, kxv, kyv, order)``, four arrays of integers with one entry
            for each frame. ``order`` is the number of the stimulus in the
            result of :meth:`hartleyrange`, counted from 1.
        """
        s, kxv, kyv = self.hartleyrange(pixels_per_cm=pixels_per_cm)
        order = pseudorandomorder(
            s.size, int(self.Hparams['reps']), _rand_state(self.Hparams['randState']))
        return s[order - 1], kxv[order - 1], kyv[order - 1], order

    def numframes(self, *, pixels_per_cm):
        """The number of frames of the stimulus.

        MATLAB equivalent: ``hartleystim/numframes``

        Args:
            pixels_per_cm: See :meth:`hartleyrange`.
        """
        return int(self.Hparams['reps']) * self.hartleyrange(pixels_per_cm=pixels_per_cm)[0].size
