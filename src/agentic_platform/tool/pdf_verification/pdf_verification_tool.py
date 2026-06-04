import os

from pydantic import BaseModel
from pypdf import PdfReader
from pypdf.errors import PdfReadError


class PdfVerificationInput(BaseModel):
    file_path: str


class PdfVerificationResult(BaseModel):
    is_valid: bool
    page_count: int
    is_encrypted: bool
    metadata: dict
    errors: list[str]
    warnings: list[str]


def verify_pdf(input_data: PdfVerificationInput) -> str:
    """Verify a PDF file and return a JSON-serialized PdfVerificationResult."""
    errors: list[str] = []
    warnings: list[str] = []
    page_count = 0
    is_encrypted = False
    metadata: dict = {}
    is_valid = False

    file_path = input_data.file_path

    # Basic path validation: reject path traversal sequences
    if ".." in file_path:
        errors.append("Invalid file path: path traversal is not allowed")
        result = PdfVerificationResult(
            is_valid=False,
            page_count=page_count,
            is_encrypted=is_encrypted,
            metadata=metadata,
            errors=errors,
            warnings=warnings,
        )
        return result.model_dump_json()

    # Restrict to .pdf extension
    if not file_path.lower().endswith(".pdf"):
        errors.append("Invalid file path: only .pdf files are allowed")
        result = PdfVerificationResult(
            is_valid=False,
            page_count=page_count,
            is_encrypted=is_encrypted,
            metadata=metadata,
            errors=errors,
            warnings=warnings,
        )
        return result.model_dump_json()

    if not os.path.exists(file_path):
        errors.append(f"File not found: {file_path}")
        result = PdfVerificationResult(
            is_valid=False,
            page_count=page_count,
            is_encrypted=is_encrypted,
            metadata=metadata,
            errors=errors,
            warnings=warnings,
        )
        return result.model_dump_json()

    try:
        reader = PdfReader(file_path)

        is_encrypted = reader.is_encrypted

        if is_encrypted:
            warnings.append("PDF is encrypted")
            try:
                decrypt_result = reader.decrypt("")
                if decrypt_result == 0:
                    errors.append("Cannot decrypt PDF without password")
                    result = PdfVerificationResult(
                        is_valid=False,
                        page_count=0,
                        is_encrypted=True,
                        metadata=metadata,
                        errors=errors,
                        warnings=warnings,
                    )
                    return result.model_dump_json()
            except Exception:
                errors.append("Cannot decrypt PDF without password")
                result = PdfVerificationResult(
                    is_valid=False,
                    page_count=0,
                    is_encrypted=True,
                    metadata=metadata,
                    errors=errors,
                    warnings=warnings,
                )
                return result.model_dump_json()

        page_count = len(reader.pages)

        if reader.metadata:
            raw_metadata = reader.metadata
            for key in ["/Title", "/Author", "/Subject", "/Creator", "/Producer"]:
                value = raw_metadata.get(key)
                if value is not None:
                    metadata[key] = str(value)

        is_valid = True

    except PdfReadError as e:
        errors.append(f"Invalid PDF structure: {e}")
    except Exception as e:
        errors.append(f"Error reading PDF: {e}")

    result = PdfVerificationResult(
        is_valid=is_valid,
        page_count=page_count,
        is_encrypted=is_encrypted,
        metadata=metadata,
        errors=errors,
        warnings=warnings,
    )
    return result.model_dump_json()
