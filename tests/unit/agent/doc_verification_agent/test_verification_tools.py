"""Tests for verification_tools.py

Tests the four verification tool functions directly.
"""
import pytest

from agentic_platform.agent.doc_verification_agent.tool.verification_tools import (
    check_document_integrity,
    check_document_quality,
    check_document_clarity,
    check_document_cleanliness,
)


class TestCheckDocumentIntegrity:
    """Tests for check_document_integrity tool."""

    def test_returns_structured_result(self):
        """Test that integrity check returns structured assessment."""
        content = "Name: John Doe\nDate: 2024-01-15\nSignature: J.Doe\nAccount: 12345\nAmount: $50000\nAddress: 123 Main St"
        result = check_document_integrity(document_content=content)

        assert "Document Integrity Assessment" in result
        assert "Overall Status:" in result
        assert "Completeness:" in result
        assert "Format Consistency:" in result
        assert "Required Fields:" in result

    def test_detects_present_required_fields(self):
        """Test that present required fields are identified."""
        content = "Name: John Doe\nDate: 2024-01-15\nSignature: signed\nAccount: 12345\nAmount: $1000\nAddress: 123 St"
        result = check_document_integrity(document_content=content)

        assert "PASS" in result
        assert "name" in result.lower()
        assert "date" in result.lower()

    def test_detects_missing_required_fields(self):
        """Test that missing required fields trigger a warning."""
        content = "This is a document with no standard lending fields present at all in the text body."
        result = check_document_integrity(document_content=content)

        assert "WARNING" in result
        assert "Missing:" in result

    def test_detects_truncated_document(self):
        """Test that a short/truncated document is flagged."""
        content = "Short..."
        result = check_document_integrity(document_content=content)

        assert "FAIL" in result
        assert "truncated" in result.lower() or "incomplete" in result.lower()

    def test_detects_excessive_blank_lines(self):
        """Test that excessive blank lines are flagged as format issues."""
        content = "Name: John\n\n\n\nDate: today\n\n\n\nSignature: yes\n\n\n\nAccount: 123\n\n\n\nAmount: 100\nAddress: here"
        result = check_document_integrity(document_content=content)

        assert "WARNING" in result or "formatting" in result.lower()

    def test_handles_empty_input(self):
        """Test that empty input is handled gracefully."""
        result = check_document_integrity(document_content="")

        assert "Document Integrity Assessment" in result
        assert "FAIL" in result


class TestCheckDocumentQuality:
    """Tests for check_document_quality tool."""

    def test_returns_structured_result(self):
        """Test that quality check returns structured assessment."""
        content = "This is a sample document with enough content to be assessed.\n" * 20
        result = check_document_quality(document_content=content)

        assert "Document Quality Assessment" in result
        assert "Overall Status:" in result
        assert "Readability Score:" in result
        assert "Estimated Resolution:" in result
        assert "Scan Quality:" in result

    def test_high_quality_for_long_content(self):
        """Test that long, well-formatted content gets high quality rating."""
        content = "This is a well-formatted document with proper sentence structure and good readability.\n" * 20
        result = check_document_quality(document_content=content)

        assert "high" in result.lower() or "good" in result.lower()
        assert "PASS" in result

    def test_low_quality_for_short_content(self):
        """Test that very short content gets low quality rating."""
        content = "x y"
        result = check_document_quality(document_content=content)

        assert "low" in result.lower() or "poor" in result.lower()

    def test_medium_quality_for_moderate_content(self):
        """Test medium-length content gets appropriate quality rating."""
        content = "This is a moderately sized document that has some content.\n" * 5
        result = check_document_quality(document_content=content)

        assert "medium" in result.lower() or "acceptable" in result.lower()

    def test_handles_empty_input(self):
        """Test that empty input is handled gracefully."""
        result = check_document_quality(document_content="")

        assert "Document Quality Assessment" in result
        assert "Word Count:" in result


class TestCheckDocumentClarity:
    """Tests for check_document_clarity tool."""

    def test_returns_structured_result(self):
        """Test that clarity check returns structured assessment."""
        content = "This is a clear and legible document with no issues."
        result = check_document_clarity(document_content=content)

        assert "Document Clarity Assessment" in result
        assert "Overall Status:" in result
        assert "Legibility Issues Found:" in result
        assert "Consistency Issues Found:" in result

    def test_clean_document_passes(self):
        """Test that a clean document passes clarity check."""
        content = "John Doe\n123 Main Street\nDate: 01/15/2024\nAmount: $50,000"
        result = check_document_clarity(document_content=content)

        assert "PASS" in result
        assert "None detected" in result

    def test_detects_ambiguous_content(self):
        """Test that ambiguous content phrases are detected."""
        content = "The name on the document is illegible and the date is unclear."
        result = check_document_clarity(document_content=content)

        assert "WARNING" in result or "FAIL" in result
        assert "illegible" in result.lower() or "unclear" in result.lower()

    def test_detects_ocr_artifacts(self):
        """Test that OCR artifacts are detected."""
        content = "Name: John Doe ||| Account: 12345 ### Amount: $1000"
        result = check_document_clarity(document_content=content)

        assert "OCR artifact" in result or "WARNING" in result

    def test_detects_inconsistent_date_formats(self):
        """Test that mixed date formats are flagged."""
        content = "Start date: 01/15/2024\nEnd date: 15-02-2024"
        result = check_document_clarity(document_content=content)

        assert "Inconsistent date formats" in result or "Consistency Issues" in result

    def test_handles_empty_input(self):
        """Test that empty input is handled gracefully."""
        result = check_document_clarity(document_content="")

        assert "Document Clarity Assessment" in result


class TestCheckDocumentCleanliness:
    """Tests for check_document_cleanliness tool."""

    def test_returns_structured_result(self):
        """Test that cleanliness check returns structured assessment."""
        content = "This is a clean document with no artifacts."
        result = check_document_cleanliness(document_content=content)

        assert "Document Cleanliness Assessment" in result
        assert "Overall Status:" in result
        assert "Issues Detected:" in result

    def test_clean_document_passes(self):
        """Test that a clean document passes cleanliness check."""
        content = "Name: John Doe\nDate: 2024-01-15\nAccount: 12345\nAmount: $50000"
        result = check_document_cleanliness(document_content=content)

        assert "PASS" in result
        assert "Document appears clean" in result

    def test_detects_repeated_characters(self):
        """Test that repeated character sequences are detected as artifacts."""
        content = "Name: John Doe\naaaaaaaa\nDate: 2024-01-15"
        result = check_document_cleanliness(document_content=content)

        assert "WARNING" in result or "Repeated character" in result

    def test_detects_excessive_whitespace(self):
        """Test that excessive whitespace blocks are detected."""
        content = "Name: John Doe          " + " " * 15 + "Date: 2024-01-15"
        result = check_document_cleanliness(document_content=content)

        assert "whitespace" in result.lower() or "WARNING" in result

    def test_detects_watermark_patterns(self):
        """Test that repeated watermark text is detected."""
        content = "DRAFT document DRAFT content DRAFT page DRAFT section DRAFT version"
        result = check_document_cleanliness(document_content=content)

        assert "watermark" in result.lower() or "draft" in result.lower()

    def test_handles_empty_input(self):
        """Test that empty input is handled gracefully."""
        result = check_document_cleanliness(document_content="")

        assert "Document Cleanliness Assessment" in result
