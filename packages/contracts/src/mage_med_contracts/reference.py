"""Versioned local reference packages; never patient records or generated knowledge."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, model_validator

from mage_med_contracts.embeddings import ReferenceLicense

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")]
Checksum = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
ConceptCategory = Literal[
    "Disease",
    "Symptom",
    "ClinicalFinding",
    "LaboratoryTest",
    "Biomarker",
    "Medication",
    "ClinicalConcept",
    "TerminologyCode",
]


class ReferenceContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CorpusFile(ReferenceContract):
    path: str = Field(min_length=1, max_length=512)
    sha256: Checksum


class SourceSpan(ReferenceContract):
    document_id: Identifier
    start_offset: int = Field(ge=0, strict=True)
    end_offset: int = Field(gt=0, strict=True)
    quote: str = Field(min_length=1, max_length=4096)

    @model_validator(mode="after")
    def ordered(self) -> "SourceSpan":
        if self.end_offset <= self.start_offset:
            raise ValueError("reference span must be ordered")
        return self


class BiomedicalConcept(ReferenceContract):
    concept_id: Identifier
    label: str = Field(min_length=1, max_length=256)
    category: ConceptCategory
    aliases: list[str] = Field(default_factory=list, max_length=20)
    system: HttpUrl | None = None
    code: str | None = Field(default=None, min_length=1, max_length=128)
    terminology_version: str | None = Field(default=None, min_length=1, max_length=128)
    source: SourceSpan
    curation: Literal["candidate", "reviewed"] = "candidate"
    curator: str = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def coding(self) -> "BiomedicalConcept":
        if (self.system is None) != (self.code is None):
            raise ValueError("terminology system and code must be supplied together")
        if self.terminology_version and self.code is None:
            raise ValueError("terminology version requires a supplied code")
        if any(not a.strip() or len(a) > 256 for a in [self.label, *self.aliases]):
            raise ValueError("concept labels and aliases must be nonempty bounded strings")
        return self


class BiomedicalRelationship(ReferenceContract):
    relationship_id: Identifier
    source_id: Identifier
    target_id: Identifier
    kind: Literal["MAPS_TO", "ASSOCIATED_WITH"]
    source: SourceSpan
    curation: Literal["candidate", "reviewed"] = "candidate"
    curator: str = Field(min_length=1, max_length=128)
    causal: Literal[False] = False


class CorpusDocument(CorpusFile):
    document_id: Identifier
    title: str = Field(min_length=1, max_length=512)
    publisher: str = Field(min_length=1, max_length=256)
    source_url: HttpUrl
    publication_date: date | None
    source_updated_date: date | None = None
    version: str = Field(min_length=1, max_length=128)
    version_basis: Literal["publisher_version", "retrieved_snapshot"]
    license: ReferenceLicense
    permission: CorpusFile
    permission_url: HttpUrl
    attribution: str = Field(min_length=1, max_length=1024)
    upstream_sha256: Checksum
    extraction: str = Field(min_length=1, max_length=512)
    synthetic: bool = False


class CorpusManifest(ReferenceContract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    corpus_id: Identifier
    corpus_version: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=512)
    retrieved_at: AwareDatetime
    curator: str = Field(min_length=1, max_length=128)
    synthetic: bool
    documents: list[CorpusDocument] = Field(min_length=1, max_length=20)
    concepts: CorpusFile
    relationships: CorpusFile
    limitations: list[str] = Field(min_length=1, max_length=30)


class CorpusImportReport(ReferenceContract):
    corpus_id: str
    corpus_version: str
    manifest_sha256: Checksum
    documents: int
    chunks: int
    concepts: int
    relationships: int
    reused: bool


class ReferenceProjectionReport(ReferenceContract):
    corpus_id: str
    corpus_version: str
    fingerprint: Checksum
    nodes: int
    relationships: int
    patient_bridges: int


class ReferencePath(ReferenceContract):
    patient_id: UUID
    assertion_id: UUID
    concept_id: UUID
    concept_label: str
    concept_category: ConceptCategory
    document_id: UUID
    chunk_id: UUID
    source_artifact_id: UUID
    corpus_id: str
    corpus_version: str
    source_url: HttpUrl
    title: str
    publication_date: date | None
    source_updated_date: date | None
    license: ReferenceLicense
    text: str
    original_start_offset: int
    original_end_offset: int
    relationship_ids: list[UUID]
    support_status: Literal["source_span_verified_clinical_meaning_unverified"] = (
        "source_span_verified_clinical_meaning_unverified"
    )
    review_required: Literal[True] = True
