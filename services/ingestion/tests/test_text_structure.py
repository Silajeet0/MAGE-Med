import hashlib
import json
import unicodedata
from uuid import UUID

import pytest
from mage_med_contracts import SourceFormat
from mage_med_ingestion import (
    ClinicalTextError,
    chunk_clinical_text,
    clean_clinical_text,
    parse_text_document,
)
from mage_med_ingestion.text_structure import (
    TextSpan,
    normalize_with_offsets,
    paragraph_spans,
    section_spans,
    sentence_spans,
)


def test_sentence_and_paragraph_spans_preserve_negation_decimals_and_abbreviations() -> None:
    text = "Dr. Fiction reports no fever. Value is 7.2 units.\n\nUncertain history remains."
    whole = TextSpan(0, len(text))
    paragraphs = paragraph_spans(text, whole)
    assert len(paragraphs) == 2
    sentences = sentence_spans(text, paragraphs[0])
    assert [text[item.start : item.end] for item in sentences] == [
        "Dr. Fiction reports no fever. ",
        "Value is 7.2 units.\n\n",
    ]
    assert "".join(text[item.start : item.end] for item in paragraphs) == text


def test_normalization_tracks_crlf_unicode_controls_and_original_intervals() -> None:
    original = "  History:\r\nCafe\u0301  \r\n\r\n\r\nNo\x01 fever.  "
    result = normalize_with_offsets(original)
    assert result.text == "History:\nCafé\n\nNo fever."
    accent = result.text.index("é")
    start, end = result.origins[accent]
    assert original[start:end] == "e\u0301"
    newline = result.text.index("\n")
    assert original[slice(*result.origins[newline])] == "\r\n"
    assert len(result.origins) == len(result.text)
    for character, (start, end) in zip(result.text, result.origins, strict=True):
        assert character in unicodedata.normalize("NFC", original[start:end]).replace("\r\n", "\n")
    assert normalize_with_offsets("\u1100\u1161\u11a8").text == "각"


def test_chunking_never_crosses_sections_is_bounded_and_has_stable_source_offsets() -> None:
    original = (
        "  HISTORY:\r\n" + "SYNTHETIC. No fever. " * 200 + "\r\n\r\nAssessment:\r\nUncertain."
    )
    cleaned = clean_clinical_text(original)
    chunks = chunk_clinical_text(
        UUID(int=42),
        cleaned,
        max_characters=96,
        overlap_characters=12,
        extract_sections=True,
        original_text=original,
    )
    assert chunks == chunk_clinical_text(
        UUID(int=42),
        cleaned,
        max_characters=96,
        overlap_characters=12,
        extract_sections=True,
        original_text=original,
    )
    assert len({chunk.internal_id for chunk in chunks}) == len(chunks)
    sections = section_spans(cleaned)
    assert [section.section for section in sections] == ["HISTORY", "Assessment"]
    covered: set[int] = set()
    for chunk in chunks:
        assert 0 < len(chunk.text) <= 96
        assert cleaned[chunk.start_offset : chunk.end_offset] == chunk.text
        assert hashlib.sha256(chunk.text.encode()).hexdigest() == chunk.sha256
        assert chunk.original_start_offset is not None and chunk.original_end_offset is not None
        assert 0 <= chunk.original_start_offset < chunk.original_end_offset <= len(original)
        assert any(
            section.start <= chunk.start_offset < chunk.end_offset <= section.end
            for section in sections
        )
        assert chunk.chunker_version == "structure-1.0.0"
        covered.update(range(chunk.start_offset, chunk.end_offset))
    assert covered == set(range(len(cleaned)))


def test_paragraphs_are_preferred_and_long_tokens_use_bounded_fallback() -> None:
    text = "SYNTHETIC first paragraph.\n\nSecond paragraph is longer than the remaining space."
    chunks = chunk_clinical_text(
        UUID(int=3), text, max_characters=55, overlap_characters=0, extract_sections=False
    )
    assert chunks[0].text == "SYNTHETIC first paragraph.\n\n"
    token = "X" * 4096
    chunks = chunk_clinical_text(
        UUID(int=4), token, max_characters=100, overlap_characters=0, extract_sections=False
    )
    assert "".join(chunk.text for chunk in chunks) == token
    assert all(len(chunk.text) <= 100 for chunk in chunks)


@pytest.mark.parametrize(
    "source_format, content",
    [
        (
            SourceFormat.JSON,
            b'[{"id":"same","text":"SYNTHETIC A"},{"id":"same","text":"SYNTHETIC B"}]',
        ),
        (SourceFormat.JSON, b'{"text":"one","text":"two"}'),
        (SourceFormat.CSV, b"id,text,text\n1,one,two\n"),
        (SourceFormat.CSV, b"id,text\n1,one,extra\n"),
        (SourceFormat.CSV, b'id,text\n1,"unterminated'),
        (SourceFormat.JSON, b"[]"),
        (SourceFormat.CSV, b"id,text\n"),
        (SourceFormat.JSON, b'{"id":12,"text":"SYNTHETIC"}'),
    ],
)
def test_ambiguous_or_empty_documents_are_rejected(
    source_format: SourceFormat, content: bytes
) -> None:
    with pytest.raises(ClinicalTextError):
        parse_text_document(content, source_format=source_format, max_bytes=1024, max_notes=10)


def test_content_derived_ids_do_not_overwrite_distinct_anonymous_notes() -> None:
    _, notes = parse_text_document(
        json.dumps([{"text": "SYNTHETIC one"}, {"text": "SYNTHETIC two"}]).encode(),
        source_format=SourceFormat.JSON,
        max_bytes=1024,
        max_notes=10,
    )
    assert notes[0].source_id != notes[1].source_id


def test_csv_field_larger_than_standard_library_default_remains_within_upload_limit() -> None:
    content = b'id,text\nlong,"' + b"SYNTHETIC long note. " * 7000 + b'"\n'
    _, notes = parse_text_document(
        content, source_format=SourceFormat.CSV, max_bytes=200000, max_notes=1
    )
    assert len(notes[0].original_text) == 147000
