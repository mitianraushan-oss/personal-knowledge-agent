from email.message import EmailMessage

from app.services.chunking import chunk_text, estimate_tokens
from app.services.extraction import extract_bytes


def test_chunking_preserves_overlap_and_order():
    text = ". ".join(f"Sentence {index}" for index in range(100))
    chunks = chunk_text(text, target_chars=120, overlap=30)

    assert len(chunks) > 1
    assert all(chunk for chunk in chunks)
    assert any(chunks[index + 1][:20] in chunks[index] for index in range(len(chunks) - 1))
    assert estimate_tokens(chunks[0]) == max(1, (len(chunks[0]) + 3) // 4)


def test_email_extractor_collects_attachments():
    message = EmailMessage()
    message["Subject"] = "Quarterly research"
    message["From"] = "sender@example.com"
    message["To"] = "person@example.com"
    message.set_content("The report is attached.")
    message.add_attachment(
        b"Important attachment", maintype="text", subtype="plain", filename="notes.txt"
    )

    result = extract_bytes("research.eml", message.as_bytes())

    assert result.title == "Quarterly research"
    assert "report is attached" in result.text
    assert result.attachment_names == ["notes.txt"]
    assert result.attachments == [b"Important attachment"]
