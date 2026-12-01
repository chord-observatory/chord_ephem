"""Coordinate and velocity routines for CHORD.

The CHORD counterpart of `ch_ephem.coord`, with the routines CHORD needs so far.

Functions
=========

- :py:meth:`get_range_rate`

Constants
=========

- :py:const:`SOLAR_APEX_RADEC`
- :py:const:`SOLAR_SPEED_LSR`
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from caput.astro.skyfield import unix_to_skyfield_time

if TYPE_CHECKING:
    import skyfield.jpllib
    import skyfield.starlib
    import skyfield.vectorlib
    from caput.astro.observer import Observer

    SkyfieldSource = (
        skyfield.starlib.Star
        | skyfield.vectorlib.VectorSum
        | skyfield.jpllib.ChebyshevPosition
    )

del TYPE_CHECKING

SOLAR_APEX_RADEC = (270.9594, 30.0047)
"""Direction of the standard solar motion (ICRS RA, Dec in degrees).

This is RA 18h, Dec +30 deg (B1900), the conventional definition of the kinematic
local standard of rest (LSRK) used in radio astronomy, as in `astropy`'s `LSRK`
frame, converted to ICRS."""

SOLAR_SPEED_LSR = 20.0e3
"""Speed of the standard solar motion with respect to the LSR, in m/s."""


def get_range_rate(
    source: SkyfieldSource,
    date: float | list,
    obs: Observer | None = None,
    frame: str = "barycentric",
) -> float | np.ndarray:
    r"""Calculate rate at which distance between observer and source changes.

    Port of `ch_ephem.coord.get_range_rate`, with an optional LSR frame.

    Parameters
    ----------
    source
        Position(s) on the sky.
    date
        Unix time(s) for which to calculate range rate.
    obs
        An Observer instance to use. If not supplied use `chord`. For many
        calculations changing from this default will make little difference.
    frame
        "barycentric" (default, as `ch_ephem`): the motion of the observer with
        respect to the solar-system barycentre (Earth's orbit and rotation).
        "lsr": with respect to the kinematic local standard of rest, i.e. also the
        standard solar motion (:py:const:`SOLAR_SPEED_LSR` towards
        :py:const:`SOLAR_APEX_RADEC`). Galactic HI velocities are given in this
        frame.

    Returns
    -------
    range_rate
        Rate (in m/s) at which the distance between the observer and source
        changes (i.e., the velocity of observer in direction of source, but
        positive for observer and source moving apart). If either `source`
        or `date` contains multiple entries, `range_rate` will be an array.
        Otherwise, `range_rate` will be a float.

    Notes
    -----
    Only one of `source` and `date` can contain multiple entries.

    This routine uses an :class:`skyfield.positionlib.Apparent` object
    (rather than an :class:`skyfield.positionlib.Astrometric` object) to find
    the velocity of the observatory and the position of the source. This
    accounts for the gravitational deflection and the aberration of light.
    It is unclear if the latter should be taken into account for this Doppler
    shift calculation, but its effects are negligible.

    A line at rest frequency :math:`\nu_0` in `frame` is observed at
    :math:`\nu_0\sqrt{(1-\beta)/(1+\beta)}`, with :math:`\beta` the range
    rate over the speed of light.
    """
    if frame not in ("barycentric", "lsr"):
        raise ValueError(f'frame must be "barycentric" or "lsr", got {frame!r}.')

    if hasattr(source.ra._degrees, "__iter__") and hasattr(date, "__iter__"):
        raise ValueError(
            "Only one of `source` and `date` can contain multiple entries."
        )

    if obs is None:
        from .observers import chord as obs

    # Convert unix times to skyfield times
    date = unix_to_skyfield_time(date)

    # Create skyfield Apparent object of source position seen from observer
    position = obs.skyfield_obs().at(date).observe(source).apparent()

    # Observer velocity vector in ICRS xyz coordinates in units of m/s
    obs_vel_m_per_s = position.velocity.m_per_s

    # Normalized source position vector in ICRS xyz coordinates
    source_pos_m = position.position.m
    source_pos_norm = source_pos_m / np.linalg.norm(source_pos_m, axis=0)

    # Add the motion of the barycentre with respect to the LSR
    if frame == "lsr":
        ra, dec = np.radians(SOLAR_APEX_RADEC)
        apex = np.array(
            [np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)]
        )
        obs_vel_m_per_s = obs_vel_m_per_s + (
            SOLAR_SPEED_LSR * apex.reshape((3,) + (1,) * (obs_vel_m_per_s.ndim - 1))
        )

    # Dot product of observer velocity and source position gives observer
    # velocity in direction of source; flip sign to get range rate (positive
    # for observer and source moving apart)
    return -np.sum(obs_vel_m_per_s.T * source_pos_norm.T, axis=-1)
