"""
Discharge limits used for compliance checks.

CPCB General Standards for Discharge of Environmental Pollutants, Part A
(Environment (Protection) Rules, 1986, Schedule VI) - discharge into inland
surface water. Tamil Nadu Pollution Control Board consent orders build on these
general standards; industry-specific consent conditions may be stricter and can
be set per deployment through environment variables (see config.py).
"""

CPCB_LIMITS = {
    "cod": 250.0,   # mg/L
    "bod": 30.0,    # mg/L, 3 days at 27 C
    "tss": 100.0,   # mg/L
    "ph_min": 5.5,
    "ph_max": 9.0,
}
