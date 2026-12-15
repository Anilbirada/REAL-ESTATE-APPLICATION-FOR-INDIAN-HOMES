from datetime import date
from pathlib import Path
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.config import settings
from app.core.deps import get_current_user, require_roles, STAFF_ROLES
from app.models.users import User
from app.models.system import PropertyDocument
from app.services.audit import log_audit, send_notification

router = APIRouter(prefix="/documents", tags=["Document Management"])

ALLOWED_DOC_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
    "text/plain",
}
VALID_DOC_CATEGORIES = {
    "ownership",
    "sale_deed",
    "encumbrance_certificate",
    "rera",
    "rental_agreement",
    "identity_kyc",
    "booking_agreement",
    "payment_receipt",
    "property_tax",
}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    category: str = Form(...),
    property_id: Optional[int] = Form(default=None),
    expiry_date: Optional[date] = Form(default=None),
    access_scope: str = Form(default="private"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if category not in VALID_DOC_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Invalid document category. Allowed: {sorted(VALID_DOC_CATEGORIES)}")
    if file.content_type not in ALLOWED_DOC_MIME_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported file type. Allowed: PDF, JPEG, PNG, WEBP, TXT")

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit")
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Empty file is not allowed")

    ext_map = {
        "application/pdf": ".pdf",
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "text/plain": ".txt",
    }
    safe_name = f"doc_{current_user.id}_{uuid.uuid4().hex[:12]}{ext_map[file.content_type]}"
    doc_dir = Path(settings.UPLOAD_DIR) / "documents"
    doc_dir.mkdir(parents=True, exist_ok=True)
    full_path = doc_dir / safe_name
    full_path.write_bytes(content)

    doc = PropertyDocument(
        property_id=property_id,
        uploaded_by_id=current_user.id,
        category=category,
        title=title.strip(),
        file_name=file.filename or safe_name,
        file_path=str(full_path),
        mime_type=file.content_type,
        file_size_bytes=len(content),
        status="pending",
        expiry_date=expiry_date,
        access_scope=access_scope,
    )
    db.add(doc)
    db.flush()
    log_audit(db, user_id=current_user.id, action="document.upload", entity_type="document", entity_id=doc.id)
    db.commit()
    db.refresh(doc)
    return {
        "id": doc.id,
        "title": doc.title,
        "category": doc.category,
        "file_name": doc.file_name,
        "status": doc.status,
        "file_size_bytes": doc.file_size_bytes,
        "created_at": doc.created_at,
    }


@router.get("")
def list_documents(
    category: Optional[str] = None,
    property_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = current_user.role.name if current_user.role else ""
    stmt = select(PropertyDocument)
    if role not in STAFF_ROLES:
        stmt = stmt.where(PropertyDocument.uploaded_by_id == current_user.id)
    if category:
        stmt = stmt.where(PropertyDocument.category == category)
    if property_id:
        stmt = stmt.where(PropertyDocument.property_id == property_id)

    docs = db.scalars(stmt.order_by(PropertyDocument.created_at.desc())).all()
    return [
        {
            "id": d.id,
            "property_id": d.property_id,
            "property_title": d.property.title if d.property else None,
            "category": d.category,
            "title": d.title,
            "file_name": d.file_name,
            "mime_type": d.mime_type,
            "file_size_bytes": d.file_size_bytes,
            "status": d.status,
            "expiry_date": d.expiry_date,
            "access_scope": d.access_scope,
            "created_at": d.created_at,
        }
        for d in docs
    ]


@router.get("/{doc_id}/download")
def download_document(doc_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(PropertyDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    role = current_user.role.name if current_user.role else ""
    if role not in STAFF_ROLES and doc.uploaded_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to this document")

    path = Path(doc.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Document file not found on storage")
    return FileResponse(path=str(path), media_type=doc.mime_type, filename=doc.file_name)


@router.post("/{doc_id}/verify")
def verify_document(
    doc_id: int,
    action: str,
    notes: Optional[str] = None,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    if action not in {"verified", "approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Action must be verified, approved, or rejected")
    doc = db.get(PropertyDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    doc.status = action
    doc.verified_by_id = current_user.id
    doc.rejection_notes = notes if action == "rejected" else None

    send_notification(
        db,
        user_id=doc.uploaded_by_id,
        event_type="document",
        title=f"Document {action.title()}: {doc.title}",
        message=f"Your document '{doc.title}' was marked as {action}. {notes or ''}".strip(),
        action_url="/dashboard/documents",
    )
    log_audit(db, user_id=current_user.id, action=f"document.{action}", entity_type="document", entity_id=doc.id)
    db.commit()
    return {"id": doc.id, "status": doc.status}
