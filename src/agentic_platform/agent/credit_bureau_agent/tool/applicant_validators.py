"""Applicant identity validators for the Credit Bureau Agent.

Lightweight validation helpers used before invoking bureau APIs.
These prevent expensive bureau pulls when the inputs are obviously
malformed.
"""

import re
from datetime import date


# --- Constants -------------------------------------------------------------

PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
MOBILE_REGEX = re.compile(r"^\d{10}$")
PIN_REGEX = re.compile(r"^\d{6}$")


def validate_pan(pan: str) -> bool:
    """Validate an Indian PAN (Permanent Account Number).

    A PAN is exactly 10 characters: 5 letters, 4 digits, 1 letter.
    """
    if not pan:
        return False
    return bool(PAN_REGEX.match(pan.upper()))


def validate_mobile(mobile: str) -> bool:
    """Validate an Indian 10-digit mobile number.

    Accepts only the bare 10-digit form. Callers are expected to strip
    +91 / 91 / leading 0 before passing the value in.
    """
    if not mobile:
        return False
    return bool(MOBILE_REGEX.match(mobile))


def validate_pin_code(pin: str) -> bool:
    """Validate an Indian 6-digit postal PIN code."""
    if not pin:
        return False
    return bool(PIN_REGEX.match(pin))


def validate_age(date_of_birth: date, min_age: int = 18, max_age: int = 75) -> bool:
    """Check whether the applicant's age is within lending bounds.

    Most Indian retail lenders require the applicant to be between 18
    and 75 years old at the time of application.

    The age is computed as completed years on ``date.today()``, so an
    applicant whose birthday has not yet occurred this year is counted
    as one year younger.
    """
    today = date.today()
    age = today.year - date_of_birth.year
    # Subtract a year if the applicant's birthday has not occurred yet this year.
    if (today.month, today.day) < (date_of_birth.month, date_of_birth.day):
        age -= 1
    return min_age <= age <= max_age


def validate_aadhaar_last_4(last_4: str) -> bool:
    """Validate the last 4 digits of an Aadhaar number.

    We never accept the full 12-digit Aadhaar; bureaus only need the
    last 4 digits for matching.
    """
    if not last_4:
        return False
    return len(last_4) == 4 and last_4.isdigit()
