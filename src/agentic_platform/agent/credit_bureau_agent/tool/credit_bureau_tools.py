"""Credit Bureau Tools - Strands-compatible tool functions.

These are the tools that the Strands agent can invoke to pull credit reports
from Indian credit bureaus. Each tool is decorated to be compatible with
the Strands agent framework.

In production, these tools would:
1. Validate customer consent (RBI mandate)
2. Authenticate with bureau APIs
3. Submit credit pull requests
4. Handle retries, timeouts, and circuit breakers
5. Log audit trails for compliance
6. Mask PII in logs
"""

import json
import logging
from datetime import date, datetime
from typing import Optional

from agentic_platform.agent.credit_bureau_agent.tool.bureau_models import (
    ApplicantIdentity,
    BureauType,
    BureauReport,
    ConsolidatedCreditReport,
    ScoreRange,
)
from agentic_platform.agent.credit_bureau_agent.tool.cibil_tool import pull_cibil_report
from agentic_platform.agent.credit_bureau_agent.tool.experian_tool import pull_experian_report
from agentic_platform.agent.credit_bureau_agent.tool.crif_highmark_tool import pull_crif_highmark_report
from agentic_platform.agent.credit_bureau_agent.tool.equifax_tool import pull_equifax_report

logger = logging.getLogger(__name__)


def pull_credit_report(
    full_name: str,
    date_of_birth: str,
    pan_number: str,
    bureau: str = "ALL",
    mobile_number: Optional[str] = None,
    email: Optional[str] = None,
    address: Optional[str] = None,
    pin_code: Optional[str] = None,
    gender: Optional[str] = None,
    purpose: str = "LOAN_APPLICATION",
    consent_id: str = "CONSENT_DIGITAL_AUTO",
) -> str:
    """Pull credit report from Indian credit bureaus.

    Fetches credit reports from one or all Indian credit bureaus (CIBIL, Experian,
    CRIF High Mark, Equifax India). Requires valid PAN number and applicant consent.

    Args:
        full_name: Full name of the applicant as per PAN card
        date_of_birth: Date of birth in YYYY-MM-DD format
        pan_number: 10-character PAN card number (e.g., ABCDE1234F)
        bureau: Bureau to pull from - 'CIBIL', 'EXPERIAN', 'CRIF_HIGH_MARK', 'EQUIFAX', or 'ALL'
        mobile_number: 10-digit mobile number (optional)
        email: Email address (optional)
        address: Current residential address (optional)
        pin_code: 6-digit PIN code (optional)
        gender: Gender M/F/O (optional)
        purpose: Purpose code - LOAN_APPLICATION, CREDIT_CARD, ACCOUNT_REVIEW
        consent_id: Customer consent reference ID

    Returns:
        JSON string with credit report data including scores, accounts, and risk flags
    """
    logger.info(f"Credit pull requested for: {full_name}, Bureau: {bureau}")
    
    # Validate PAN format
    if not pan_number or len(pan_number) != 10:
        return json.dumps({"error": "Invalid PAN number. Must be 10 characters.", "success": False})
    
    # Build applicant identity
    try:
        dob = date.fromisoformat(date_of_birth)
    except (ValueError, TypeError):
        return json.dumps({"error": f"Invalid date_of_birth format: {date_of_birth}. Use YYYY-MM-DD.", "success": False})
    
    applicant = ApplicantIdentity(
        full_name=full_name,
        date_of_birth=dob,
        pan_number=pan_number.upper(),
        mobile_number=mobile_number,
        email=email,
        gender=gender,
        address=address,
        pin_code=pin_code,
    )
    
    # Determine which bureaus to pull
    bureau_upper = bureau.upper().strip()
    reports: list[BureauReport] = []
    
    if bureau_upper in ("ALL", "CIBIL"):
        try:
            reports.append(pull_cibil_report(applicant, purpose, consent_id))
        except Exception as e:
            logger.error(f"CIBIL pull failed: {e}")
            reports.append(BureauReport(
                bureau=BureauType.CIBIL,
                report_id="FAILED",
                pull_timestamp=datetime.now(),
                applicant=applicant,
                score=None,
                summary=None,
                error=str(e),
                success=False,
            ))
    
    if bureau_upper in ("ALL", "EXPERIAN"):
        try:
            reports.append(pull_experian_report(applicant, purpose, consent_id))
        except Exception as e:
            logger.error(f"Experian pull failed: {e}")
            reports.append(BureauReport(
                bureau=BureauType.EXPERIAN,
                report_id="FAILED",
                pull_timestamp=datetime.now(),
                applicant=applicant,
                score=None,
                summary=None,
                error=str(e),
                success=False,
            ))
    
    if bureau_upper in ("ALL", "CRIF_HIGH_MARK", "CRIF"):
        try:
            reports.append(pull_crif_highmark_report(applicant, purpose, consent_id))
        except Exception as e:
            logger.error(f"CRIF High Mark pull failed: {e}")
            reports.append(BureauReport(
                bureau=BureauType.CRIF_HIGH_MARK,
                report_id="FAILED",
                pull_timestamp=datetime.now(),
                applicant=applicant,
                score=None,
                summary=None,
                error=str(e),
                success=False,
            ))
    
    if bureau_upper in ("ALL", "EQUIFAX"):
        try:
            reports.append(pull_equifax_report(applicant, purpose, consent_id))
        except Exception as e:
            logger.error(f"Equifax pull failed: {e}")
            reports.append(BureauReport(
                bureau=BureauType.EQUIFAX,
                report_id="FAILED",
                pull_timestamp=datetime.now(),
                applicant=applicant,
                score=None,
                summary=None,
                error=str(e),
                success=False,
            ))
    
    if not reports:
        return json.dumps({"error": f"Unknown bureau: {bureau}. Use CIBIL, EXPERIAN, CRIF_HIGH_MARK, EQUIFAX, or ALL.", "success": False})
    
    # Build consolidated result
    successful_reports = [r for r in reports if r.success]
    scores = [r.score.score for r in successful_reports if r.score and r.score.score != -1]
    
    result = {
        "applicant_name": full_name,
        "pan_masked": f"{pan_number[:4]}XXXX{pan_number[-2:]}",
        "pull_timestamp": datetime.now().isoformat(),
        "bureaus_pulled": len(reports),
        "bureaus_successful": len(successful_reports),
        "scores": {},
        "score_summary": {},
        "reports": [],
    }
    
    for report in reports:
        report_data = {
            "bureau": report.bureau.value,
            "success": report.success,
            "report_id": report.report_id,
        }
        
        if report.success and report.score:
            report_data["score"] = report.score.score
            report_data["score_range"] = report.score.score_range.value
            report_data["score_factors"] = report.score.factors
            result["scores"][report.bureau.value] = report.score.score
        
        if report.success and report.summary:
            report_data["summary"] = {
                "total_accounts": report.summary.total_accounts,
                "active_accounts": report.summary.active_accounts,
                "overdue_accounts": report.summary.overdue_accounts,
                "written_off_accounts": report.summary.written_off_accounts,
                "total_outstanding_inr": report.summary.total_outstanding,
                "total_overdue_inr": report.summary.total_overdue,
                "secured_outstanding_inr": report.summary.secured_outstanding,
                "unsecured_outstanding_inr": report.summary.unsecured_outstanding,
                "credit_history_months": report.summary.oldest_account_age_months,
                "enquiries_last_30_days": report.summary.enquiries_last_30_days,
                "enquiries_last_6_months": report.summary.enquiries_last_6_months,
                "max_dpd_last_12_months": report.summary.max_dpd_last_12_months,
            }
        
        if report.success and report.accounts:
            report_data["accounts_detail"] = []
            for acc in report.accounts[:10]:  # Limit to top 10 accounts in response
                report_data["accounts_detail"].append({
                    "institution": acc.institution_name,
                    "type": acc.account_type.value,
                    "status": acc.status.value,
                    "sanctioned_inr": acc.sanctioned_amount,
                    "balance_inr": acc.current_balance,
                    "overdue_inr": acc.overdue_amount,
                    "highest_dpd_12m": acc.highest_dpd_last_12_months,
                    "opened": acc.opened_date.isoformat(),
                })
        
        if report.alerts:
            report_data["alerts"] = report.alerts
        
        if report.error:
            report_data["error"] = report.error
        
        result["reports"].append(report_data)
    
    # Score summary
    if scores:
        result["score_summary"] = {
            "highest_score": max(scores),
            "lowest_score": min(scores),
            "average_score": round(sum(scores) / len(scores), 1),
            "bureaus_with_score": len(scores),
        }
    
    return json.dumps(result, indent=2, default=str)


def get_credit_score_interpretation(score: int, bureau: str = "CIBIL") -> str:
    """Interpret a credit score and provide lending guidance.

    Provides detailed interpretation of a credit score from any Indian bureau,
    including risk classification, typical interest rate impact, and lending
    recommendations as per RBI/NBFC guidelines.

    Args:
        score: The numeric credit score
        bureau: The bureau name (CIBIL, EXPERIAN, CRIF_HIGH_MARK, EQUIFAX)

    Returns:
        JSON string with score interpretation and lending guidance
    """
    bureau_upper = bureau.upper().strip()
    
    # Determine thresholds based on bureau
    if bureau_upper == "EQUIFAX":
        # Equifax uses 1-999 range
        if score == -1:
            classification = "NO_HISTORY"
        elif score >= 800:
            classification = "EXCELLENT"
        elif score >= 700:
            classification = "GOOD"
        elif score >= 600:
            classification = "FAIR"
        elif score >= 400:
            classification = "POOR"
        else:
            classification = "VERY_POOR"
    else:
        # CIBIL, Experian, CRIF use 300-900 range
        if score == -1:
            classification = "NO_HISTORY"
        elif score >= 750:
            classification = "EXCELLENT"
        elif score >= 700:
            classification = "GOOD"
        elif score >= 650:
            classification = "FAIR"
        elif score >= 550:
            classification = "POOR"
        else:
            classification = "VERY_POOR"
    
    interpretations = {
        "EXCELLENT": {
            "risk_level": "Very Low Risk",
            "approval_likelihood": "Very High (90%+)",
            "interest_rate_impact": "Eligible for best available rates. Typically base rate + 0-1%",
            "lending_guidance": [
                "Pre-approved offer eligible",
                "Can negotiate lower interest rates",
                "Higher loan amounts sanctionable",
                "Minimal documentation may suffice",
                "Fast-track processing eligible"
            ],
            "typical_products": "Home Loan, LAP, High-limit Credit Cards, Top-up Loans"
        },
        "GOOD": {
            "risk_level": "Low Risk",
            "approval_likelihood": "High (75-90%)",
            "interest_rate_impact": "Competitive rates available. Base rate + 1-2%",
            "lending_guidance": [
                "Standard approval process",
                "Good negotiation position on rates",
                "Standard loan-to-value ratios apply",
                "Standard documentation required"
            ],
            "typical_products": "Home Loan, Personal Loan, Auto Loan, Credit Cards"
        },
        "FAIR": {
            "risk_level": "Moderate Risk",
            "approval_likelihood": "Moderate (50-75%)",
            "interest_rate_impact": "Higher rates likely. Base rate + 2-4%",
            "lending_guidance": [
                "Enhanced due diligence required",
                "May require collateral for unsecured products",
                "Lower loan amounts or higher margins",
                "Income verification mandatory",
                "Co-applicant may strengthen application"
            ],
            "typical_products": "Secured Loans, Gold Loan, Lower-limit Credit Cards"
        },
        "POOR": {
            "risk_level": "High Risk",
            "approval_likelihood": "Low (20-50%)",
            "interest_rate_impact": "Significantly higher rates. Base rate + 4-8%",
            "lending_guidance": [
                "Likely requires collateral security",
                "Detailed income and asset verification needed",
                "Consider NBFC/fintech lenders",
                "Smaller loan amounts only",
                "May need guarantor",
                "Consider credit-building products first"
            ],
            "typical_products": "Secured Loans Only, Gold Loan, Micro-loans"
        },
        "VERY_POOR": {
            "risk_level": "Very High Risk",
            "approval_likelihood": "Very Low (<20%)",
            "interest_rate_impact": "Most lenders will decline. Specialized NBFCs may charge 15-30%+",
            "lending_guidance": [
                "Most mainstream lenders will decline",
                "Recommend credit rehabilitation period (6-12 months)",
                "Settle/close overdue accounts first",
                "Consider secured credit-builder products",
                "Microfinance or SHG loans may be options",
                "Avoid multiple applications (further damages score)"
            ],
            "typical_products": "Credit Builder Cards, Secured FD-backed Cards, Gold Loans only"
        },
        "NO_HISTORY": {
            "risk_level": "Unknown Risk (Thin File / New to Credit)",
            "approval_likelihood": "Varies (depends on alternative data)",
            "interest_rate_impact": "Cannot determine from bureau alone. Alternative scoring needed.",
            "lending_guidance": [
                "Use alternative credit scoring (bank statement analysis, UPI history)",
                "Consider Account Aggregator data for income verification",
                "Start with small-ticket products to build history",
                "Secured credit cards against FD recommended",
                "NBFC/fintech new-to-credit programs available",
                "Co-applicant with credit history strengthens case"
            ],
            "typical_products": "Secured Credit Cards, Small Personal Loans, Consumer Durable Loans"
        }
    }
    
    interpretation = interpretations.get(classification, interpretations["NO_HISTORY"])
    
    result = {
        "score": score,
        "bureau": bureau_upper,
        "classification": classification,
        **interpretation,
        "rbi_guidelines_note": (
            "As per RBI Fair Practices Code, lenders must inform applicants of the reason "
            "for rejection. Credit score alone should not be the sole basis for decline. "
            "Income, repayment capacity, and purpose of loan must also be considered."
        )
    }
    
    return json.dumps(result, indent=2)


def check_lending_eligibility(
    cibil_score: int,
    monthly_income: float,
    existing_emi: float,
    requested_loan_amount: float,
    loan_type: str = "PERSONAL_LOAN",
    loan_tenure_months: int = 36,
) -> str:
    """Check lending eligibility based on credit score and financial parameters.

    Evaluates loan eligibility using FOIR (Fixed Obligation to Income Ratio),
    credit score thresholds, and product-specific criteria as per Indian
    lending norms.

    Args:
        cibil_score: CIBIL/bureau credit score (300-900 or -1)
        monthly_income: Monthly income in INR
        existing_emi: Total existing monthly EMI obligations in INR
        requested_loan_amount: Requested loan amount in INR
        loan_type: Type of loan - PERSONAL_LOAN, HOME_LOAN, AUTO_LOAN, BUSINESS_LOAN, CREDIT_CARD
        loan_tenure_months: Loan tenure in months
        
    Returns:
        JSON string with eligibility assessment, FOIR analysis, and recommendations
    """
    # Product-specific configurations
    product_configs = {
        "PERSONAL_LOAN": {
            "min_score": 700,
            "max_foir": 0.50,
            "typical_rate": 12.0,
            "max_tenure_months": 60,
            "max_amount_multiplier": 20,  # times monthly income
        },
        "HOME_LOAN": {
            "min_score": 650,
            "max_foir": 0.60,
            "typical_rate": 8.5,
            "max_tenure_months": 360,
            "max_amount_multiplier": 60,
        },
        "AUTO_LOAN": {
            "min_score": 675,
            "max_foir": 0.55,
            "typical_rate": 9.5,
            "max_tenure_months": 84,
            "max_amount_multiplier": 25,
        },
        "BUSINESS_LOAN": {
            "min_score": 700,
            "max_foir": 0.55,
            "typical_rate": 14.0,
            "max_tenure_months": 60,
            "max_amount_multiplier": 30,
        },
        "CREDIT_CARD": {
            "min_score": 700,
            "max_foir": 0.50,
            "typical_rate": 36.0,  # Revolving
            "max_tenure_months": 0,
            "max_amount_multiplier": 3,  # Credit limit as multiplier
        },
    }
    
    config = product_configs.get(loan_type.upper(), product_configs["PERSONAL_LOAN"])
    
    # Calculate estimated EMI for requested loan
    rate_monthly = config["typical_rate"] / 12 / 100
    if loan_tenure_months > 0 and rate_monthly > 0:
        estimated_emi = (requested_loan_amount * rate_monthly * 
                        (1 + rate_monthly) ** loan_tenure_months) / \
                       ((1 + rate_monthly) ** loan_tenure_months - 1)
    else:
        estimated_emi = requested_loan_amount * 0.05  # Minimum payment for cards
    
    # Calculate FOIR
    total_obligations = existing_emi + estimated_emi
    foir = total_obligations / monthly_income if monthly_income > 0 else 1.0
    
    # Max eligible amount based on FOIR
    available_for_emi = (config["max_foir"] * monthly_income) - existing_emi
    if available_for_emi > 0 and rate_monthly > 0 and loan_tenure_months > 0:
        max_eligible_amount = (available_for_emi * 
                              ((1 + rate_monthly) ** loan_tenure_months - 1)) / \
                             (rate_monthly * (1 + rate_monthly) ** loan_tenure_months)
    else:
        max_eligible_amount = available_for_emi * config["max_amount_multiplier"]
    
    # Income-based cap
    income_based_max = monthly_income * config["max_amount_multiplier"]
    max_eligible_amount = min(max_eligible_amount, income_based_max)
    
    # Eligibility decision
    issues = []
    if cibil_score != -1 and cibil_score < config["min_score"]:
        issues.append(f"Credit score {cibil_score} below minimum {config['min_score']} for {loan_type}")
    if foir > config["max_foir"]:
        issues.append(f"FOIR {foir:.2%} exceeds maximum {config['max_foir']:.0%} threshold")
    if requested_loan_amount > max_eligible_amount:
        issues.append(f"Requested amount INR {requested_loan_amount:,.0f} exceeds max eligible INR {max_eligible_amount:,.0f}")
    if cibil_score == -1:
        issues.append("No credit history - alternative assessment required")
    
    eligible = len(issues) == 0
    
    result = {
        "eligible": eligible,
        "loan_type": loan_type,
        "decision": "ELIGIBLE" if eligible else "NOT_ELIGIBLE",
        "analysis": {
            "credit_score": cibil_score,
            "min_score_required": config["min_score"],
            "score_meets_threshold": cibil_score >= config["min_score"] if cibil_score != -1 else False,
            "monthly_income_inr": monthly_income,
            "existing_emi_inr": existing_emi,
            "estimated_new_emi_inr": round(estimated_emi, 2),
            "total_obligations_inr": round(total_obligations, 2),
            "foir_percentage": round(foir * 100, 2),
            "max_foir_allowed": config["max_foir"] * 100,
            "foir_within_limit": foir <= config["max_foir"],
            "requested_amount_inr": requested_loan_amount,
            "max_eligible_amount_inr": round(max(max_eligible_amount, 0), 2),
            "estimated_interest_rate": config["typical_rate"],
            "tenure_months": loan_tenure_months,
        },
        "issues": issues,
        "recommendations": [],
    }
    
    # Add recommendations
    if not eligible:
        if cibil_score != -1 and cibil_score < config["min_score"]:
            result["recommendations"].append(
                f"Improve credit score by {config['min_score'] - cibil_score} points. "
                "Pay all EMIs on time, reduce credit utilization, avoid new enquiries."
            )
        if foir > config["max_foir"]:
            result["recommendations"].append(
                f"Reduce existing obligations or consider a smaller loan amount. "
                f"Max affordable EMI: INR {available_for_emi:,.0f}/month"
            )
        if requested_loan_amount > max_eligible_amount > 0:
            result["recommendations"].append(
                f"Consider reducing loan amount to INR {max_eligible_amount:,.0f} or less, "
                f"or extend tenure to reduce EMI burden."
            )
        if cibil_score == -1:
            result["recommendations"].append(
                "Build credit history with a secured credit card or small consumer loan. "
                "Alternatively, provide bank statement for surrogate scoring."
            )
    else:
        result["recommendations"].append(
            f"Applicant meets all criteria for {loan_type}. Proceed with documentation."
        )
        if foir < config["max_foir"] * 0.7:
            result["recommendations"].append(
                "Low FOIR indicates strong repayment capacity. Consider premium rates."
            )
    
    return json.dumps(result, indent=2)
