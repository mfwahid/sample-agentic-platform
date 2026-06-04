import json
import os
import tempfile

import pytest
from pypdf import PdfWriter

from agentic_platform.tool.pdf_verification.pdf_verification_tool import (
    PdfVerificationInput,
    PdfVerificationResult,
    verify_pdf,
)


@pytest.fixture
def valid_pdf_path():
    """Create a simple valid PDF file for testing."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.add_blank_page(width=612, height=792)

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        writer.write(f)
        path = f.name

    yield path
    os.unlink(path)


@pytest.fixture
def pdf_with_metadata_path():
    """Create a PDF with metadata for testing."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.add_metadata(
        {
            "/Title": "Test Document",
            "/Author": "Test Author",
            "/Subject": "Testing",
            "/Creator": "Test Creator",
            "/Producer": "Test Producer",
        }
    )

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        writer.write(f)
        path = f.name

    yield path
    os.unlink(path)


@pytest.fixture
def encrypted_pdf_path():
    """Create an encrypted PDF for testing."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt("password")

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        writer.write(f)
        path = f.name

    yield path
    os.unlink(path)


@pytest.fixture
def corrupt_file_path():
    """Create a corrupt file that is not a valid PDF."""
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False, mode="w") as f:
        f.write("This is not a valid PDF file content.")
        path = f.name

    yield path
    os.unlink(path)


class TestPdfVerificationInput:
    def test_valid_input(self):
        input_data = PdfVerificationInput(file_path="/some/path.pdf")
        assert input_data.file_path == "/some/path.pdf"


class TestPdfVerificationResult:
    def test_valid_result(self):
        result = PdfVerificationResult(
            is_valid=True,
            page_count=5,
            is_encrypted=False,
            metadata={"/Title": "Test"},
            errors=[],
            warnings=[],
        )
        assert result.is_valid is True
        assert result.page_count == 5
        assert result.is_encrypted is False
        assert result.metadata == {"/Title": "Test"}
        assert result.errors == []
        assert result.warnings == []

    def test_result_with_errors(self):
        result = PdfVerificationResult(
            is_valid=False,
            page_count=0,
            is_encrypted=False,
            metadata={},
            errors=["File not found"],
            warnings=["Some warning"],
        )
        assert result.is_valid is False
        assert result.errors == ["File not found"]
        assert result.warnings == ["Some warning"]


class TestVerifyPdf:
    def test_valid_pdf(self, valid_pdf_path):
        input_data = PdfVerificationInput(file_path=valid_pdf_path)
        result_str = verify_pdf(input_data)
        result = json.loads(result_str)

        assert result["is_valid"] is True
        assert result["page_count"] == 2
        assert result["is_encrypted"] is False
        assert result["errors"] == []

    def test_nonexistent_file(self):
        input_data = PdfVerificationInput(file_path="/nonexistent/path/file.pdf")
        result_str = verify_pdf(input_data)
        result = json.loads(result_str)

        assert result["is_valid"] is False
        assert result["page_count"] == 0
        assert any("File not found" in e for e in result["errors"])

    def test_corrupt_file(self, corrupt_file_path):
        input_data = PdfVerificationInput(file_path=corrupt_file_path)
        result_str = verify_pdf(input_data)
        result = json.loads(result_str)

        assert result["is_valid"] is False
        assert len(result["errors"]) > 0

    def test_metadata_extraction(self, pdf_with_metadata_path):
        input_data = PdfVerificationInput(file_path=pdf_with_metadata_path)
        result_str = verify_pdf(input_data)
        result = json.loads(result_str)

        assert result["is_valid"] is True
        assert result["metadata"]["/Title"] == "Test Document"
        assert result["metadata"]["/Author"] == "Test Author"
        assert result["metadata"]["/Subject"] == "Testing"
        assert result["metadata"]["/Creator"] == "Test Creator"
        assert result["metadata"]["/Producer"] == "Test Producer"

    def test_encrypted_pdf(self, encrypted_pdf_path):
        input_data = PdfVerificationInput(file_path=encrypted_pdf_path)
        result_str = verify_pdf(input_data)
        result = json.loads(result_str)

        assert result["is_encrypted"] is True
        assert result["is_valid"] is False
        assert any("encrypted" in w.lower() for w in result["warnings"])
        assert any("Cannot decrypt" in e for e in result["errors"])

    def test_path_traversal_rejected(self):
        input_data = PdfVerificationInput(file_path="../../etc/secrets.pdf")
        result_str = verify_pdf(input_data)
        result = json.loads(result_str)

        assert result["is_valid"] is False
        assert any("path traversal" in e for e in result["errors"])

    def test_non_pdf_extension_rejected(self):
        input_data = PdfVerificationInput(file_path="/some/path/file.txt")
        result_str = verify_pdf(input_data)
        result = json.loads(result_str)

        assert result["is_valid"] is False
        assert any(".pdf" in e for e in result["errors"])

    def test_returns_json_string(self, valid_pdf_path):
        input_data = PdfVerificationInput(file_path=valid_pdf_path)
        result_str = verify_pdf(input_data)

        assert isinstance(result_str, str)
        parsed = json.loads(result_str)
        assert "is_valid" in parsed
        assert "page_count" in parsed
        assert "is_encrypted" in parsed
        assert "metadata" in parsed
        assert "errors" in parsed
        assert "warnings" in parsed
