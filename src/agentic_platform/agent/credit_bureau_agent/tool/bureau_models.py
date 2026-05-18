"""Data models for Indian Credit Bureau responses.

These models represent the standardized output from each credit bureau,
normalized into a common format for lending decision engines.
"""

from datetime import date, datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class BureauType(str, Enum):
    """Indian Credit Bureau types."""
    CIBIL = "CIBIL"
    EXPERIAN = "EXPERIAN"
    CRIF_HIGH_MARK = "CRIF_HIGH_MARK"
    EQUIFAX = "EQUIFAX"


class AccountType(str, Enum):
    """Loan account types."""
    HOME_LOAN = "HOME_LOAN"
    PERSONAL_LOAN = "PERSONAL_LOAN"
    AUTO_LOAN = "AUTO_LOAN"
    CREDIT_CARD = "CREDIT_CARD"
    BUSINESS_LOAN = "BUSINESS_LOAN"
    EDUCATION_LOAN = "EDUCATION_LOAN"
    GOLD_LOAN = "GOLD_LOAN"
    CONSUMER_DURABLE = "CONSUMER_DURABLE"
    TWO_WHEELER_LOAN = "TWO_WHEELER_LOAN"
    MICROFINANCE = "MICROFINANCE"
    AGRICULTURE_LOAN = "AGRICULTURE_LOAN"
    KISAN_CREDIT_CARD = "KISAN_CREDIT_CARD"
    OVERDRAFT = "OVERDRAFT"
    OTHER = "OTHER"


class AccountStatus(str, Enum):
    """Account status types."""
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    WRITTEN_OFF = "WRITTEN_OFF"
    SETTLED = "SETTLED"
    RESTRUCTURED = "RESTRUCTURED"


class DPDBucket(str, Enum):
    """Days Past Due (DPD) classification buckets."""
    CURRENT = "000"  # No overdue
    DPD_1_30 = "001-030"
    DPD_31_60 = "031-060"
    DPD_61_90 = "061-090"
    DPD_91_120 = "091-120"
    DPD_121_150 = "121-150"
    DPD_151_180 = "151-180"
    DPD_180_PLUS = "180+"


class ScoreRange(str, Enum):
    """Credit score ranges for quick classification."""
    EXCELLENT = "EXCELLENT"      # 750+
    GOOD = "GOOD"               # 700-749
    FAIR = "FAIR"               # 650-699
    POOR = "POOR"               # 550-649
    VERY_POOR = "VERY_POOR"     # Below 550
    NO_HISTORY = "NO_HISTORY"   # -1 or NH


class ApplicantIdentity(BaseModel):
    """Applicant identity information for bureau pull."""
    full_name: str = Field(..., description="Full name as per PAN card")
    date_of_birth: date = Field(..., description="Date of birth")
    pan_number: str = Field(..., description="PAN card number (10 chars)")
    mobile_number: Optional[str] = Field(None, description="10-digit mobile number")
    email: Optional[str] = Field(None, description="Email address")
    aadhaar_last_4: Optional[str] = Field(None, description="Last 4 digits of Aadhaar")
    gender: Optional[str] = Field(None, description="M/F/O")
    address: Optional[str] = Field(None, description="Current residential address")
    pin_code: Optional[str] = Field(None, description="6-digit PIN code")


class CreditAccount(BaseModel):
    """Individual credit account from bureau report."""
    account_number_masked: str = Field(..., description="Masked account number")
    institution_name: str = Field(..., description="Lender/bank name")
    account_type: AccountType = Field(..., description="Type of credit facility")
    ownership: str = Field(default="Individual", description="Individual/Joint/Guarantor")
    status: AccountStatus = Field(..., description="Current account status")
    opened_date: date = Field(..., description="Account opening date")
    closed_date: Optional[date] = Field(None, description="Account closure date")
    sanctioned_amount: float = Field(..., description="Original sanctioned amount in INR")
    current_balance: float = Field(..., description="Current outstanding balance in INR")
    overdue_amount: float = Field(default=0, description="Overdue amount in INR")
    emi_amount: Optional[float] = Field(None, description="Monthly EMI in INR")
    last_payment_date: Optional[date] = Field(None, description="Last payment received date")
    dpd_history: List[str] = Field(default_factory=list, description="Last 24 months DPD history")
    highest_dpd_last_12_months: int = Field(default=0, description="Highest DPD in last 12 months")
    highest_dpd_last_24_months: int = Field(default=0, description="Highest DPD in last 24 months")
    write_off_amount: Optional[float] = Field(None, description="Written off amount if any")
    suit_filed_status: Optional[str] = Field(None, description="Suit filed / Wilful defaulter etc.")


class EnquiryRecord(BaseModel):
    """Credit enquiry record."""
    enquiry_date: date = Field(..., description="Date of enquiry")
    institution_name: str = Field(..., description="Enquiring institution")
    enquiry_purpose: str = Field(..., description="Purpose of enquiry")
    enquiry_amount: Optional[float] = Field(None, description="Amount enquired for")


class BureauScore(BaseModel):
    """Credit score from a specific bureau."""
    bureau: BureauType = Field(..., description="Bureau name")
    score: int = Field(..., description="Numeric credit score (-1 for no history)")
    score_range: ScoreRange = Field(..., description="Score classification")
    score_date: date = Field(..., description="Score computation date")
    version: Optional[str] = Field(None, description="Score model version")
    factors: List[str] = Field(default_factory=list, description="Key factors affecting score")


class BureauSummary(BaseModel):
    """Summary statistics from bureau report."""
    total_accounts: int = Field(default=0, description="Total number of accounts")
    active_accounts: int = Field(default=0, description="Currently active accounts")
    closed_accounts: int = Field(default=0, description="Closed accounts")
    overdue_accounts: int = Field(default=0, description="Accounts with overdue")
    written_off_accounts: int = Field(default=0, description="Written off accounts")
    total_outstanding: float = Field(default=0, description="Total current outstanding in INR")
    total_overdue: float = Field(default=0, description="Total overdue amount in INR")
    total_sanctioned: float = Field(default=0, description="Total sanctioned across all accounts")
    secured_outstanding: float = Field(default=0, description="Secured loan outstanding")
    unsecured_outstanding: float = Field(default=0, description="Unsecured loan outstanding")
    oldest_account_age_months: int = Field(default=0, description="Credit history length in months")
    enquiries_last_30_days: int = Field(default=0, description="Enquiries in last 30 days")
    enquiries_last_90_days: int = Field(default=0, description="Enquiries in last 90 days")
    enquiries_last_6_months: int = Field(default=0, description="Enquiries in last 6 months")
    max_dpd_last_12_months: int = Field(default=0, description="Max DPD across all accounts in 12 months")
    max_dpd_last_24_months: int = Field(default=0, description="Max DPD across all accounts in 24 months")


class BureauReport(BaseModel):
    """Complete credit bureau report."""
    bureau: BureauType = Field(..., description="Source bureau")
    report_id: str = Field(..., description="Unique report reference ID")
    pull_timestamp: datetime = Field(..., description="Report pull timestamp")
    applicant: ApplicantIdentity = Field(..., description="Applicant identity")
    score: BureauScore = Field(..., description="Credit score details")
    summary: BureauSummary = Field(..., description="Report summary")
    accounts: List[CreditAccount] = Field(default_factory=list, description="Credit accounts")
    enquiries: List[EnquiryRecord] = Field(default_factory=list, description="Recent enquiries")
    alerts: List[str] = Field(default_factory=list, description="Fraud/alert flags")
    raw_response: Optional[Dict[str, Any]] = Field(None, description="Raw bureau response")
    error: Optional[str] = Field(None, description="Error message if pull failed")
    success: bool = Field(default=True, description="Whether pull was successful")


class ConsolidatedCreditReport(BaseModel):
    """Consolidated report across multiple bureaus."""
    applicant: ApplicantIdentity = Field(..., description="Applicant identity")
    reports: List[BureauReport] = Field(default_factory=list, description="Individual bureau reports")
    highest_score: Optional[int] = Field(None, description="Highest score across bureaus")
    lowest_score: Optional[int] = Field(None, description="Lowest score across bureaus")
    average_score: Optional[float] = Field(None, description="Average score across bureaus")
    recommendation: str = Field(default="REVIEW", description="APPROVE/REJECT/REVIEW")
    risk_flags: List[str] = Field(default_factory=list, description="Key risk indicators")
    pull_timestamp: datetime = Field(..., description="Consolidation timestamp")


class CreditPullRequest(BaseModel):
    """Request model for initiating a credit pull."""
    applicant: ApplicantIdentity = Field(..., description="Applicant details")
    bureaus: List[BureauType] = Field(
        default=[BureauType.CIBIL, BureauType.EXPERIAN, BureauType.CRIF_HIGH_MARK, BureauType.EQUIFAX],
        description="Bureaus to pull from"
    )
    purpose: str = Field(default="LOAN_APPLICATION", description="Purpose of credit pull")
    loan_amount: Optional[float] = Field(None, description="Requested loan amount")
    loan_type: Optional[AccountType] = Field(None, description="Type of loan being applied for")
    consent_id: str = Field(..., description="Customer consent reference ID")
    consent_timestamp: datetime = Field(..., description="When consent was obtained")
