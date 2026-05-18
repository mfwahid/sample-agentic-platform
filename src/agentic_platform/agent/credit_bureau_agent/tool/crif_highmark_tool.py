"""CRIF High Mark Credit Bureau Tool.

Simulates API integration with CRIF High Mark, India's credit bureau
specializing in microfinance, NBFC, and rural lending data. CRIF High Mark
has strong coverage in the microfinance and small-ticket lending segment.

CRIF High Mark Score Range: 300-900 (higher is better)
Specializations:
- Microfinance Institution (MFI) data
- NBFC lending data
- Self-Help Group (SHG) data
- Small and Medium Enterprise (SME) data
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

CRIF_SCORE_VERSION = "CRIF_PERFORM_SCORE_V2.0"


def _classify_score(score: int) -> ScoreRange:
    """Classify CRIF High Mark score into range buckets."""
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
    return int(hashlib.md5(pan.encode()).hexdigest()[:8], 16) + 99  # nosec B324


def _generate_sample_accounts(seed: int, num_accounts: int) -> list[CreditAccount]:
    """Generate realistic sample accounts with emphasis on MFI/NBFC data."""
    rng = random.Random(seed)
    
    # CRIF High Mark has strong MFI/NBFC coverage
    institutions = [
        "BANDHAN BANK", "UJJIVAN SMALL FINANCE BANK", "EQUITAS SMALL FINANCE BANK",
        "AU SMALL FINANCE BANK", "JANALAKSHMI FINANCIAL SERVICES",
        "SKS MICROFINANCE (BHARAT FINANCIAL)", "CASHPOR MICRO CREDIT",
        "GRAMEEN KOOTA", "ANNAPURNA FINANCE", "SATIN CREDITCARE",
        "ASIRVAD MICROFINANCE", "MUTHOOT MICROFIN", "CREDIT ACCESS GRAMEEN",
        "AROHAN FINANCIAL SERVICES", "SPANDANA SPHOORTY",
        "MANAPPURAM FINANCE", "SHRIRAM CITY UNION FINANCE",
        "HDFC BANK", "STATE BANK OF INDIA", "PUNJAB NATIONAL BANK"
    ]
    
    # Weighted towards smaller-ticket and microfinance accounts
    account_types_weights = [
        (AccountType.MICROFINANCE, 0.25),
        (AccountType.PERSONAL_LOAN, 0.20),
        (AccountType.GOLD_LOAN, 0.15),
        (AccountType.TWO_WHEELER_LOAN, 0.10),
        (AccountType.AGRICULTURE_LOAN, 0.08),
        (AccountType.KISAN_CREDIT_CARD, 0.07),
        (AccountType.CONSUMER_DURABLE, 0.05),
        (AccountType.BUSINESS_LOAN, 0.05),
        (AccountType.CREDIT_CARD, 0.03),
        (AccountType.HOME_LOAN, 0.02),
    ]
    
    accounts = []
    for i in range(num_accounts):
        account_type = rng.choices(
            [at for at, _ in account_types_weights],
            weights=[w for _, w in account_types_weights]
        )[0]
        
        status = rng.choices(
            [AccountStatus.ACTIVE, AccountStatus.CLOSED, AccountStatus.SETTLED, AccountStatus.WRITTEN_OFF],
            weights=[0.50, 0.35, 0.10, 0.05]
        )[0]
        
        opened = date.today() - timedelta(days=rng.randint(90, 2000))
        closed = None
        if status in (AccountStatus.CLOSED, AccountStatus.SETTLED):
            closed = opened + timedelta(days=rng.randint(180, 1200))
            if closed > date.today():
                closed = date.today() - timedelta(days=rng.randint(10, 120))
        
        # MFI and small-ticket loans have smaller amounts
        if account_type in (AccountType.MICROFINANCE, AccountType.CONSUMER_DURABLE):
            sanctioned = rng.choice([10000, 20000, 30000, 50000, 75000, 100000])
        elif account_type in (AccountType.GOLD_LOAN, AccountType.KISAN_CREDIT_CARD, AccountType.AGRICULTURE_LOAN):
            sanctioned = rng.choice([25000, 50000, 100000, 200000, 300000])
        elif account_type == AccountType.HOME_LOAN:
            sanctioned = rng.choice([1000000, 2000000, 3500000, 5000000])
        else:
            sanctioned = rng.choice([50000, 100000, 200000, 500000, 1000000])
        
        current_balance = 0 if status != AccountStatus.ACTIVE else rng.uniform(0.1, 0.9) * sanctioned
        overdue = rng.choices([0, rng.uniform(500, 30000)], weights=[0.80, 0.20])[0] if status == AccountStatus.ACTIVE else 0
        
        # DPD history
        dpd_history = []
        for _ in range(24):
            dpd = rng.choices(
                ["000", "XXX", "030", "060", "090"],
                weights=[0.75, 0.12, 0.06, 0.04, 0.03]
            )[0]
            dpd_history.append(dpd)
        
        highest_dpd_12 = max([int(d) for d in dpd_history[:12] if d.isdigit()] or [0])
        highest_dpd_24 = max([int(d) for d in dpd_history if d.isdigit()] or [0])
        
        accounts.append(CreditAccount(
            account_number_masked=f"XXXX{rng.randint(1000, 9999)}",
            institution_name=rng.choice(institutions),
            account_type=account_type,
            ownership=rng.choices(["Individual", "Joint/JLG"], weights=[0.70, 0.30])[0],
            status=status,
            opened_date=opened,
            closed_date=closed,
            sanctioned_amount=sanctioned,
            current_balance=round(current_balance, 2),
            overdue_amount=round(overdue, 2),
            emi_amount=round(sanctioned / rng.randint(6, 36), 2) if status == AccountStatus.ACTIVE else None,
            last_payment_date=date.today() - timedelta(days=rng.randint(1, 35)) if status == AccountStatus.ACTIVE else closed,
            dpd_history=dpd_history,
            highest_dpd_last_12_months=highest_dpd_12,
            highest_dpd_last_24_months=highest_dpd_24,
        ))
    
    return accounts


def _generate_enquiries(seed: int, num_enquiries: int) -> list[EnquiryRecord]:
    """Generate sample enquiry records for CRIF High Mark."""
    rng = random.Random(seed + 300)
    institutions = [
        "BANDHAN BANK", "UJJIVAN SFB", "AU SMALL FINANCE BANK",
        "CREDIT ACCESS GRAMEEN", "AROHAN FINANCIAL", "MUTHOOT MICROFIN",
        "SATIN CREDITCARE", "SHRIRAM CITY UNION"
    ]
    purposes = [
        "Microfinance Loan", "Personal Loan", "Gold Loan",
        "Agriculture Loan", "Two Wheeler Loan", "Consumer Durable",
        "Business Loan", "Kisan Credit Card"
    ]
    
    enquiries = []
    for _ in range(num_enquiries):
        enquiries.append(EnquiryRecord(
            enquiry_date=date.today() - timedelta(days=rng.randint(1, 180)),
            institution_name=rng.choice(institutions),
            enquiry_purpose=rng.choice(purposes),
            enquiry_amount=rng.choice([10000, 25000, 50000, 100000, 200000, 500000, None])
        ))
    
    return sorted(enquiries, key=lambda x: x.enquiry_date, reverse=True)


def pull_crif_highmark_report(
    applicant: ApplicantIdentity,
    purpose: str = "LOAN_APPLICATION",
    consent_id: Optional[str] = None,
) -> BureauReport:
    """
    Pull a credit report from CRIF High Mark.

    In production, this would call the CRIF High Mark API with:
    - Member credentials and certificate-based authentication
    - Applicant PII (name, DOB, PAN/Voter ID/Aadhaar)
    - Enquiry details including MFI membership
    - Consent token from Account Aggregator or direct consent

    CRIF High Mark specializes in:
    - Microfinance institution data
    - Self-Help Group (SHG) borrowing
    - Joint Liability Group (JLG) loans
    - Small-ticket NBFC loans
    - Agricultural lending

    Args:
        applicant: Applicant identity details
        purpose: Purpose of the credit pull
        consent_id: Digital consent reference

    Returns:
        BureauReport with CRIF High Mark score and account details
    """
    logger.info(f"Pulling CRIF High Mark report for PAN: {applicant.pan_number[:4]}XXXXXX")
    
    seed = _generate_deterministic_seed(applicant.pan_number)
    rng = random.Random(seed)
    
    # CRIF score generation
    score = rng.choices(
        [rng.randint(750, 900), rng.randint(700, 749), rng.randint(650, 699),
         rng.randint(550, 649), rng.randint(300, 549), -1],
        weights=[0.28, 0.25, 0.22, 0.13, 0.07, 0.05]
    )[0]
    
    score_range = _classify_score(score)
    
    factors_map = {
        ScoreRange.EXCELLENT: [
            "Regular repayment on microfinance/NBFC accounts",
            "No overlapping loans from multiple MFIs",
            "Low overall debt burden relative to income segment"
        ],
        ScoreRange.GOOD: [
            "Consistent MFI repayment with minor delays",
            "Manageable number of active microloans",
            "No group loan defaults in JLG"
        ],
        ScoreRange.FAIR: [
            "Some delays in microfinance repayments",
            "Multiple active small-ticket loans",
            "Recent enquiry activity from multiple MFIs"
        ],
        ScoreRange.POOR: [
            "Defaults on microfinance accounts",
            "Overlapping loans from 3+ MFIs (over-indebtedness indicator)",
            "Group loan defaults affecting individual score"
        ],
        ScoreRange.VERY_POOR: [
            "Multiple write-offs in microfinance segment",
            "Over-indebtedness: loans from 4+ institutions",
            "Severe delinquency across multiple accounts"
        ],
        ScoreRange.NO_HISTORY: [
            "No microfinance or NBFC history found",
            "First-time borrower in MFI segment"
        ]
    }
    
    num_accounts = rng.randint(2, 12) if score != -1 else 0
    num_enquiries = rng.randint(1, 7)
    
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
    
    # CRIF High Mark specific alerts
    alerts = []
    mfi_accounts = [a for a in active_accounts if a.account_type == AccountType.MICROFINANCE]
    if len(mfi_accounts) > 3:
        alerts.append("CRIF_ALERT:OVER_INDEBTEDNESS_MFI_COUNT_EXCEEDED")
    if len(written_off) > 0:
        alerts.append("CRIF_ALERT:WRITE_OFF_IN_MFI_SEGMENT")
    if enquiries_30 > 3:
        alerts.append("CRIF_ALERT:HIGH_ENQUIRY_VELOCITY")
    if summary.max_dpd_last_12_months >= 60:
        alerts.append("CRIF_ALERT:DELINQUENCY_IN_SMALL_TICKET")
    if total_outstanding > 500000 and len(mfi_accounts) > 2:
        alerts.append("CRIF_ALERT:HIGH_EXPOSURE_MULTI_MFI")
    
    bureau_score = BureauScore(
        bureau=BureauType.CRIF_HIGH_MARK,
        score=score,
        score_range=score_range,
        score_date=date.today(),
        version=CRIF_SCORE_VERSION,
        factors=factors_map.get(score_range, [])
    )
    
    report = BureauReport(
        bureau=BureauType.CRIF_HIGH_MARK,
        report_id=f"CRIF-{uuid4().hex[:12].upper()}",
        pull_timestamp=datetime.now(),
        applicant=applicant,
        score=bureau_score,
        summary=summary,
        accounts=accounts,
        enquiries=enquiries,
        alerts=alerts,
        success=True
    )
    
    logger.info(f"CRIF High Mark report pulled successfully. Score: {score}, Accounts: {len(accounts)}")
    return report
