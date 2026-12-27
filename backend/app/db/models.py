"""ORM models — Phase 0 core + Phase 1A ingestion."""

from __future__ import annotations

import enum
import uuid
from typing import Optional

from sqlalchemy import Boolean, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from app.db.base import Base, TimestampMixin

# Portable JSON: JSONB on Postgres, JSON elsewhere
JSONType = JSON().with_variant(JSONB(), "postgresql")


class AnalysisStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    needs_review = "needs_review"


class FileKind(str, enum.Enum):
    pdf = "pdf"
    excel_bom = "excel_bom"
    csv_bom = "csv_bom"
    pcb_image = "pcb_image"
    component_ref = "component_ref"
    unknown = "unknown"


class UploadStatus(str, enum.Enum):
    pending = "pending"
    validating = "validating"
    stored = "stored"
    processing = "processing"
    completed = "completed"
    failed = "failed"
    duplicate = "duplicate"
    deleted = "deleted"


class IngestionJobStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean(), default=True, nullable=False)
    # Phase 7B auth — empty/null password_hash means non-login system account
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(32), default="VIEWER", nullable=False, index=True)

    projects: Mapped[list[Project]] = relationship(back_populates="owner")
    memberships: Mapped[list["ProjectMember"]] = relationship(back_populates="user")
    auth_sessions: Mapped[list["AuthSession"]] = relationship(back_populates="user")


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)

    owner: Mapped[User] = relationship(back_populates="projects")
    analyses: Mapped[list[Analysis]] = relationship(back_populates="project")
    boards: Mapped[list[Board]] = relationship(back_populates="project")
    members: Mapped[list["ProjectMember"]] = relationship(back_populates="project")


class ProjectMember(Base, TimestampMixin):
    """Explicit project membership for shared access (beyond ownership)."""

    __tablename__ = "project_members"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)

    project: Mapped[Project] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="memberships")


class AuthSession(Base, TimestampMixin):
    """Refresh-token sessions for logout / revocation."""

    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    refresh_token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    expires_at: Mapped[str] = mapped_column(String(64), nullable=False)
    revoked_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    user: Mapped[User] = relationship(back_populates="auth_sessions")


class Analysis(Base, TimestampMixin):
    __tablename__ = "analyses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[AnalysisStatus] = mapped_column(
        Enum(AnalysisStatus, name="analysis_status", native_enum=False),
        default=AnalysisStatus.pending,
        nullable=False,
    )
    input_type: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    project: Mapped[Project] = relationship(back_populates="analyses")
    uploaded_files: Mapped[list[UploadedFile]] = relationship(back_populates="analysis")


class UploadedFile(Base, TimestampMixin):
    __tablename__ = "uploaded_files"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analyses.id"), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    sanitized_filename: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    stored_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    detected_content_type: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    size_bytes: Mapped[int] = mapped_column(Integer(), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    file_kind: Mapped[FileKind] = mapped_column(
        Enum(FileKind, name="file_kind", native_enum=False),
        default=FileKind.unknown,
        nullable=False,
    )
    status: Mapped[UploadStatus] = mapped_column(
        Enum(UploadStatus, name="upload_status", native_enum=False),
        default=UploadStatus.pending,
        nullable=False,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duplicate_of_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("uploaded_files.id"),
        nullable=True,
    )

    analysis: Mapped[Analysis] = relationship(back_populates="uploaded_files")
    ingestion_jobs: Mapped[list[IngestionJob]] = relationship(back_populates="uploaded_file")
    extracted_metadata: Mapped[Optional[ExtractedDocumentMetadata]] = relationship(
        back_populates="uploaded_file",
        uselist=False,
    )


class IngestionJob(Base, TimestampMixin):
    __tablename__ = "ingestion_jobs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    uploaded_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("uploaded_files.id"),
        nullable=False,
        index=True,
    )
    status: Mapped[IngestionJobStatus] = mapped_column(
        Enum(IngestionJobStatus, name="ingestion_job_status", native_enum=False),
        default=IngestionJobStatus.queued,
        nullable=False,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    finished_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    uploaded_file: Mapped[UploadedFile] = relationship(back_populates="ingestion_jobs")


class ExtractedDocumentMetadata(Base, TimestampMixin):
    __tablename__ = "extracted_document_metadata"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    uploaded_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("uploaded_files.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    extractor: Mapped[str] = mapped_column(String(64), nullable=False)
    page_count: Mapped[Optional[int]] = mapped_column(Integer(), nullable=True)
    row_count: Mapped[Optional[int]] = mapped_column(Integer(), nullable=True)
    column_count: Mapped[Optional[int]] = mapped_column(Integer(), nullable=True)
    image_width: Mapped[Optional[int]] = mapped_column(Integer(), nullable=True)
    image_height: Mapped[Optional[int]] = mapped_column(Integer(), nullable=True)
    text_preview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ocr_required: Mapped[bool] = mapped_column(Boolean(), default=False, nullable=False)
    normalized_reference: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    extra: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    uploaded_file: Mapped[UploadedFile] = relationship(back_populates="extracted_metadata")


# --- Phase 1B: CRM/SRM knowledge base ---


class ClassificationType(str, enum.Enum):
    CRM = "CRM"
    SRM = "SRM"
    PRECIOUS = "PRECIOUS"


class VerificationStatus(str, enum.Enum):
    verified = "verified"
    pending_review = "pending_review"
    unverified = "unverified"
    disputed = "disputed"


class RegulatoryVersionStatus(str, enum.Enum):
    active = "active"
    superseded = "superseded"
    draft = "draft"


class Material(Base, TimestampMixin):
    __tablename__ = "materials"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    canonical_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    standardized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    chemical_symbol: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    chemical_formula: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    atomic_number: Mapped[Optional[int]] = mapped_column(Integer(), nullable=True)
    manually_verified: Mapped[bool] = mapped_column(Boolean(), default=False, nullable=False)

    aliases: Mapped[list[MaterialAlias]] = relationship(back_populates="material")
    classifications: Mapped[list[MaterialClassification]] = relationship(back_populates="material")


class MaterialAlias(Base, TimestampMixin):
    __tablename__ = "material_aliases"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("materials.id"), nullable=False, index=True)
    alias: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    alias_type: Mapped[str] = mapped_column(String(64), nullable=False, default="common")

    material: Mapped[Material] = relationship(back_populates="aliases")


class MaterialSource(Base, TimestampMixin):
    __tablename__ = "material_sources"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    publisher: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    publication_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    retrieval_date: Mapped[str] = mapped_column(String(32), nullable=False)
    checksum: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, name="source_verification_status", native_enum=False),
        default=VerificationStatus.verified,
        nullable=False,
    )

    classifications: Mapped[list[MaterialClassification]] = relationship(back_populates="source")


class RegulatoryVersion(Base, TimestampMixin):
    __tablename__ = "regulatory_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    regulation_reference: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_from: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    effective_until: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[RegulatoryVersionStatus] = mapped_column(
        Enum(RegulatoryVersionStatus, name="regulatory_version_status", native_enum=False),
        default=RegulatoryVersionStatus.active,
        nullable=False,
    )


class MaterialClassification(Base, TimestampMixin):
    __tablename__ = "material_classifications"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("materials.id"), nullable=False, index=True)
    classification_type: Mapped[ClassificationType] = mapped_column(
        Enum(ClassificationType, name="classification_type", native_enum=False),
        nullable=False,
        index=True,
    )
    is_classified: Mapped[bool] = mapped_column(Boolean(), default=True, nullable=False)
    regulatory_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    regulatory_version: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_from: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    effective_until: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("material_sources.id"), nullable=True)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, name="classification_verification_status", native_enum=False),
        default=VerificationStatus.pending_review,
        nullable=False,
    )
    verified_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    material: Mapped[Material] = relationship(back_populates="classifications")
    source: Mapped[Optional[MaterialSource]] = relationship(back_populates="classifications")


# --- Phase 2: Component identification ---


class IdentificationStatus(str, enum.Enum):
    unresolved = "unresolved"
    candidate = "candidate"
    identified = "identified"
    needs_review = "needs_review"
    rejected = "rejected"


class EvidenceType(str, enum.Enum):
    official_manufacturer_declaration = "OFFICIAL_MANUFACTURER_DECLARATION"
    ipc_1752a_declaration = "IPC_1752A_DECLARATION"
    manufacturer_datasheet = "MANUFACTURER_DATASHEET"
    verified_dataset = "VERIFIED_DATASET"
    technical_reference = "TECHNICAL_REFERENCE"
    estimated_component_family = "ESTIMATED_COMPONENT_FAMILY"
    unverified = "UNVERIFIED"


class ClaimVerificationLevel(str, enum.Enum):
    verified = "VERIFIED"
    partially_verified = "PARTIALLY_VERIFIED"
    estimated = "ESTIMATED"
    unresolved = "UNRESOLVED"


class EstimationStatus(str, enum.Enum):
    not_estimated = "not_estimated"
    estimated = "estimated"
    unknown = "unknown"


class Manufacturer(Base, TimestampMixin):
    __tablename__ = "manufacturers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    website: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    components: Mapped[list[ElectronicComponent]] = relationship(back_populates="manufacturer")


class ElectronicComponent(Base, TimestampMixin):
    __tablename__ = "electronic_components"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    manufacturer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("manufacturers.id"), nullable=True, index=True
    )
    part_number: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_part_number: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    component_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    component_family: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    component_category: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    package_type: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    technical_specifications: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    identification_status: Mapped[IdentificationStatus] = mapped_column(
        Enum(IdentificationStatus, name="identification_status", native_enum=False),
        default=IdentificationStatus.unresolved,
        nullable=False,
    )
    markings: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_synthetic_fixture: Mapped[bool] = mapped_column(Boolean(), default=False, nullable=False)

    manufacturer: Mapped[Optional[Manufacturer]] = relationship(back_populates="components")
    datasheets: Mapped[list[ComponentDatasheet]] = relationship(back_populates="component")
    declarations: Mapped[list[MaterialDeclaration]] = relationship(back_populates="component")
    materials: Mapped[list[ComponentMaterial]] = relationship(back_populates="component")
    evidence: Mapped[list[ComponentEvidence]] = relationship(back_populates="component")
    reviews: Mapped[list[ComponentReview]] = relationship(back_populates="component")


class ComponentDatasheet(Base, TimestampMixin):
    __tablename__ = "component_datasheets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("electronic_components.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    local_file_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("uploaded_files.id"), nullable=True)
    document_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    publication_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    retrieval_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    extraction_status: Mapped[str] = mapped_column(String(64), default="pending", nullable=False)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, name="datasheet_verification_status", native_enum=False),
        default=VerificationStatus.unverified,
        nullable=False,
    )
    extracted_metadata: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    component: Mapped[ElectronicComponent] = relationship(back_populates="datasheets")


class MaterialDeclaration(Base, TimestampMixin):
    __tablename__ = "material_declarations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("electronic_components.id"), nullable=False, index=True)
    declaration_type: Mapped[str] = mapped_column(String(64), nullable=False)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("material_sources.id"), nullable=True)
    document_reference: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, name="declaration_verification_status", native_enum=False),
        default=VerificationStatus.unverified,
        nullable=False,
    )
    extraction_date: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    raw_payload: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    component: Mapped[ElectronicComponent] = relationship(back_populates="declarations")
    materials: Mapped[list[ComponentMaterial]] = relationship(back_populates="declaration")


class ComponentMaterial(Base, TimestampMixin):
    __tablename__ = "component_materials"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("electronic_components.id"), nullable=False, index=True)
    material_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("materials.id"), nullable=True, index=True)
    declaration_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("material_declarations.id"), nullable=True
    )
    original_material_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mass_fraction: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    mass_value: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    evidence_type: Mapped[EvidenceType] = mapped_column(
        Enum(EvidenceType, name="component_material_evidence_type", native_enum=False),
        default=EvidenceType.unverified,
        nullable=False,
    )
    confidence: Mapped[ClaimVerificationLevel] = mapped_column(
        Enum(ClaimVerificationLevel, name="component_material_confidence", native_enum=False),
        default=ClaimVerificationLevel.unresolved,
        nullable=False,
    )
    estimation_status: Mapped[EstimationStatus] = mapped_column(
        Enum(EstimationStatus, name="estimation_status", native_enum=False),
        default=EstimationStatus.unknown,
        nullable=False,
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, name="component_material_verification_status", native_enum=False),
        default=VerificationStatus.unverified,
        nullable=False,
    )
    unresolved: Mapped[bool] = mapped_column(Boolean(), default=False, nullable=False)
    mapping_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    component: Mapped[ElectronicComponent] = relationship(back_populates="materials")
    declaration: Mapped[Optional[MaterialDeclaration]] = relationship(back_populates="materials")
    material: Mapped[Optional[Material]] = relationship()


class ComponentEvidence(Base, TimestampMixin):
    __tablename__ = "component_evidence"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("electronic_components.id"), nullable=False, index=True)
    evidence_type: Mapped[EvidenceType] = mapped_column(
        Enum(EvidenceType, name="component_evidence_type", native_enum=False),
        nullable=False,
    )
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("material_sources.id"), nullable=True)
    document_page: Mapped[Optional[int]] = mapped_column(Integer(), nullable=True)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, name="component_evidence_verification_status", native_enum=False),
        default=VerificationStatus.unverified,
        nullable=False,
    )
    confidence: Mapped[ClaimVerificationLevel] = mapped_column(
        Enum(ClaimVerificationLevel, name="component_evidence_confidence", native_enum=False),
        default=ClaimVerificationLevel.unresolved,
        nullable=False,
    )
    provider_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    component: Mapped[ElectronicComponent] = relationship(back_populates="evidence")


class ComponentReview(Base, TimestampMixin):
    __tablename__ = "component_reviews"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("electronic_components.id"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    selected_candidate_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)
    previous_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    new_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    snapshot: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    component: Mapped[ElectronicComponent] = relationship(back_populates="reviews")


# --- Phase 3: BOM analysis ---


class BOMAnalysisStatus(str, enum.Enum):
    pending = "pending"
    imported = "imported"
    validating = "validating"
    analyzing = "analyzing"
    completed = "completed"
    partial = "partial"
    failed = "failed"
    needs_review = "needs_review"


class BOMLineValidationStatus(str, enum.Enum):
    valid = "valid"
    invalid = "invalid"
    warning = "warning"
    duplicate = "duplicate"


class BOMLineIdentificationStatus(str, enum.Enum):
    identified = "IDENTIFIED"
    partially_identified = "PARTIALLY_IDENTIFIED"
    ambiguous = "AMBIGUOUS"
    not_found = "NOT_FOUND"
    invalid = "INVALID"
    pending = "PENDING"


class Board(Base, TimestampMixin):
    __tablename__ = "boards"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False, index=True)

    project: Mapped[Project] = relationship(back_populates="boards")
    bom_analyses: Mapped[list[BOMAnalysis]] = relationship(back_populates="board")


class BOMAnalysis(Base, TimestampMixin):
    __tablename__ = "bom_analyses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    board_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("boards.id"), nullable=False, index=True)
    analysis_status: Mapped[BOMAnalysisStatus] = mapped_column(
        Enum(BOMAnalysisStatus, name="bom_analysis_status", native_enum=False),
        default=BOMAnalysisStatus.pending,
        nullable=False,
    )
    source_file_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("uploaded_files.id"), nullable=True, index=True
    )
    total_rows: Mapped[int] = mapped_column(Integer(), default=0, nullable=False)
    valid_rows: Mapped[int] = mapped_column(Integer(), default=0, nullable=False)
    invalid_rows: Mapped[int] = mapped_column(Integer(), default=0, nullable=False)
    identified_components: Mapped[int] = mapped_column(Integer(), default=0, nullable=False)
    unidentified_components: Mapped[int] = mapped_column(Integer(), default=0, nullable=False)
    completed_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    column_mapping: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    validation_report: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    summary_snapshot: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    materials_snapshot: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    report_payload: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    board: Mapped[Board] = relationship(back_populates="bom_analyses")
    source_file: Mapped[Optional[UploadedFile]] = relationship()
    lines: Mapped[list[BOMLine]] = relationship(back_populates="analysis")


class BOMLine(Base, TimestampMixin):
    __tablename__ = "bom_lines"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bom_analyses.id"), nullable=False, index=True)
    component_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("electronic_components.id"), nullable=True, index=True
    )
    row_number: Mapped[int] = mapped_column(Integer(), nullable=False, default=0)
    original_part_number: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    normalized_part_number: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quantity: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    quantity_value: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    reference_designators: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    identification_status: Mapped[BOMLineIdentificationStatus] = mapped_column(
        Enum(BOMLineIdentificationStatus, name="bom_line_identification_status", native_enum=False),
        default=BOMLineIdentificationStatus.pending,
        nullable=False,
    )
    validation_status: Mapped[BOMLineValidationStatus] = mapped_column(
        Enum(BOMLineValidationStatus, name="bom_line_validation_status", native_enum=False),
        default=BOMLineValidationStatus.valid,
        nullable=False,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    candidate_ids: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    analysis: Mapped[BOMAnalysis] = relationship(back_populates="lines")
    component: Mapped[Optional[ElectronicComponent]] = relationship()


# --- Phase 4A: PCB computer vision ---


class VisionProcessingStatus(str, enum.Enum):
    pending = "pending"
    preprocessing = "preprocessing"
    detecting = "detecting"
    ocr = "ocr"
    completed = "completed"
    failed = "failed"
    demo = "demo"


class OCRRecognitionStatus(str, enum.Enum):
    confirmed_text = "CONFIRMED_TEXT"
    low_confidence_text = "LOW_CONFIDENCE_TEXT"
    no_text_found = "NO_TEXT_FOUND"
    unreadable = "UNREADABLE"
    unavailable = "UNAVAILABLE"


class PCBImageAnalysis(Base, TimestampMixin):
    __tablename__ = "pcb_image_analyses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("analyses.id"), nullable=True, index=True)
    source_file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("uploaded_files.id"), nullable=False, index=True)
    processing_status: Mapped[VisionProcessingStatus] = mapped_column(
        Enum(VisionProcessingStatus, name="vision_processing_status", native_enum=False),
        default=VisionProcessingStatus.pending,
        nullable=False,
    )
    model_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    dataset_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    mode: Mapped[str] = mapped_column(String(64), default="demo", nullable=False)
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    processed_image_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    overlay_image_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    inference_ms: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    image_meta: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    completed_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    source_file: Mapped[UploadedFile] = relationship()
    detections: Mapped[list[ComponentDetection]] = relationship(back_populates="pcb_analysis")
    visual_boms: Mapped[list[VisualBOM]] = relationship(back_populates="pcb_analysis")


class ComponentDetection(Base, TimestampMixin):
    __tablename__ = "component_detections"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pcb_analysis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pcb_image_analyses.id"), nullable=False, index=True
    )
    detection_class: Mapped[str] = mapped_column(String(64), nullable=False)
    bounding_box: Mapped[dict] = mapped_column(JSONType, nullable=False)
    detection_confidence: Mapped[float] = mapped_column(Float(), nullable=False)
    crop_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    class_source: Mapped[str] = mapped_column(String(64), default="model", nullable=False)

    identification_status: Mapped[str] = mapped_column(
        String(64), default="DETECTED", nullable=False, index=True
    )
    identification_confidence: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    selected_component_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("electronic_components.id"), nullable=True, index=True
    )
    match_source: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    corrected_ocr_text: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    pcb_analysis: Mapped[PCBImageAnalysis] = relationship(back_populates="detections")
    ocr_results: Mapped[list[OCRResult]] = relationship(back_populates="detection")
    matches: Mapped[list[VisionComponentMatch]] = relationship(back_populates="detection")
    reviews: Mapped[list[VisionReview]] = relationship(back_populates="detection")
    selected_component: Mapped[Optional[ElectronicComponent]] = relationship()


class OCRResult(Base, TimestampMixin):
    __tablename__ = "ocr_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    detection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("component_detections.id"), nullable=False, index=True
    )
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    normalized_text: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    ocr_confidence: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    recognition_status: Mapped[OCRRecognitionStatus] = mapped_column(
        Enum(OCRRecognitionStatus, name="ocr_recognition_status", native_enum=False),
        default=OCRRecognitionStatus.no_text_found,
        nullable=False,
    )
    text_regions: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    engine: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    detection: Mapped[ComponentDetection] = relationship(back_populates="ocr_results")


# --- Phase 4B: Vision ↔ component intelligence ---


class VisionComponentMatch(Base, TimestampMixin):
    __tablename__ = "vision_component_matches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    detection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("component_detections.id"), nullable=False, index=True
    )
    component_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("electronic_components.id"), nullable=True, index=True
    )
    rank: Mapped[int] = mapped_column(Integer(), default=1, nullable=False)
    matching_method: Mapped[str] = mapped_column(String(64), nullable=False)
    match_score: Mapped[float] = mapped_column(Float(), nullable=False, default=0.0)
    manufacturer_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    part_number: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    evidence: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    uncertainty_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_selected: Mapped[bool] = mapped_column(Boolean(), default=False, nullable=False)

    detection: Mapped[ComponentDetection] = relationship(back_populates="matches")
    component: Mapped[Optional[ElectronicComponent]] = relationship()


class VisionReview(Base, TimestampMixin):
    __tablename__ = "vision_reviews"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    detection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("component_detections.id"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    selected_component_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)
    selected_match_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)
    original_ocr_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    corrected_ocr_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    previous_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    new_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    snapshot: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    detection: Mapped[ComponentDetection] = relationship(back_populates="reviews")


class VisualBOM(Base, TimestampMixin):
    __tablename__ = "visual_boms"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pcb_analysis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pcb_image_analyses.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(64), default="draft", nullable=False)
    summary: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    bom_analysis_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("bom_analyses.id"), nullable=True, index=True
    )
    transferred_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    pcb_analysis: Mapped[PCBImageAnalysis] = relationship(back_populates="visual_boms")
    bom_analysis: Mapped[Optional[BOMAnalysis]] = relationship()
    lines: Mapped[list[VisualBOMLine]] = relationship(back_populates="visual_bom")


class VisualBOMLine(Base, TimestampMixin):
    __tablename__ = "visual_bom_lines"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    visual_bom_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("visual_boms.id"), nullable=False, index=True)
    detection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("component_detections.id"), nullable=False, index=True
    )
    component_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("electronic_components.id"), nullable=True, index=True
    )
    group_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    quantity: Mapped[int] = mapped_column(Integer(), default=1, nullable=False)
    detection_class: Mapped[str] = mapped_column(String(64), nullable=False)
    ocr_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ocr_confidence: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    detection_confidence: Mapped[float] = mapped_column(Float(), nullable=False)
    identification_confidence: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    identification_status: Mapped[str] = mapped_column(String(64), nullable=False)
    review_status: Mapped[str] = mapped_column(String(64), default="unreviewed", nullable=False)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    part_number: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    bounding_box: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    crop_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    evidence: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    bom_line_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("bom_lines.id"), nullable=True, index=True
    )

    visual_bom: Mapped[VisualBOM] = relationship(back_populates="lines")
    detection: Mapped[ComponentDetection] = relationship()
    component: Mapped[Optional[ElectronicComponent]] = relationship()


# --- Phase 5: Evidence-based material estimation ---


class MaterialEvidenceCategory(str, enum.Enum):
    manufacturer_declaration = "MANUFACTURER_MATERIAL_DECLARATION"
    manufacturer_datasheet = "MANUFACTURER_DATASHEET"
    verified_component_weight = "VERIFIED_COMPONENT_WEIGHT"
    material_composition_document = "MATERIAL_COMPOSITION_DOCUMENT"
    regulatory_reference = "REGULATORY_MATERIAL_REFERENCE"
    manually_verified = "MANUALLY_VERIFIED_TECHNICAL"
    labelled_estimate = "EXPLICITLY_LABELLED_ESTIMATE"


class EstimationResultStatus(str, enum.Enum):
    verified = "VERIFIED"
    source_declared = "SOURCE_DECLARED"
    estimated = "ESTIMATED"
    partially_known = "PARTIALLY_KNOWN"
    unknown = "UNKNOWN"
    requires_review = "REQUIRES_REVIEW"


class ComponentMassEvidence(Base, TimestampMixin):
    __tablename__ = "component_mass_evidence"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("electronic_components.id"), nullable=False, index=True
    )
    original_value: Mapped[str] = mapped_column(String(64), nullable=False)
    original_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    normalized_value_g: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_reference: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)
    extraction_method: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    uncertainty_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean(), default=True, nullable=False)
    provenance: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    component: Mapped[ElectronicComponent] = relationship()


class MaterialCompositionEvidence(Base, TimestampMixin):
    __tablename__ = "material_composition_evidence"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("electronic_components.id"), nullable=False, index=True
    )
    material_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("materials.id"), nullable=True, index=True)
    component_material_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("component_materials.id"), nullable=True, index=True
    )
    original_material_name: Mapped[str] = mapped_column(String(255), nullable=False)
    composition_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    # absolute_mass | mass_fraction | percentage | range | presence_only | unknown
    original_value: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    original_unit: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    normalized_fraction: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    range_low_fraction: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    range_high_fraction: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    absolute_mass_g: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_reference: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)
    extraction_method: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean(), default=True, nullable=False)
    provenance: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    component: Mapped[ElectronicComponent] = relationship()
    material: Mapped[Optional[Material]] = relationship()


class MaterialEstimationRun(Base, TimestampMixin):
    __tablename__ = "material_estimation_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bom_analysis_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("bom_analyses.id"), nullable=True, index=True
    )
    visual_bom_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("visual_boms.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(64), default="completed", nullable=False)
    methodology_version: Mapped[str] = mapped_column(String(64), default="recyclai-estimation-v1", nullable=False)
    coverage: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    summary: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    report_payload: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    validation_report: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    completed_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    bom_analysis: Mapped[Optional[BOMAnalysis]] = relationship()
    visual_bom: Mapped[Optional[VisualBOM]] = relationship()
    results: Mapped[list[MaterialEstimationResult]] = relationship(back_populates="run")


class MaterialEstimationResult(Base, TimestampMixin):
    __tablename__ = "material_estimation_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("material_estimation_runs.id"), nullable=False, index=True)
    material_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("materials.id"), nullable=True, index=True)
    material_name: Mapped[str] = mapped_column(String(255), nullable=False)
    chemical_symbol: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    crm: Mapped[Optional[bool]] = mapped_column(Boolean(), nullable=True)
    srm: Mapped[Optional[bool]] = mapped_column(Boolean(), nullable=True)
    precious: Mapped[Optional[bool]] = mapped_column(Boolean(), nullable=True)
    result_status: Mapped[str] = mapped_column(String(64), nullable=False)
    verified_mass_g: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    declared_mass_g: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    estimated_mass_g: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    range_low_g: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    range_high_g: Mapped[Optional[float]] = mapped_column(Float(), nullable=True)
    unknown: Mapped[bool] = mapped_column(Boolean(), default=False, nullable=False)
    component_instance_count: Mapped[float] = mapped_column(Float(), default=0.0, nullable=False)
    provenance: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    run: Mapped[MaterialEstimationRun] = relationship(back_populates="results")
    material: Mapped[Optional[Material]] = relationship()


# --- Phase 6A: Professional reporting / export ---


class ReportType(str, enum.Enum):
    bom_analysis = "bom_analysis"
    visual_pcb = "visual_pcb"
    material_inventory = "material_inventory"
    comprehensive = "comprehensive"


class ReportFormat(str, enum.Enum):
    json = "json"
    xlsx = "xlsx"
    pdf = "pdf"


class ReportGenerationStatus(str, enum.Enum):
    pending = "pending"
    completed = "completed"
    failed = "failed"


class GeneratedReport(Base, TimestampMixin):
    __tablename__ = "generated_reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    format: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    schema_version: Mapped[str] = mapped_column(String(64), default="recyclai-report-v1", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    bom_analysis_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("bom_analyses.id"), nullable=True, index=True
    )
    visual_bom_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("visual_boms.id"), nullable=True, index=True
    )
    pcb_analysis_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("pcb_image_analyses.id"), nullable=True, index=True
    )
    estimation_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("material_estimation_runs.id"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    file_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    stored_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    content_type: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer(), nullable=True)
    payload_snapshot: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    warnings: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    generated_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )

    bom_analysis: Mapped[Optional[BOMAnalysis]] = relationship()
    visual_bom: Mapped[Optional[VisualBOM]] = relationship()
    pcb_analysis: Mapped[Optional[PCBImageAnalysis]] = relationship()
    estimation_run: Mapped[Optional[MaterialEstimationRun]] = relationship()


# --- Phase 6B: Evidence-grounded AI assistant ---


class AssistantConversation(Base, TimestampMixin):
    __tablename__ = "assistant_conversations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    owner_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), default="Assistant conversation", nullable=False)
    bom_analysis_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("bom_analyses.id"), nullable=True, index=True
    )
    visual_bom_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("visual_boms.id"), nullable=True, index=True
    )
    estimation_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("material_estimation_runs.id"), nullable=True, index=True
    )
    pcb_analysis_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("pcb_image_analyses.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    context_snapshot: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    project: Mapped[Optional[Project]] = relationship()
    messages: Mapped[list[AssistantMessage]] = relationship(back_populates="conversation")


class AssistantMessage(Base, TimestampMixin):
    __tablename__ = "assistant_messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assistant_conversations.id"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False)  # user | assistant | system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    evidence: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    tool_calls: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    provider_meta: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    clarification_needed: Mapped[bool] = mapped_column(Boolean(), default=False, nullable=False)
    warnings: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)

    conversation: Mapped[AssistantConversation] = relationship(back_populates="messages")
