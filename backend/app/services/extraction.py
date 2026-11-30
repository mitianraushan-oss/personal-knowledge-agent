import email
import io
import mimetypes
from dataclasses import dataclass, field
from email import policy
from pathlib import Path

from app.config import get_settings


@dataclass(slots=True)
class ExtractedDocument:
    title: str
    text: str
    mime_type: str
    attachments: list[bytes] = field(default_factory=list)
    attachment_names: list[str] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)


def _ocr_images(data: bytes) -> str:
    try:
        import pytesseract
        from PIL import Image

        return pytesseract.image_to_string(
            Image.open(io.BytesIO(data)), lang=get_settings().ocr_language
        ).strip()
    except (ImportError, OSError) as exc:
        return f"[OCR not available: {exc}]"


def extract_pdf(data: bytes) -> tuple[str, dict[str, str]]:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        text_parts = [(page.extract_text() or "").strip() for page in reader.pages]
        metadata = reader.metadata or {}
        text = "\n\n".join(part for part in text_parts if part)
        if not text.strip():
            try:
                import fitz

                pdf = fitz.open(stream=data, filetype="pdf")
                text = "\n".join(
                    _ocr_images(page.get_pixmap(dpi=200).tobytes("png")) for page in pdf
                )
            except (ImportError, RuntimeError, ValueError) as exc:
                text = f"[PDF OCR not available: {exc}]"
        return text, {str(key): str(value) for key, value in metadata.items()}
    except ImportError as exc:
        raise RuntimeError("PDF extraction requires pypdf") from exc


def extract_docx(data: bytes) -> tuple[str, dict[str, str]]:
    try:
        from docx import Document

        document = Document(io.BytesIO(data))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        core = document.core_properties
        return text, {
            "author": core.author or "",
            "title": core.title or "",
            "subject": core.subject or "",
        }
    except ImportError as exc:
        raise RuntimeError("DOCX extraction requires python-docx") from exc


def extract_email(data: bytes) -> ExtractedDocument:
    message = email.message_from_bytes(data, policy=policy.default)
    body_parts: list[str] = []
    attachments: list[bytes] = []
    names: list[str] = []
    for part in message.walk():
        if part.is_multipart():
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        filename = part.get_filename()
        if filename:
            attachments.append(payload)
            names.append(filename)
        elif part.get_content_type() == "text/plain":
            body_parts.append(payload.decode(part.get_content_charset() or "utf-8", "replace"))
        elif part.get_content_type() == "text/html":
            from bs4 import BeautifulSoup

            body_parts.append(BeautifulSoup(payload, "html.parser").get_text("\n"))
    subject = str(message.get("subject") or "Email")
    return ExtractedDocument(
        title=subject,
        text="\n".join(body_parts),
        mime_type="message/rfc822",
        attachments=attachments,
        attachment_names=names,
        metadata={
            "from": str(message.get("from") or ""),
            "to": str(message.get("to") or ""),
            "date": str(message.get("date") or ""),
            "message_id": str(message.get("message-id") or ""),
        },
    )


def extract_pst(path: str) -> list[ExtractedDocument]:
    try:
        import pypff
    except ImportError as exc:
        raise RuntimeError(
            "PST ingestion is not configured: install backend[office] with libpff support"
        ) from exc
    archive = pypff.file()
    archive.open(path)
    documents: list[ExtractedDocument] = []

    def visit(folder: object) -> None:
        for index in range(folder.get_number_of_sub_folders()):  # type: ignore[attr-defined]
            visit(folder.get_sub_folder(index))  # type: ignore[attr-defined]
        for index in range(folder.get_number_of_sub_messages()):  # type: ignore[attr-defined]
            message = folder.get_sub_message(index)  # type: ignore[attr-defined]
            body = message.get_plain_text_body() or message.get_html_body() or ""
            if isinstance(body, bytes):
                body = body.decode("utf-8", "replace")
            attachment_data: list[bytes] = []
            attachment_names: list[str] = []
            for attachment_index in range(message.get_number_of_attachments()):
                attachment = message.get_attachment(attachment_index)
                attachment_data.append(attachment.read_buffer(attachment.get_size()))
                attachment_names.append(attachment.get_long_filename() or "attachment")
            documents.append(
                ExtractedDocument(
                    title=str(message.get_subject() or "PST message"),
                    text=str(body),
                    mime_type="application/vnd.ms-outlook",
                    attachments=attachment_data,
                    attachment_names=attachment_names,
                    metadata={"sender": str(message.get_sender_name() or "")},
                )
            )

    visit(archive.get_root_folder())
    archive.close()
    return documents


def extract_bytes(name: str, data: bytes, declared_mime: str | None = None) -> ExtractedDocument:
    suffix = Path(name).suffix.lower()
    mime_type = declared_mime or mimetypes.guess_type(name)[0] or "application/octet-stream"
    if suffix == ".eml" or mime_type == "message/rfc822":
        return extract_email(data)
    if suffix == ".pdf" or mime_type == "application/pdf":
        text, metadata = extract_pdf(data)
    elif suffix == ".docx":
        text, metadata = extract_docx(data)
    elif suffix in {
        ".txt",
        ".md",
        ".markdown",
        ".csv",
        ".json",
        ".xml",
        ".yaml",
        ".yml",
        ".html",
        ".htm",
    }:
        text, metadata = data.decode("utf-8", "replace"), {}
        if suffix in {".html", ".htm"}:
            from bs4 import BeautifulSoup

            text = BeautifulSoup(text, "html.parser").get_text("\n")
    elif mime_type.startswith("image/") or suffix in {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}:
        text, metadata = _ocr_images(data), {"ocr": "true"}
    else:
        raise ValueError(f"Unsupported document type: {name} ({mime_type})")
    return ExtractedDocument(Path(name).name, text, mime_type, metadata=metadata)
