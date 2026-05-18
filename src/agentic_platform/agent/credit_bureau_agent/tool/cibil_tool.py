"""CIBIL (TransUnion CIBIL) Credit Bureau Tool.

Simulates API integration with TransUnion CIBIL, India's oldest and most
widely used credit bureau. In production, this would connect to the
CIBIL Connect API or TU CIBIL Bureau Integration Gateway.

CIBIL Score Range: 300-900 (higher is better)
- 750+ : Excellent
- 700-749: Good
- 650-699: Fair
- 550-649: Poor
- 300-549: Very Poor
- -1: No credit history (NH/New to Credit)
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

# CIBIL Score Version
CIBIL_SCORE_VERSION = "CIBIL_TRANSUNION_4.0"


def _classify_score(score: int) -> ScoreRange:
    """Classify CIBIL score into range buckets."""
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
    return int(hashlib.md5(pan.encode()).hexdigest()[:8], 16)  # nosec B324


def _generate_sample_accounts(seed: int, num_accounts: int) -> list[CreditAccount]:
    """Generate realistic sample credit accounts based on seed."""
    rng = random.Random(seed)
    institutions = [
        "STATE BANK OF INDIA", "HDFC BANK", "ICICI BANK", "AXIS BANK",
        "KOTAK MAHINDRA BANK", "BAJAJ FINSERV", "TATA CAPITAL",
        "PUNJAB NATIONAL BANK", "BANK OF BARODA", "IDFC FIRST BANK",
        "UNION BANK OF INDIA", "CANARA BANK", "MUTHOOT FINANCE",
        "MANAPPURAM FINANCE", "FULLERTON INDIA", "HOME FIRST FINANCE"
    ]
    
    accounts = []
    for i in range(num_accounts):
        account_type = rng.choice(list(AccountType))
        status = rng.choices(
            [AccountStatus.ACTIVE, AccountStatus.CLOSED, AccountStatus.SETTLED],
            weights=[0.6, 0.3, 0.1]
        )[0]
        
        opened = date.today() - timedelta(days=rng.randint(180, 2500))
        closed = None
        if status in (AccountStatus.CLOSED, AccountStatus.SETTLED):
            closed = opened + timedelta(days=rng.randint(365, 1800))
            if closed > date.today():
                closed = date.today() - timedelta(days=rng.randint(30, 180))
        
        sanctioned = rng.choice([50000, 100000, 200000, 500000, 1000000, 2500000, 5000000])
        current_balance = 0 if status != AccountStatus.ACTIVE else rng.uniform(0.1, 0.8) * sanctioned
        overdue = rng.choices([0, rng.uniform(1000, 50000)], weights=[0.85, 0.15])[0] if status == AccountStatus.ACTIVE else 0
        
        # Generate DPD history (last 24 months)
        dpd_history = []
        for _ in range(24):
            dpd = rng.choices(
                ["000", "XXX", "030", "060", "090"],
                weights=[0.80, 0.10, 0.05, 0.03, 0.02]
            )[0]
            dpd_history.append(dpd)
        
        highest_dpd_12 = max([int(d) for d in dpd_history[:12] if d.isdigit()] or [0])
        highest_dpd_24 = max([int(d) for d in dpd_history if d.isdigit()] or [0])
        
        accounts.append(CreditAccount(
            account_number_masked=f"XXXX{rng.randint(1000, 9999)}",
            institution_name=rng.choice(institutions),
            account_type=account_type,
            ownership="Individual",
            status=status,
            opened_date=opened,
            closed_date=closed,
            sanctioned_amount=sanctioned,
            current_balance=round(current_balance, 2),
            overdue_amount=round(overdue, 2),
            emi_amount=round(sanctioned / rng.randint(12, 60), 2) if status == AccountStatus.ACTIVE else None,
            last_payment_date=date.today() - timedelta(days=rng.randint(1, 45)) if status == AccountStatus.ACTIVE else closed,
            dpd_history=dpd_history,
            highest_dpd_last_12_months=highest_dpd_12,
            highest_dpd_last_24_months=highest_dpd_24,
        ))
    
    return accounts


def _generate_enquiries(seed: int, num_enquiries: int) -> list[EnquiryRecord]:
    """Generate sample enquiry records."""
    rng = random.Random(seed + 100)
    institutions = [
        "HDFC BANK", "ICICI BANK", "BAJAJ FINSERV", "TATA CAPITAL",
        "SBI CARDS", "AXIS BANK", "KOTAK MAHINDRA"
    ]
    purposes = ["Personal Loan", "Credit Card", "Home Loan", "Auto Loan", "Consumer Durable"]
    
    enquiries = []
    for _ in range(num_enquiries):
        enquiries.append(EnquiryRecord(
            enquiry_date=date.today() - timedelta(days=rng.randint(1, 180)),
            institution_name=rng.choice(institutions),
            enquiry_purpose=rng.choice(purposes),
            enquiry_amount=rng.choice([50000, 100000, 200000, 500000, 1000000, None])
        ))
    
    return sorted(enquiries, key=lambda x: x.enquiry_date, reverse=True)


def pull_cibil_report(
    applicant: ApplicantIdentity,
    purpose: str = "LOAN_APPLICATION",
    consent_id: Optional[str] = None,
) -> BureauReport:
    """
    Pull a credit report from TransUnion CIBIL.

    In production, this would call the CIBIL Connect API with:
    - Member credentials (member ID, password, security key)
    - Applicant details (name, DOB, PAN, address)
    - Enquiry purpose and amount
    - Digital consent proof

    Args:
        applicant: Applicant identity details
        purpose: Purpose of the credit pull (e.g., LOAN_APPLICATION)
        consent_id: Digital consent reference

    Returns:
        BureauReport with CIBIL score and account details
    """
    logger.info(f"Pulling CIBIL report for PAN: {applicant.pan_number[:4]}XXXXXX")
    
    # Generate deterministic but realistic data based on PAN
    seed = _generate_deterministic_seed(applicant.pan_number)
    rng = random.Random(seed)
    
    # Generate score (weighted towards reasonable distribution)
    score = rng.choices(
        [rng.randint(750, 900), rng.randint(700, 749), rng.randint(650, 699),
         rng.randint(550, 649), rng.randint(300, 549), -1],
        weights=[0.35, 0.25, 0.20, 0.10, 0.05, 0.05]
    )[0]
    
    score_range = _classify_score(score)
    
    # Score factors
    factors_map = {
        ScoreRange.EXCELLENT: [
            "Long credit history with consistent payments",
            "Low credit utilization ratio",
            "Mix of credit types"
        ],
        ScoreRange.GOOD: [
            "Good payment history with minor delays",
            "Moderate credit utilization",
            "Adequate credit mix"
        ],
        ScoreRange.FAIR: [
            "Some payment delays in last 12 months",
            "High credit utilization on unsecured accounts",
            "Multiple recent enquiries"
        ],
        ScoreRange.POOR: [
            "Multiple payment delays exceeding 60 DPD",
            "High outstanding on unsecured credit",
            "Settlement or write-off in credit history"
        ],
        ScoreRange.VERY_POOR: [
            "Accounts written off or settled",
            "Severe delinquency (90+ DPD)",
            "Legal actions or suit filed"
        ],
        ScoreRange.NO_HISTORY: [
            "No credit accounts found",
            "New to credit / Thin file"
        ]
    }
    
    # Generate accounts and enquiries
    num_accounts = rng.randint(2, 8) if score != -1 else 0
    num_enquiries = rng.randint(1, 5)
    
    accounts = _generate_sample_accounts(seed, num_accounts)
    enquiries = _generate_enquiries(seed, num_enquiries)
    
    # Build summary
    active_accounts = [a for a in accounts if a.status == AccountStatus.ACTIVE]
    closed_accounts = [a for a in accounts if a.status == AccountStatus.CLOSED]
    overdue_accounts = [a for a in active_accounts if a.overdue_amount > 0]
    written_off = [a for a in accounts if a.status == AccountStatus.WRITTEN_OFF]
    
    total_outstanding = sum(a.current_balance for a in active_accounts)
    total_overdue = sum(a.overdue_amount for a in active_accounts)
    
    # Classify secured vs unsecured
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
    
    # Alerts
    alerts = []
    if len(written_off) > 0:
        alerts.append("WRITTEN_OFF_ACCOUNTS_FOUND")
    if enquiries_30 > 3:
        alerts.append("HIGH_ENQUIRY_VELOCITY_30_DAYS")
    if any(a.suit_filed_status for a in accounts):
        alerts.append("SUIT_FILED_FLAG")
    if summary.max_dpd_last_12_months >= 90:
        alerts.append("SEVERE_DELINQUENCY_LAST_12M")
    
    bureau_score = BureauScore(
        bureau=BureauType.CIBIL,
        score=score,
        score_range=score_range,
        score_date=date.today(),
        version=CIBIL_SCORE_VERSION,
        factors=factors_map.get(score_range, [])
    )
    
    report = BureauReport(
        bureau=BureauType.CIBIL,
        report_id=f"CIBIL-{uuid4().hex[:12].upper()}",
        pull_timestamp=datetime.now(),
        applicant=applicant,
        score=bureau_score,
        summary=summary,
        accounts=accounts,
        enquiries=enquiries,
        alerts=alerts,
        success=True
    )
    
    logger.info(f"CIBIL report pulled successfully. Score: {score}, Accounts: {len(accounts)}")
    return report
