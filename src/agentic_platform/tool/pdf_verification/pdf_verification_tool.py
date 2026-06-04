import os

from pydantic import BaseModel
from pypdf import PdfReader
from pypdf.errors import PdfReadError


class PdfVerificationInput(BaseModel):
    file_path: str
    check_signatures: bool = False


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
                reader.decrypt("")
            except Exception:
                errors.append("Cannot decrypt PDF without password")
                result = PdfVerificationResult(
                    is_valid=True,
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
