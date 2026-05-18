"""Document verification tools for the Strands agent."""

import logging
from strands import tool

logger = logging.getLogger(__name__)


@tool
def check_document_integrity(document_content: str) -> str:
    """Validate document structure, required fields presence, and format consistency.

    Checks that the document is complete, properly formatted, and contains all
    required fields for lending document processing.

    Args:
        document_content: The document content or metadata to verify for structural integrity.

    Returns:
        A structured assessment of document integrity including completeness,
        formatting, and required fields validation results.
    """
    logger.info("Running document integrity check")

    checks = {
        "completeness": {
            "status": "pass",
            "details": "Document appears complete with no missing sections detected.",
        },
        "format_consistency": {
            "status": "pass",
            "details": "Document format is consistent throughout.",
        },
        "required_fields": {
            "status": "pass",
            "fields_present": [],
            "fields_missing": [],
        },
    }

    # Simulate integrity checks based on document content
    content_lower = document_content.lower()

    # Check for common required fields in lending documents
    required_fields = [
        "name",
        "date",
        "signature",
        "account",
        "amount",
        "address",
    ]

    for field in required_fields:
        if field in content_lower:
            checks["required_fields"]["fields_present"].append(field)
        else:
            checks["required_fields"]["fields_missing"].append(field)

    if checks["required_fields"]["fields_missing"]:
        checks["required_fields"]["status"] = "warning"

    # Check for truncation indicators
    if content_lower.endswith("...") or len(document_content.strip()) < 50:
        checks["completeness"]["status"] = "fail"
        checks["completeness"]["details"] = (
            "Document may be truncated or incomplete. Content length is unusually short."
        )

    # Check format consistency
    if document_content.count("\n\n\n") > 3:
        checks["format_consistency"]["status"] = "warning"
        checks["format_consistency"]["details"] = (
            "Excessive blank lines detected, possible formatting issues."
        )

    overall_status = "pass"
    for check in checks.values():
        if isinstance(check, dict) and check.get("status") == "fail":
            overall_status = "fail"
            break
        if isinstance(check, dict) and check.get("status") == "warning":
            overall_status = "warning"

    result = f"""Document Integrity Assessment
=============================
Overall Status: {overall_status.upper()}

Completeness: {checks['completeness']['status'].upper()}
  {checks['completeness']['details']}

Format Consistency: {checks['format_consistency']['status'].upper()}
  {checks['format_consistency']['details']}

Required Fields: {checks['required_fields']['status'].upper()}
  Present: {', '.join(checks['required_fields']['fields_present']) or 'None detected'}
  Missing: {', '.join(checks['required_fields']['fields_missing']) or 'None'}
"""
    return result


@tool
def check_document_quality(document_content: str) -> str:
    """Assess image resolution, text readability, and scan quality metrics.

    Evaluates the overall quality of the document to determine if it meets
    minimum thresholds for automated processing in lending workflows.

    Args:
        document_content: The document content or metadata to assess for quality.

    Returns:
        A structured assessment of document quality including resolution,
        readability, and scan quality metrics.
    """
    logger.info("Running document quality check")

    quality_metrics = {
        "readability_score": 0.0,
        "estimated_resolution": "unknown",
        "scan_quality": "unknown",
        "text_density": 0.0,
    }

    # Simulate quality assessment based on content characteristics
    content_length = len(document_content)
    line_count = document_content.count("\n") + 1
    word_count = len(document_content.split())

    # Estimate readability based on word/line ratio
    if line_count > 0:
        avg_words_per_line = word_count / line_count
        if avg_words_per_line > 5:
            quality_metrics["readability_score"] = min(0.95, avg_words_per_line / 15)
        else:
            quality_metrics["readability_score"] = 0.4

    # Estimate text density
    if content_length > 0:
        non_space = len(document_content.replace(" ", "").replace("\n", ""))
        quality_metrics["text_density"] = non_space / content_length

    # Determine resolution estimate based on content detail
    if content_length > 1000:
        quality_metrics["estimated_resolution"] = "high (300+ DPI equivalent)"
        quality_metrics["scan_quality"] = "good"
    elif content_length > 200:
        quality_metrics["estimated_resolution"] = "medium (150-300 DPI equivalent)"
        quality_metrics["scan_quality"] = "acceptable"
    else:
        quality_metrics["estimated_resolution"] = "low (below 150 DPI equivalent)"
        quality_metrics["scan_quality"] = "poor"

    # Determine overall quality status
    if quality_metrics["readability_score"] >= 0.7 and quality_metrics["scan_quality"] in (
        "good",
        "acceptable",
    ):
        overall_status = "pass"
    elif quality_metrics["readability_score"] >= 0.5:
        overall_status = "warning"
    else:
        overall_status = "fail"

    result = f"""Document Quality Assessment
============================
Overall Status: {overall_status.upper()}

Readability Score: {quality_metrics['readability_score']:.2f}/1.00
Estimated Resolution: {quality_metrics['estimated_resolution']}
Scan Quality: {quality_metrics['scan_quality']}
Text Density: {quality_metrics['text_density']:.2f}

Word Count: {word_count}
Line Count: {line_count}
"""
    return result


@tool
def check_document_clarity(document_content: str) -> str:
    """Evaluate text legibility, check for ambiguous content, and verify information consistency.

    Analyzes the document to ensure all text is legible, content is unambiguous,
    and information is consistent throughout the document.

    Args:
        document_content: The document content or metadata to evaluate for clarity.

    Returns:
        A structured assessment of document clarity including legibility,
        ambiguity checks, and consistency verification results.
    """
    logger.info("Running document clarity check")

    clarity_issues = []
    consistency_issues = []

    content_lower = document_content.lower()

    # Check for ambiguous content indicators
    ambiguous_phrases = [
        "unclear",
        "illegible",
        "cannot read",
        "unreadable",
        "blurry",
        "faded",
        "partially visible",
        "obscured",
    ]
    for phrase in ambiguous_phrases:
        if phrase in content_lower:
            clarity_issues.append(f"Ambiguous content detected: '{phrase}' found in document")

    # Check for inconsistencies (simulated)
    # Look for contradictory date patterns
    import re

    dates = re.findall(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", document_content)
    if len(dates) > 1:
        formats_used = set()
        for date in dates:
            if "/" in date:
                formats_used.add("slash")
            if "-" in date:
                formats_used.add("dash")
        if len(formats_used) > 1:
            consistency_issues.append(
                "Inconsistent date formats detected (mixed slash and dash separators)"
            )

    # Check for potential OCR artifacts
    ocr_artifacts = ["|||", "###", "@@@", "???"]
    for artifact in ocr_artifacts:
        if artifact in document_content:
            clarity_issues.append(
                f"Potential OCR artifact detected: '{artifact}'"
            )

    # Check for excessive special characters that may indicate corruption
    special_char_count = sum(
        1 for c in document_content if not c.isalnum() and c not in " \n\t.,;:!?()-/"
    )
    special_char_ratio = special_char_count / max(len(document_content), 1)
    if special_char_ratio > 0.15:
        clarity_issues.append(
            f"High special character ratio ({special_char_ratio:.2%}) may indicate encoding issues"
        )

    overall_status = "pass"
    if clarity_issues or consistency_issues:
        overall_status = "warning" if len(clarity_issues) + len(consistency_issues) <= 2 else "fail"

    result = f"""Document Clarity Assessment
============================
Overall Status: {overall_status.upper()}

Legibility Issues Found: {len(clarity_issues)}
Consistency Issues Found: {len(consistency_issues)}

"""
    if clarity_issues:
        result += "Clarity Issues:\n"
        for issue in clarity_issues:
            result += f"  - {issue}\n"
    else:
        result += "Clarity Issues: None detected\n"

    if consistency_issues:
        result += "\nConsistency Issues:\n"
        for issue in consistency_issues:
            result += f"  - {issue}\n"
    else:
        result += "\nConsistency Issues: None detected\n"

    result += f"\nSpecial Character Ratio: {special_char_ratio:.2%}\n"

    return result


@tool
def check_document_cleanliness(document_content: str) -> str:
    """Detect artifacts, corruption, extraneous marks, and ensure clean presentation.

    Scans the document for visual noise, stains, marks, or other elements that
    could interfere with automated document processing.

    Args:
        document_content: The document content or metadata to check for cleanliness.

    Returns:
        A structured assessment of document cleanliness including artifact detection,
        corruption checks, and presentation quality results.
    """
    logger.info("Running document cleanliness check")

    issues = []

    # Check for common artifacts and corruption indicators
    # Repeated characters (potential scan artifacts)
    import re

    repeated_patterns = re.findall(r"(.)\1{4,}", document_content)
    if repeated_patterns:
        issues.append(
            f"Repeated character sequences detected ({len(repeated_patterns)} instances) - "
            "possible scan artifacts"
        )

    # Check for null bytes or control characters
    control_chars = sum(
        1 for c in document_content if ord(c) < 32 and c not in "\n\r\t"
    )
    if control_chars > 0:
        issues.append(
            f"Control characters detected ({control_chars} instances) - possible file corruption"
        )

    # Check for extraneous whitespace patterns (simulating stain/mark detection)
    excessive_spaces = re.findall(r" {10,}", document_content)
    if excessive_spaces:
        issues.append(
            f"Excessive whitespace blocks detected ({len(excessive_spaces)} instances) - "
            "possible redaction marks or stains"
        )

    # Check for binary-like content that shouldn't be in text
    non_printable = sum(
        1 for c in document_content if ord(c) > 127
    )
    non_printable_ratio = non_printable / max(len(document_content), 1)
    if non_printable_ratio > 0.05:
        issues.append(
            f"High non-printable character ratio ({non_printable_ratio:.2%}) - "
            "possible encoding corruption"
        )

    # Check for common watermark/stamp text patterns
    watermark_patterns = ["draft", "confidential", "sample", "copy", "void"]
    content_lower = document_content.lower()
    detected_watermarks = [
        p for p in watermark_patterns if content_lower.count(p) > 3
    ]
    if detected_watermarks:
        issues.append(
            f"Possible watermark text detected: {', '.join(detected_watermarks)}"
        )

    overall_status = "pass"
    if issues:
        overall_status = "warning" if len(issues) <= 2 else "fail"

    result = f"""Document Cleanliness Assessment
=================================
Overall Status: {overall_status.upper()}

Issues Detected: {len(issues)}

"""
    if issues:
        result += "Findings:\n"
        for issue in issues:
            result += f"  - {issue}\n"
    else:
        result += "Findings: Document appears clean with no artifacts or corruption detected.\n"

    result += f"""
Metrics:
  Control Characters: {control_chars}
  Non-Printable Character Ratio: {non_printable_ratio:.2%}
  Repeated Pattern Instances: {len(repeated_patterns)}
"""
    return result
