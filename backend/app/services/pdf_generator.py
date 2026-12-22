"""
Zero-dependency, standards-compliant PDF 1.4 generator for:
- Indian Homes Properties Rental Agreements (Draft & Finalised with SHA-256 hash, signers, timestamps, e-Stamp & Registration status)
- Property Inspection Reports
- Rent Payment Receipts
Works reliably in Vercel Serverless Python without native C extensions.
"""
from datetime import datetime, timezone


def _pdf_escape(text: str) -> str:
    safe = (text or "").encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_line(text: str, max_chars: int = 86) -> list[str]:
    words = (text or "").split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        if len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def build_simple_pdf(title: str, subtitle: str, sections: list[tuple[str, list[str]]], footer_note: str) -> bytes:
    """Build a multi-page valid PDF 1.4 document with clean typography and page numbers."""
    # Flatten content into (font, size, text) lines
    all_lines: list[tuple[str, int, str]] = [
        ("F2", 16, "INDIAN HOMES PROPERTIES — BENGALURU, KARNATAKA"),
        ("F2", 13, title),
        ("F1", 10, subtitle),
        ("F1", 9, "-" * 92),
    ]
    for heading, body_lines in sections:
        all_lines.append(("F1", 6, ""))
        all_lines.append(("F2", 11, heading))
        for raw in body_lines:
            for wrapped in _wrap_line(raw, 88):
                all_lines.append(("F1", 9, wrapped))

    # Paginate (~48 lines per A4 page)
    lines_per_page = 48
    pages_lines = [all_lines[i : i + lines_per_page] for i in range(0, len(all_lines), lines_per_page)] or [all_lines]
    total_pages = len(pages_lines)

    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    font_reg_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    font_bold_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    page_ids: list[int] = []
    pages_placeholder_id = add_obj(b"")  # will be replaced

    for p_idx, p_lines in enumerate(pages_lines, start=1):
        stream_cmds = ["BT"]
        y = 800
        for font_key, font_size, line_text in p_lines:
            stream_cmds.append(f"/{font_key} {font_size} Tf")
            stream_cmds.append(f"1 0 0 1 48 {y} Tm")
            stream_cmds.append(f"({_pdf_escape(line_text)}) Tj")
            y -= max(13, font_size + 4)
        # Footer with page numbering
        footer = f"{footer_note}   |   Page {p_idx} of {total_pages}"
        stream_cmds.append("/F1 8 Tf")
        stream_cmds.append("1 0 0 1 48 32 Tm")
        stream_cmds.append(f"({_pdf_escape(footer)}) Tj")
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("latin-1", "replace")
        content_id = add_obj(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii") + stream_bytes + b"\nendstream"
        )
        page_id = add_obj(
            f"<< /Type /Page /Parent {pages_placeholder_id} 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 {font_reg_id} 0 R /F2 {font_bold_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode("ascii")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[pages_placeholder_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")
    catalog_id = add_obj(f"<< /Type /Catalog /Pages {pages_placeholder_id} 0 R >>".encode("ascii"))

    # Assemble PDF with xref table
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii"))
        out.extend(obj)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def generate_rental_agreement_pdf(agreement) -> bytes:
    """Render a complete, auditable Indian Homes Properties Rental Agreement PDF."""
    is_final = agreement.status == "completed" and agreement.finalized_at is not None
    status_banner = "FINAL EXECUTED AGREEMENT" if is_final else f"DRAFT / IN PROGRESS ({agreement.status.upper()})"
    sections = [
        (
            "1. AGREEMENT METADATA & INTEGRITY",
            [
                f"Agreement Number: {agreement.agreement_number}   |   Version: v{agreement.version}",
                f"Document Status: {status_banner}",
                f"Signing Method: {agreement.signing_method} (Note: Handwritten electronic canvas capture is distinct from CCA cryptographic eSign)",
                f"Document SHA-256 Hash: {agreement.document_hash}",
                f"Operating Jurisdiction: Bengaluru, Karnataka, India (Asia/Kolkata)",
            ],
        ),
        (
            "2. PARTIES TO THE AGREEMENT",
            [
                f"LESSOR (Property Owner): {agreement.owner_name} | Phone: {agreement.owner_phone} | Email: {agreement.owner_email or 'N/A'}",
                f"LESSEE (Tenant): {agreement.tenant_name} | Phone: {agreement.tenant_phone} | Email: {agreement.tenant_email or 'N/A'}",
                f"PREMISES ADDRESS: {agreement.property_address}",
            ],
        ),
        (
            "3. FINANCIAL & TENURE TERMS (INR)",
            [
                f"Agreement Type: {agreement.agreement_type.replace('_', ' ').title()}",
                f"Agreement Period: {agreement.start_date} to {agreement.end_date}",
                f"Monthly Rent: INR {float(agreement.monthly_rent_inr):,.2f}",
                f"Refundable Security Deposit: INR {float(agreement.security_deposit_inr):,.2f}",
                f"Monthly Maintenance Charges: INR {float(agreement.maintenance_charges_inr):,.2f}",
                f"Lock-in Period: {agreement.lock_in_months} month(s) | Notice Period: {agreement.notice_period_days} day(s)",
            ],
        ),
        (
            "4. UTILITIES, USAGE & SPECIAL CLAUSES",
            [
                f"Electricity & Water: {agreement.utility_terms or 'Borne by Tenant as per actual meter readings.'}",
                f"Property Usage: {agreement.usage_conditions or 'Strictly for residential use; subletting prohibited without written consent.'}",
                f"Additional Clauses: {agreement.custom_clauses or 'Standard Karnataka rental terms apply.'}",
            ],
        ),
        (
            "5. KARNATAKA E-STAMPING & REGISTRATION STATUS",
            [
                f"e-Stamp Status: {agreement.estamp_status.upper()} | Reference: {agreement.estamp_reference or 'Pending / Assisted'}",
                f"Recorded Stamp Duty: INR {float(agreement.stamp_duty_inr):,.2f}" if agreement.stamp_duty_inr else "Recorded Stamp Duty: As per applicable Karnataka Stamp Act schedule",
                f"Registration Required: {'Yes' if agreement.registration_required else 'No (<= 11 months)'} | Status: {agreement.registration_status.upper()} | Reg No: {agreement.registration_number or 'N/A'}",
            ],
        ),
        (
            "6. REMOTE APPROVAL & SIGNATURE AUDIT RECORD",
            [
                f"Owner Explicit Approval: {'Approved on ' + str(agreement.owner_approved_at) + ' (v' + str(agreement.owner_approval_version) + ')' if agreement.owner_approved_at else 'Pending Owner Approval'}",
                *[
                    f"- {s.role.upper()}: {s.signer_name} | Status: {s.status.upper()} | Method: {s.signature_method} | Signed At: {s.signed_at or 'Not yet signed'} | IP: {s.signer_ip or 'N/A'}"
                    for s in (agreement.signers or [])
                ],
                f"Admin Finalisation: {agreement.finalized_at or 'Not yet finalised'}",
            ],
        ),
    ]
    return build_simple_pdf(
        title=f"RENTAL AGREEMENT — {agreement.agreement_number}",
        subtitle=f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Indian Homes Properties NRI Management",
        sections=sections,
        footer_note=f"IHP Agreement {agreement.agreement_number} (v{agreement.version}) • SHA256:{agreement.document_hash[:12]}",
    )
