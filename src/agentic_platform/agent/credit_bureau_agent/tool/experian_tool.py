"""Experian India Credit Bureau Tool.

Simulates API integration with Experian India. In production, this would
connect to Experian's Bureau Connect API or Hunter Fraud Check.

Experian Score Range: 300-900 (higher is better)
Experian also provides:
- Fraud Shield alerts
- Income Estimator
- Affordability Index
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

EXPERIAN_SCORE_VERSION = "EXPERIAN_INDIA_V3.1"


def _classify_score(score: int) -> ScoreRange:
    """Classify Experian score into range buckets."""
    if score == -1:
        return ScoreRange.NO_HISTORY
    elif score >= 750:
        return ScoreRange.EXCELLENT
    elif score >= 700:
        return ScoreRange.GOOD
    elif score >= 650:
        return ScoreRange.FAIR
    elif score >= 550:
        return ScoreRange.POOR
    else:
        return ScoreRange.VERY_POOR


def _generate_deterministic_seed(pan: str) -> int:
    """Generate a deterministic seed from PAN for consistent simulated data."""
    return int(hashlib.md5(pan.encode()).hexdigest()[:8], 16) + 42  # nosec B324


def _generate_sample_accounts(seed: int, num_accounts: int) -> list[CreditAccount]:
    """Generate realistic sample credit accounts for Experian report."""
    rng = random.Random(seed)
    institutions = [
        "HDFC BANK LTD", "ICICI BANK LTD", "STATE BANK OF INDIA",
        "AXIS BANK LTD", "YES BANK LTD", "INDUSIND BANK",
        "BAJAJ FINANCE LTD", "TATA CAPITAL FINANCIAL SERVICES",
        "MAHINDRA AND MAHINDRA FINANCIAL", "SHRIRAM TRANSPORT FINANCE",
        "L&T FINANCE", "ADITYA BIRLA FINANCE", "PIRAMAL CAPITAL",
        "SUNDARAM FINANCE", "CHOLAMANDALAM INVESTMENT"
    ]
    
    accounts = []
    for i in range(num_accounts):
        account_type = rng.choice(list(AccountType))
        status = rng.choices(
            [AccountStatus.ACTIVE, AccountStatus.CLOSED, AccountStatus.SETTLED, AccountStatus.WRITTEN_OFF],
            weights=[0.55, 0.30, 0.10, 0.05]
        )[0]
        
        opened = date.today() - timedelta(days=rng.randint(120, 3000))
        closed = None
        if status in (AccountStatus.CLOSED, AccountStatus.SETTLED):
            closed = opened + timedelta(days=rng.randint(300, 2000))
            if closed > date.today():
                closed = date.today() - timedelta(days=rng.randint(15, 200))
        
        sanctioned = rng.choice([25000, 75000, 150000, 300000, 750000, 1500000, 3500000, 7500000])
        current_balance = 0 if status != AccountStatus.ACTIVE else rng.uniform(0.05, 0.85) * sanctioned
        overdue = rng.choices([0, rng.uniform(500, 75000)], weights=[0.82, 0.18])[0] if status == AccountStatus.ACTIVE else 0
        
        # DPD history
        dpd_history = []
        for _ in range(24):
            dpd = rng.choices(
                ["000", "XXX", "030", "060", "090", "120", "180"],
                weights=[0.78, 0.08, 0.06, 0.03, 0.02, 0.02, 0.01]
            )[0]
            dpd_history.append(dpd)
        
        highest_dpd_12 = max([int(d) for d in dpd_history[:12] if d.isdigit()] or [0])
        highest_dpd_24 = max([int(d) for d in dpd_history if d.isdigit()] or [0])
        
        write_off_amount = None
        if status == AccountStatus.WRITTEN_OFF:
            write_off_amount = rng.uniform(0.5, 1.0) * sanctioned
        
        accounts.append(CreditAccount(
            account_number_masked=f"XXXX{rng.randint(1000, 9999)}",
            institution_name=rng.choice(institutions),
            account_type=account_type,
            ownership=rng.choices(["Individual", "Joint", "Guarantor"], weights=[0.85, 0.10, 0.05])[0],
            status=status,
            opened_date=opened,
            closed_date=closed,
            sanctioned_amount=sanctioned,
            current_balance=round(current_balance, 2),
            overdue_amount=round(overdue, 2),
            emi_amount=round(sanctioned / rng.randint(12, 72), 2) if status == AccountStatus.ACTIVE else None,
            last_payment_date=date.today() - timedelta(days=rng.randint(1, 60)) if status == AccountStatus.ACTIVE else closed,
            dpd_history=dpd_history,
            highest_dpd_last_12_months=highest_dpd_12,
            highest_dpd_last_24_months=highest_dpd_24,
            write_off_amount=round(write_off_amount, 2) if write_off_amount else None,
        ))
    
    return accounts


def _generate_enquiries(seed: int, num_enquiries: int) -> list[EnquiryRecord]:
    """Generate sample enquiry records for Experian."""
    rng = random.Random(seed + 200)
    institutions = [
        "SBI CARDS AND PAYMENT SERVICES", "HDFC BANK", "BAJAJ FINSERV",
        "ICICI BANK", "FULLERTON INDIA", "HOME CREDIT INDIA",
        "CAPITAL FIRST", "IIFL FINANCE"
    ]
    purposes = [
        "Personal Loan", "Credit Card", "Home Loan",
        "Business Loan", "Consumer Durable Loan", "Two Wheeler Loan"
    ]
    
    enquiries = []
    for _ in range(num_enquiries):
        enquiries.append(EnquiryRecord(
            enquiry_date=date.today() - timedelta(days=rng.randint(1, 180)),
            institution_name=rng.choice(institutions),
            enquiry_purpose=rng.choice(purposes),
            enquiry_amount=rng.choice([25000, 75000, 150000, 300000, 500000, 1000000, None])
        ))
    
    return sorted(enquiries, key=lambda x: x.enquiry_date, reverse=True)


def pull_experian_report(
    applicant: ApplicantIdentity,
    purpose: str = "LOAN_APPLICATION",
    consent_id: Optional[str] = None,
) -> BureauReport:
    """
    Pull a credit report from Experian India.

    In production, this would call Experian's Bureau Connect API with:
    - Client credentials (client_id, client_secret, access token)
    - Applicant PII (name, DOB, PAN, address)
    - Consent details and purpose code
    - Product type (e.g., EXP_BUR_SCORE, EXP_FRAUD_SHIELD)

    Args:
        applicant: Applicant identity details
        purpose: Purpose of the credit pull
        consent_id: Digital consent reference

    Returns:
        BureauReport with Experian score and account details
    """
    logger.info(f"Pulling Experian report for PAN: {applicant.pan_number[:4]}XXXXXX")
    
    seed = _generate_deterministic_seed(applicant.pan_number)
    rng = random.Random(seed)
    
    # Experian score generation (slightly different distribution than CIBIL)
    score = rng.choices(
        [rng.randint(755, 900), rng.randint(700, 754), rng.randint(650, 699),
         rng.randint(550, 649), rng.randint(300, 549), -1],
        weights=[0.30, 0.28, 0.22, 0.10, 0.05, 0.05]
    )[0]
    
    score_range = _classify_score(score)
    
    factors_map = {
        ScoreRange.EXCELLENT: [
            "Consistent on-time payments across all accounts",
            "Low utilization on revolving credit",
            "Healthy mix of secured and unsecured credit",
            "No derogatory marks"
        ],
        ScoreRange.GOOD: [
            "Mostly on-time payments with rare delays",
            "Moderate credit utilization",
            "Credit history length is adequate"
        ],
        ScoreRange.FAIR: [
            "Occasional payment delays noted",
            "Higher than optimal credit utilization",
            "Recent credit enquiry activity"
        ],
        ScoreRange.POOR: [
            "Multiple late payments or defaults",
            "High debt-to-income indicators",
            "Settled accounts in history"
        ],
        ScoreRange.VERY_POOR: [
            "Write-offs or settlements present",
            "Severe and prolonged delinquency",
            "Possible legal/recovery actions"
        ],
        ScoreRange.NO_HISTORY: [
            "Insufficient credit information",
            "New to credit system"
        ]
    }
    
    num_accounts = rng.randint(1, 10) if score != -1 else 0
    num_enquiries = rng.randint(1, 6)
    
    accounts = _generate_sample_accounts(seed, num_accounts)
    enquiries = _generate_enquiries(seed, num_enquiries)
    
    # Build summary
    active_accounts = [a for a in accounts if a.status == AccountStatus.ACTIVE]
    closed_accounts = [a for a in accounts if a.status == AccountStatus.CLOSED]
    overdue_accounts = [a for a in active_accounts if a.overdue_amount > 0]
    written_off = [a for a in accounts if a.status == AccountStatus.WRITTEN_OFF]
    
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
    
    # Experian-specific alerts (including Fraud Shield indicators)
    alerts = []
    if len(written_off) > 0:
        alerts.append("EXPERIAN_FRAUD_SHIELD:WRITE_OFF_HISTORY")
    if enquiries_30 > 4:
        alerts.append("EXPERIAN_FRAUD_SHIELD:ENQUIRY_BURST")
    if summary.max_dpd_last_12_months >= 90:
        alerts.append("EXPERIAN_ALERT:SEVERE_DELINQUENCY")
    if any(a.ownership == "Guarantor" for a in accounts):
        alerts.append("EXPERIAN_NOTE:GUARANTOR_EXPOSURE")
    
    bureau_score = BureauScore(
        bureau=BureauType.EXPERIAN,
        score=score,
        score_range=score_range,
        score_date=date.today(),
        version=EXPERIAN_SCORE_VERSION,
        factors=factors_map.get(score_range, [])
    )
    
    report = BureauReport(
        bureau=BureauType.EXPERIAN,
        report_id=f"EXP-{uuid4().hex[:12].upper()}",
        pull_timestamp=datetime.now(),
        applicant=applicant,
        score=bureau_score,
        summary=summary,
        accounts=accounts,
        enquiries=enquiries,
        alerts=alerts,
        success=True
    )
    
    logger.info(f"Experian report pulled successfully. Score: {score}, Accounts: {len(accounts)}")
    return report
