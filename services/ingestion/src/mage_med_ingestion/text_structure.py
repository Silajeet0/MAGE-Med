"""Deterministic text spans; heuristics describe structure, never clinical facts."""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left, bisect_right
from dataclasses import dataclass

CHUNKER_VERSION = "structure-1.0.0"
_HEADING = re.compile(
    r"^(?:[A-Z][A-Z0-9 /&_-]{2,63}:?|"
    r"(?i:history|history of present illness|hpi|assessment(?: and plan)?|plan|"
    r"subjective|objective|examination|medications|allergies|results|impression|"
    r"chief complaint|past medical history|review of systems|follow[- ]up):)$",
)
_ABBREVIATIONS = frozenset({"dr", "mr", "mrs", "ms", "prof", "vs", "etc", "e.g", "i.e"})


@dataclass(frozen=True, slots=True)
class TextSpan:
    start: int
    end: int
    section: str | None = None


@dataclass(frozen=True, slots=True)
class NormalizedText:
    text: str
    # Each cleaned code point maps to a containing original code-point interval.
    origins: tuple[tuple[int, int], ...]


def normalize_with_offsets(original: str) -> NormalizedText:
    """Apply NFC/whitespace cleanup while retaining original character intervals."""

    tokens: list[tuple[str, int, int]] = []
    index = 0
    while index < len(original):
        end = index + 1
        # Combining sequences and Hangul Jamo can compose into a single NFC point.
        while end < len(original):
            next_character = original[end]
            if unicodedata.combining(next_character):
                end += 1
                continue
            previous = unicodedata.normalize("NFC", original[index:end])
            if unicodedata.normalize("NFC", previous[-1:] + next_character) == previous[
                -1:
            ] + unicodedata.normalize("NFC", next_character):
                break
            end += 1
        normalized = unicodedata.normalize("NFC", original[index:end])
        tokens.extend((character, index, end) for character in normalized)
        index = end

    cleaned: list[tuple[str, int, int]] = []
    index = 0
    while index < len(tokens):
        character, start, end = tokens[index]
        if character == "\r":
            character = "\n"
            if index + 1 < len(tokens) and tokens[index + 1][0] == "\n":
                index += 1
                end = tokens[index][2]
        index += 1
        if character not in {"\n", "\t"} and ord(character) < 32:
            continue
        if character == "\n":
            while cleaned and cleaned[-1][0] != "\n" and cleaned[-1][0].isspace():
                cleaned.pop()
            if len(cleaned) >= 2 and cleaned[-1][0] == cleaned[-2][0] == "\n":
                continue
        cleaned.append((character, start, end))
    start = 0
    end = len(cleaned)
    while start < end and cleaned[start][0].isspace():
        start += 1
    while end > start and cleaned[end - 1][0].isspace():
        end -= 1
    selected = cleaned[start:end]
    return NormalizedText(
        text="".join(item[0] for item in selected),
        origins=tuple((item[1], item[2]) for item in selected),
    )


def section_spans(text: str, *, identify: bool = True) -> tuple[TextSpan, ...]:
    """Recognize standalone uppercase headings and a small common heading list."""

    headings: list[tuple[int, str]] = []
    cursor = 0
    if identify:
        for line in text.splitlines(keepends=True):
            label = line.strip()
            if _HEADING.fullmatch(label) and (label.endswith(":") or label.isupper()):
                headings.append((cursor, label.rstrip(":")))
            cursor += len(line)
    starts: list[tuple[int, str | None]] = []
    if not headings or headings[0][0] > 0:
        starts.append((0, None))
    starts.extend(headings)
    return tuple(
        TextSpan(start, starts[index + 1][0] if index + 1 < len(starts) else len(text), label)
        for index, (start, label) in enumerate(starts)
        if start < len(text)
    )


def paragraph_spans(text: str, span: TextSpan) -> tuple[TextSpan, ...]:
    """Split on blank lines, retaining separators in the preceding span."""

    starts = [span.start]
    starts.extend(
        match.end() for match in re.compile(r"\n[ \t]*\n+").finditer(text, span.start, span.end)
    )
    return tuple(
        TextSpan(start, starts[index + 1] if index + 1 < len(starts) else span.end, span.section)
        for index, start in enumerate(starts)
        if start < span.end
    )


def sentence_spans(text: str, span: TextSpan) -> tuple[TextSpan, ...]:
    """Use punctuation/newline boundaries, protecting decimals and common abbreviations."""

    starts = [span.start]
    for match in re.compile(r'[.!?]+[\)\]"\u201d\u2019]*\s+|\n+').finditer(
        text, span.start, span.end
    ):
        punctuation = text[match.start()]
        if punctuation == ".":
            prefix = text[max(span.start, match.start() - 16) : match.start()]
            word = re.search(r"([\w.]+)$", prefix)
            if word and (word[1].casefold() in _ABBREVIATIONS or len(word[1]) == 1):
                continue
        starts.append(match.end())
    return tuple(
        TextSpan(start, starts[index + 1] if index + 1 < len(starts) else span.end, span.section)
        for index, start in enumerate(starts)
        if start < span.end
    )


def chunk_spans(
    text: str, *, maximum: int, overlap: int, identify_sections: bool
) -> tuple[TextSpan, ...]:
    """Prefer sections, then paragraphs, sentences, whitespace, and bounded hard splits."""

    if maximum < 1 or overlap < 0 or overlap >= maximum:
        raise ValueError("chunk size must be positive and overlap smaller than chunk size")
    chunks: list[TextSpan] = []
    for section in section_spans(text, identify=identify_sections):
        paragraphs = paragraph_spans(text, section)
        paragraph_ends = [paragraph.end for paragraph in paragraphs]
        sentence_ends = [
            sentence.end for paragraph in paragraphs for sentence in sentence_spans(text, paragraph)
        ]
        start = section.start
        while start < section.end:
            limit = min(start + maximum, section.end)
            end = limit
            if limit < section.end:
                # Require progress beyond the overlap to avoid many tiny repeat chunks.
                minimum = start + overlap
                for boundaries in (paragraph_ends, sentence_ends):
                    candidate = bisect_right(boundaries, limit) - 1
                    if candidate >= 0 and boundaries[candidate] > minimum:
                        end = boundaries[candidate]
                        break
                else:
                    whitespace = max(text.rfind(" ", start, limit), text.rfind("\n", start, limit))
                    if whitespace >= minimum:
                        end = whitespace + 1
            chunks.append(TextSpan(start, end, section.section))
            if end == section.end:
                break
            target = end - overlap
            candidate = bisect_left(sentence_ends, target)
            if candidate < len(sentence_ends) and sentence_ends[candidate] < end:
                start = sentence_ends[candidate]
            else:
                # Keep overlap within its budget and avoid starting inside a word when possible.
                whitespace_match = re.search(r"\s+", text[target:end]) if overlap else None
                start = target + whitespace_match.end() if whitespace_match else target
    return tuple(chunks)
