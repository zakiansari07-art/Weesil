"""Idempotent document queue consumer."""

import logging
import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import boto3  # type: ignore[import-untyped]
from pydantic import BaseModel, ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from finguard import storage
from finguard.config import get_settings
from finguard.database import SessionLocal
from finguard.extraction.normalize import to_normalized_data
from finguard.extraction.provider import (
    ExtractionProvider,
    ExtractionProviderError,
    MockExtractionProvider,
    get_extraction_provider,
)
from finguard.extraction.text import DocumentTextError, TextExtractor, get_text_extractor
from finguard.models import AnonymizedDocumentContent, Document, ExtractionRun
from finguard.pii.redaction import PiiRedactionError, anonymize_text
from finguard.security.prompt_guard import (
    PromptGuardError,
    PromptGuardProvider,
    get_prompt_guard_provider,
)

logger = logging.getLogger(__name__)


class DocumentJob(BaseModel):
    tenant_id: UUID
    document_id: UUID
    object_key: str
    extraction_run_id: UUID | None = None


def process_job(
    db: Session,
    job: DocumentJob,
    provider: ExtractionProvider | None = None,
    text_extractor: TextExtractor | None = None,
    prompt_guard: PromptGuardProvider | None = None,
) -> bool:
    document = db.scalar(
        select(Document).where(
            Document.id == job.document_id,
            Document.tenant_id == job.tenant_id,
            Document.object_key == job.object_key,
        )
    )
    if document is None or document.status not in {"queued", "stored", "failed"}:
        return False
    if document.status == "failed" and (
        job.extraction_run_id is None or document.failure_code != "processing_failed"
    ):
        return False
    if document.status in {"queued", "failed"}:
        storage.head_document(job.object_key)
        expected_status = document.status
        changed_id = db.scalar(
            update(Document)
            .where(
                Document.id == job.document_id,
                Document.tenant_id == job.tenant_id,
                Document.object_key == job.object_key,
                Document.status == expected_status,
            )
            .values(status="stored", failure_code=None)
            .returning(Document.id)
        )
        db.commit()
        if changed_id is None:
            return False

    settings = get_settings()
    current_provider = provider or get_extraction_provider()
    if provider is None and isinstance(current_provider, MockExtractionProvider):
        fixture = {
            "purchase_order": "purchase_order",
            "goods_receipt": "grn",
        }.get(document.document_type, settings.mock_extraction_fixture)
        current_provider = MockExtractionProvider(fixture)
    run = _get_or_create_run(db, job, current_provider)
    if run is None or run.status == "succeeded":
        return False
    if run.status == "queued":
        run.status = "processing"
        run.started_at = datetime.now(UTC)
        run.failure_code = None
        db.commit()
    elif run.status == "processing" and run.started_at is None:
        run.started_at = datetime.now(UTC)
        db.commit()

    anonymized: AnonymizedDocumentContent | None = None
    guard_provider: PromptGuardProvider | None = None
    try:
        extractor = text_extractor or get_text_extractor(document.document_type)
        extracted = extractor.extract(
            settings.s3_bucket, job.object_key, run.id, document.document_type
        )
        try:
            redacted = anonymize_text(extracted.text, protect_business_fields=True)
        except Exception as exc:
            raise PiiRedactionError("pii_redaction_failed") from exc
        anonymized = AnonymizedDocumentContent(
            tenant_id=job.tenant_id,
            document_id=job.document_id,
            extraction_run_id=run.id,
            anonymized_text=redacted.text,
            entity_types=list(redacted.entity_types),
        )
        db.add(anonymized)
        guard_provider = prompt_guard or get_prompt_guard_provider(settings)
        guard_result = guard_provider.screen(redacted.text)
        anonymized.prompt_guard_provider = guard_result.provider
        anonymized.prompt_guard_model = guard_result.model
        anonymized.prompt_guard_score = guard_result.score
        anonymized.prompt_guard_decision = guard_result.decision
        anonymized.prompt_guard_checked_at = datetime.now(UTC)
        if guard_result.decision != "allowed":
            raise PromptGuardError("prompt_injection_detected")
        result = current_provider.extract(redacted.text, document.document_type)
        normalized_data, field_confidence = to_normalized_data(result.document)
    except Exception as exc:
        if anonymized is not None and anonymized.prompt_guard_checked_at is None:
            anonymized.prompt_guard_provider = (
                guard_provider.provider_name if guard_provider is not None else None
            )
            anonymized.prompt_guard_model = (
                guard_provider.model if guard_provider is not None else None
            )
            anonymized.prompt_guard_decision = "error"
            anonymized.prompt_guard_checked_at = datetime.now(UTC)
        run.status = "failed"
        run.failure_code = (
            exc.failure_code
            if isinstance(
                exc,
                ExtractionProviderError | PiiRedactionError | DocumentTextError | PromptGuardError,
            )
            else "extraction_provider_error"
        )
        run.completed_at = datetime.now(UTC)
        db.commit()
        raise

    run.provider = result.provider
    run.raw_ocr = result.raw_output
    run.normalized_data = normalized_data
    run.field_confidence = field_confidence
    run.status = "succeeded"
    run.failure_code = None
    run.completed_at = datetime.now(UTC)
    db.commit()
    return True


def _get_or_create_run(
    db: Session, job: DocumentJob, provider: ExtractionProvider
) -> ExtractionRun | None:
    if job.extraction_run_id is not None:
        run = db.scalar(
            select(ExtractionRun).where(
                ExtractionRun.id == job.extraction_run_id,
                ExtractionRun.tenant_id == job.tenant_id,
                ExtractionRun.document_id == job.document_id,
            )
        )
        return run if run and run.status in {"queued", "processing"} else None

    latest = db.scalar(
        select(ExtractionRun)
        .where(
            ExtractionRun.tenant_id == job.tenant_id,
            ExtractionRun.document_id == job.document_id,
        )
        .order_by(ExtractionRun.run_number.desc())
        .limit(1)
    )
    if latest and latest.status in {"queued", "processing", "succeeded"}:
        return latest
    run_number = latest.run_number + 1 if latest else 1
    run = ExtractionRun(
        tenant_id=job.tenant_id,
        document_id=job.document_id,
        run_number=run_number,
        provider=getattr(provider, "provider_name", "unknown"),
        status="processing",
        started_at=datetime.now(UTC),
    )
    db.add(run)
    db.commit()
    return run


def _delete_message(client: Any, queue_url: str, receipt: str) -> None:
    client.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt)


def _handle_main_message(client: Any, message: dict[str, Any], queue_url: str) -> None:
    receipt = message["ReceiptHandle"]
    try:
        job = DocumentJob.model_validate_json(message["Body"])
    except (ValidationError, ValueError, KeyError):
        logger.warning("Discarding malformed document job")
        _delete_message(client, queue_url, receipt)
        return
    try:
        with SessionLocal() as db:
            process_job(db, job)
    except Exception as exc:
        logger.exception(
            "Document job failed; allowing queue retry",
            extra={"document_id": str(job.document_id), "error_type": type(exc).__name__},
        )
        return
    _delete_message(client, queue_url, receipt)


def _handle_dead_letter(client: Any, message: dict[str, Any], queue_url: str) -> None:
    receipt = message["ReceiptHandle"]
    try:
        job = DocumentJob.model_validate_json(message["Body"])
    except (ValidationError, ValueError, KeyError):
        logger.warning("Discarding malformed dead-letter document job")
        _delete_message(client, queue_url, receipt)
        return
    with SessionLocal() as db:
        db.execute(
            update(Document)
            .where(
                Document.id == job.document_id,
                Document.tenant_id == job.tenant_id,
                Document.object_key == job.object_key,
                Document.status == "queued",
            )
            .values(status="failed", failure_code="processing_failed")
        )
        db.commit()
    _delete_message(client, queue_url, receipt)


def run() -> None:
    settings = get_settings()
    if not settings.document_queue_url:
        raise RuntimeError("DOCUMENT_QUEUE_URL is not configured")
    client = boto3.client(
        "sqs", region_name=settings.aws_region, endpoint_url=settings.sqs_endpoint_url
    )
    while True:
        had_message = False
        for queue_url, handler in (
            (settings.document_queue_url, _handle_main_message),
            (settings.document_dlq_url, _handle_dead_letter),
        ):
            if not queue_url:
                continue
            response = client.receive_message(
                QueueUrl=queue_url,
                MaxNumberOfMessages=5,
                WaitTimeSeconds=10,
                VisibilityTimeout=300,
            )
            for message in response.get("Messages", []):
                had_message = True
                handler(client, message, queue_url)
        if not had_message:
            time.sleep(0.5)


if __name__ == "__main__":
    logging.basicConfig(level=get_settings().log_level)
    run()
