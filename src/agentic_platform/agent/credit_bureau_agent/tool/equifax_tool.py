"""Equifax India Credit Bureau Tool.

Simulates API integration with Equifax India (formerly known as Equifax
Credit Information Services Pvt Ltd). In production, this would connect
to Equifax India's Credit Report API.

Equifax India Score Range: 1-999 (higher is better)
Note: Equifax India uses a different score range than other Indian bureaus.
- 800+ : Excellent
- 700-799: Good
- 600-699: Fair
- 400-599: Poor
- 1-399: Very Poor
- -1: No credit history
"""

import logging
import hashlib
import random
from datetime import date, datetime, timedelta
from typing import Optional
from uuid import uuid4

from agentic_platform.agent.credit_bureau_agent.tool.bureau_models import (
    ApplicantIdentity,
    BureauType,
    BureauReport,
    BureauScore,
    BureauSummary,
    CreditAccount,
    EnquiryRecord,
    AccountType,
    AccountStatus,
    ScoreRange,
)

logger = logging.getLogger(__name__)

EQUIFAX_SCORE_VERSION = "EQUIFAX_INDIA_SCORE_V3.0"


def _classify_score(score: int) -> ScoreRange:
    """Classify Equifax India score into range buckets.
    
    Note: Equifax India uses 1-999 range unlike other bureaus (300-900).
    """
    if score == -1:
        return ScoreRange.NO_HISTORY
    elif score >= 800:
        return ScoreRange.EXCELLENT
    elif score >= 700:
        return ScoreRange.GOOD
    elif score >= 600:
        return ScoreRange.FAIR
    elif score >= 400:
        return ScoreRange.POOR
    else:
        return ScoreRange.VERY_POOR


def _normalize_score_to_300_900(equifax_score: int) -> int:
    """Normalize Equifax 1-999 score to standard 300-900 range for comparison.
    
    This allows lending solutions to compare scores across bureaus.
    """
    if equifax_score == -1:
        return -1
    # Linear mapping: 1-999 -> 300-900
    normalized = 300 + ((equifax_score - 1) / 998) * 600
    return round(normalized)


def _generate_deterministic_seed(pan: str) -> int:
    """Generate a deterministic seed from PAN for consistent simulated data."""
    return int(hashlib.md5(pan.encode()).hexdigest()[:8], 16) + 173  # nosec B324


def _generate_sample_accounts(seed: int, num_accounts: int) -> list[CreditAccount]:
    """Generate realistic sample credit accounts for Equifax report."""
    rng = random.Random(seed)
    institutions = [
        "STATE BANK OF INDIA", "HDFC BANK", "ICICI BANK",
        "AXIS BANK", "PUNJAB NATIONAL BANK", "BANK OF BARODA",
        "CANARA BANK", "UNION BANK OF INDIA", "INDIAN BANK",
        "IDBI BANK", "KOTAK MAHINDRA BANK", "YES BANK",
        "FEDERAL BANK", "SOUTH INDIAN BANK", "KARUR VYSYA BANK",
        "CITY UNION BANK", "HDFC LTD", "LIC HOUSING FINANCE",
        "PNB HOUSING FINANCE", "BAJAJ HOUSING FINANCE"
    ]
    
    accounts = []
    for i in range(num_accounts):
        account_type = rng.choice(list(AccountType))
        status = rng.choices(
            [AccountStatus.ACTIVE, AccountStatus.CLOSED, AccountStatus.SETTLED,
             AccountStatus.WRITTEN_OFF, AccountStatus.RESTRUCTURED],
            weights=[0.50, 0.30, 0.08, 0.07, 0.05]
        )[0]
        
        opened = date.today() - timedelta(days=rng.randint(150, 3500))
        closed = None
        if status in (AccountStatus.CLOSED, AccountStatus.SETTLED):
            closed = opened + timedelta(days=rng.randint(365, 2500))
            if closed > date.today():
                closed = date.today() - timedelta(days=rng.randint(20, 150))
        
        sanctioned = rng.choice([30000, 75000, 150000, 300000, 500000, 1000000, 2500000, 5000000, 10000000])
        current_balance = 0 if status != AccountStatus.ACTIVE else rng.uniform(0.05, 0.90) * sanctioned
        overdue = rng.choices([0, rng.uniform(1000, 100000)], weights=[0.83, 0.17])[0] if status == AccountStatus.ACTIVE else 0
        
        # DPD history
        dpd_history = []
        for _ in range(24):
            dpd = rng.choices(
                ["000", "XXX", "030", "060", "090", "120", "150", "180"],
                weights=[0.76, 0.09, 0.05, 0.03, 0.03, 0.02, 0.01, 0.01]
            )[0]
            dpd_history.append(dpd)
        
        highest_dpd_12 = max([int(d) for d in dpd_history[:12] if d.isdigit()] or [0])
        highest_dpd_24 = max([int(d) for d in dpd_history if d.isdigit()] or [0])
        
        write_off_amount = None
        suit_filed = None
        if status == AccountStatus.WRITTEN_OFF:
            write_off_amount = rng.uniform(0.4, 1.0) * sanctioned
            suit_filed = rng.choices(["Suit Filed", "Wilful Defaulter", None], weights=[0.3, 0.1, 0.6])[0]
        
        accounts.append(CreditAccount(
            account_number_masked=f"XXXX{rng.randint(1000, 9999)}",
            institution_name=rng.choice(institutions),
            account_type=account_type,
            ownership=rng.choices(["Individual", "Joint", "Guarantor"], weights=[0.80, 0.15, 0.05])[0],
            status=status,
            opened_date=opened,
            closed_date=closed,
            sanctioned_amount=sanctioned,
            current_balance=round(current_balance, 2),
            overdue_amount=round(overdue, 2),
            emi_amount=round(sanctioned / rng.randint(12, 84), 2) if status == AccountStatus.ACTIVE else None,
            last_payment_date=date.today() - timedelta(days=rng.randint(1, 50)) if status == AccountStatus.ACTIVE else closed,
            dpd_history=dpd_history,
            highest_dpd_last_12_months=highest_dpd_12,
            highest_dpd_last_24_months=highest_dpd_24,
            write_off_amount=round(write_off_amount, 2) if write_off_amount else None,
            suit_filed_status=suit_filed,
        ))
    
    return accounts


def _generate_enquiries(seed: int, num_enquiries: int) -> list[EnquiryRecord]:
    """Generate sample enquiry records for Equifax."""
    rng = random.Random(seed + 400)
    institutions = [
        "SBI", "HDFC BANK", "ICICI BANK", "AXIS BANK",
        "KOTAK MAHINDRA BANK", "LIC HOUSING FINANCE",
        "HDFC LTD", "PNB HOUSING", "TATA CAPITAL"
    ]
    purposes = [
        "Home Loan", "Personal Loan", "Credit Card",
        "Auto Loan", "Business Loan", "Loan Against Property",
        "Education Loan", "Overdraft"
    ]
    
    enquiries = []
    for _ in range(num_enquiries):
        enquiries.append(EnquiryRecord(
            enquiry_date=date.today() - timedelta(days=rng.randint(1, 180)),
            institution_name=rng.choice(institutions),
            enquiry_purpose=rng.choice(purposes),
            enquiry_amount=rng.choice([100000, 250000, 500000, 1000000, 2500000, 5000000, None])
        ))
    
    return sorted(enquiries, key=lambda x: x.enquiry_date, reverse=True)


def pull_equifax_report(
    applicant: ApplicantIdentity,
    purpose: str = "LOAN_APPLICATION",
    consent_id: Optional[str] = None,
) -> BureauReport:
    """
    Pull a credit report from Equifax India.

    In production, this would call Equifax India's Credit Report API with:
    - Member ID and security credentials (certificate-based)
    - Applicant KYC details (PAN, name, DOB, address)
    - Product type (Consumer Hit, Commercial Hit, etc.)
    - Consent details as per RBI guidelines

    Equifax India Specialties:
    - Strong commercial/business credit data
    - Telecoms payment data integration
    - Utility payment history
    - Restructured account tracking

    Args:
        applicant: Applicant identity details
        purpose: Purpose of the credit pull
        consent_id: Digital consent reference

    Returns:
        BureauReport with Equifax score and account details
    """
    logger.info(f"Pulling Equifax India report for PAN: {applicant.pan_number[:4]}XXXXXX")
    
    seed = _generate_deterministic_seed(applicant.pan_number)
    rng = random.Random(seed)
    
    # Equifax uses 1-999 range
    score = rng.choices(
        [rng.randint(800, 999), rng.randint(700, 799), rng.randint(600, 699),
         rng.randint(400, 599), rng.randint(1, 399), -1],
        weights=[0.32, 0.26, 0.20, 0.12, 0.05, 0.05]
    )[0]
    
    score_range = _classify_score(score)
    
    factors_map = {
        ScoreRange.EXCELLENT: [
            "Strong payment history across all obligations",
            "Low credit utilization and balanced portfolio",
            "Long credit history with no derogatory marks",
            "Stable borrowing pattern"
        ],
        ScoreRange.GOOD: [
            "Generally positive payment track record",
            "Manageable debt levels",
            "Good credit mix with adequate history"
        ],
        ScoreRange.FAIR: [
            "Intermittent payment delays observed",
            "Elevated credit utilization on some accounts",
            "Growing enquiry activity"
        ],
        ScoreRange.POOR: [
            "Frequent payment defaults",
            "Restructured accounts in history",
            "High debt burden relative to profile"
        ],
        ScoreRange.VERY_POOR: [
            "Accounts under legal recovery",
            "Multiple write-offs or willful default flags",
            "Systemic non-payment across accounts"
        ],
        ScoreRange.NO_HISTORY: [
            "No credit footprint found in Equifax database",
            "New entrant to formal credit system"
        ]
    }
    
    num_accounts = rng.randint(2, 9) if score != -1 else 0
    num_enquiries = rng.randint(1, 5)
    
    accounts = _generate_sample_accounts(seed, num_accounts)
    enquiries = _generate_enquiries(seed, num_enquiries)
    
    # Build summary
    active_accounts = [a for a in accounts if a.status == AccountStatus.ACTIVE]
    closed_accounts = [a for a in accounts if a.status == AccountStatus.CLOSED]
    overdue_accounts = [a for a in active_accounts if a.overdue_amount > 0]
    written_off = [a for a in accounts if a.status == AccountStatus.WRITTEN_OFF]
    restructured = [a for a in accounts if a.status == AccountStatus.RESTRUCTURED]
    
    total_outstanding = sum(a.current_balance for a in active_accounts)
    total_overdue = sum(a.overdue_amount for a in active_accounts)
    
    secured_types = {AccountType.HOME_LOAN, AccountType.AUTO_LOAN, AccountType.GOLD_LOAN, AccountType.TWO_WHEELER_LOAN}
    secured_outstanding = sum(a.current_balance for a in active_accounts if a.account_type in secured_types)
    unsecured_outstanding = total_outstanding - secured_outstanding
    
    enquiries_30 = len([e for e in enquiries if (date.today() - e.enquiry_date).days <= 30])
    enquiries_90 = len([e for e in enquiries if (date.today() - e.enquiry_date).days <= 90])
    enquiries_180 = len([e for e in enquiries if (date.today() - e.enquiry_date).days <= 180])
    
    oldest_account_months = 0
    if accounts:
        oldest = min(a.opened_date for a in accounts)
        oldest_account_months = (date.today() - oldest).days // 30
    
    summary = BureauSummary(
        total_accounts=len(accounts),
        active_accounts=len(active_accounts),
        closed_accounts=len(closed_accounts),
        overdue_accounts=len(overdue_accounts),
        written_off_accounts=len(written_off),
        total_outstanding=round(total_outstanding, 2),
        total_overdue=round(total_overdue, 2),
        total_sanctioned=sum(a.sanctioned_amount for a in accounts),
        secured_outstanding=round(secured_outstanding, 2),
        unsecured_outstanding=round(unsecured_outstanding, 2),
        oldest_account_age_months=oldest_account_months,
        enquiries_last_30_days=enquiries_30,
        enquiries_last_90_days=enquiries_90,
        enquiries_last_6_months=enquiries_180,
        max_dpd_last_12_months=max([a.highest_dpd_last_12_months for a in accounts] or [0]),
        max_dpd_last_24_months=max([a.highest_dpd_last_24_months for a in accounts] or [0]),
    )
    
    # Equifax-specific alerts
    alerts = []
    if len(written_off) > 0:
        alerts.append("EQUIFAX_ALERT:WRITE_OFF_PRESENT")
    if len(restructured) > 0:
        alerts.append("EQUIFAX_ALERT:RESTRUCTURED_ACCOUNTS")
    if any(a.suit_filed_status == "Wilful Defaulter" for a in accounts):
        alerts.append("EQUIFAX_CRITICAL:WILFUL_DEFAULTER_FLAG")
    if any(a.suit_filed_status == "Suit Filed" for a in accounts):
        alerts.append("EQUIFAX_ALERT:LEGAL_SUIT_FILED")
    if enquiries_30 > 3:
        alerts.append("EQUIFAX_ALERT:EXCESSIVE_RECENT_ENQUIRIES")
    if summary.max_dpd_last_12_months >= 90:
        alerts.append("EQUIFAX_ALERT:NPA_RISK_DPD_90_PLUS")
    
    bureau_score = BureauScore(
        bureau=BureauType.EQUIFAX,
        score=score,
        score_range=score_range,
        score_date=date.today(),
        version=EQUIFAX_SCORE_VERSION,
        factors=factors_map.get(score_range, [])
    )
    
    report = BureauReport(
        bureau=BureauType.EQUIFAX,
        report_id=f"EQFX-{uuid4().hex[:12].upper()}",
        pull_timestamp=datetime.now(),
        applicant=applicant,
        score=bureau_score,
        summary=summary,
        accounts=accounts,
        enquiries=enquiries,
        alerts=alerts,
        success=True,
        raw_response={
            "equifax_native_score": score,
            "normalized_score_300_900": _normalize_score_to_300_900(score),
            "score_version": EQUIFAX_SCORE_VERSION,
            "restructured_accounts_count": len(restructured),
        }
    )
    
    logger.info(f"Equifax India report pulled successfully. Score: {score} (normalized: {_normalize_score_to_300_900(score)}), Accounts: {len(accounts)}")
    return report
