import numpy as np
import pytest

from chord_ephem import coord, sources
from chord_ephem.observers import chord

# Transit of Tau A at CHORD on 2026-11-06 (UNIX time)
TAU_A_TRANSIT_1106 = 1793961119.885664


def _cos_apex(source):
    """Cosine of the angle between a source and the solar apex."""
    ra, dec = np.radians(coord.SOLAR_APEX_RADEC)
    ras, decs = source.ra.radians, source.dec.radians
    return np.sin(dec) * np.sin(decs) + np.cos(dec) * np.cos(decs) * np.cos(ra - ras)


def test_range_rate_size():
    # Earth's orbit (~30 km/s) and rotation (~0.3 km/s) bound the barycentric rate
    rr = coord.get_range_rate(sources.TauA, TAU_A_TRANSIT_1106)
    assert np.isscalar(rr) or np.ndim(rr) == 0
    assert abs(rr) < 31e3


def test_range_rate_lsr():
    # The LSR frame adds the standard solar motion along the line of sight (the
    # code uses the apparent direction, so aberration changes it by < 5 m/s)
    for src in (sources.TauA, sources.CygA, sources.CasA):
        bary = coord.get_range_rate(src, TAU_A_TRANSIT_1106)
        lsr = coord.get_range_rate(src, TAU_A_TRANSIT_1106, frame="lsr")
        assert lsr - bary == pytest.approx(
            -coord.SOLAR_SPEED_LSR * _cos_apex(src), abs=5.0
        )


def test_range_rate_tau_a_1106():
    # v_LSR correction towards Tau A at its transit on 2026-11-06: +7.0 km/s,
    # which puts the local HI absorption in 1420.312 and 1420.508 MHz
    rr = coord.get_range_rate(sources.TauA, TAU_A_TRANSIT_1106, frame="lsr")
    assert -rr / 1e3 == pytest.approx(7.0, abs=0.1)


def test_range_rate_vs_astropy():
    astropy = pytest.importorskip("astropy")
    import astropy.units as u
    from astropy.coordinates import EarthLocation, SkyCoord
    from astropy.time import Time

    loc = EarthLocation(
        lat=chord.latitude * u.deg,
        lon=chord.longitude * u.deg,
        height=chord.altitude * u.m,
    )
    for src in (sources.TauA, sources.CygA, sources.CasA):
        d = SkyCoord(ra=src.ra.degrees * u.deg, dec=src.dec.degrees * u.deg)
        v = d.radial_velocity_correction(
            "barycentric", obstime=Time(TAU_A_TRANSIT_1106, format="unix"), location=loc
        )
        rr = coord.get_range_rate(src, TAU_A_TRANSIT_1106)
        assert -rr == pytest.approx(v.to_value(u.m / u.s), abs=10.0)
    del astropy


def test_range_rate_many_dates():
    dates = TAU_A_TRANSIT_1106 + np.array([0.0, 86400.0 * 91, 86400.0 * 182])
    rr = coord.get_range_rate(sources.TauA, dates, frame="lsr")
    assert rr.shape == (3,)
    for t, r in zip(dates, rr):
        assert r == pytest.approx(
            coord.get_range_rate(sources.TauA, t, frame="lsr"), abs=1e-3
        )
    # Half a year apart, Earth's orbital velocity along the line of sight changes sign
    assert abs(rr[0] - rr[2]) > 30e3


def test_range_rate_bad_frame():
    with pytest.raises(ValueError, match="frame"):
        coord.get_range_rate(sources.TauA, TAU_A_TRANSIT_1106, frame="topocentric")
