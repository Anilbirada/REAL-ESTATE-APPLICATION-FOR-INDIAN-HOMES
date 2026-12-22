"use client";

import React, { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { FileText, CheckCircle2, RotateCcw, ShieldCheck, AlertCircle, Download, Loader2 } from "lucide-react";
import { apiFetch, API_V1 } from "@/lib/api";

export default function SignAgreementPage() {
  const { token } = useParams<{ token: string }>();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const drawingRef = useRef(false);

  const [session, setSession] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [hasStroke, setHasStroke] = useState(false);
  const [consent, setConsent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState<any | null>(null);

  useEffect(() => {
    if (!token) return;
    setLoading(true);
    apiFetch(`/signing/${token}`)
      .then((res) => setSession(res))
      .catch((e: any) => setErr(e?.message || "Signing link is invalid or expired."))
      .finally(() => setLoading(false));
  }, [token]);

  const getPos = (e: React.MouseEvent | React.TouchEvent) => {
    const canvas = canvasRef.current;
    if (!canvas) return { x: 0, y: 0 };
    const rect = canvas.getBoundingClientRect();
    const clientX = "touches" in e ? e.touches[0].clientX : e.clientX;
    const clientY = "touches" in e ? e.touches[0].clientY : e.clientY;
    return {
      x: ((clientX - rect.left) * canvas.width) / rect.width,
      y: ((clientY - rect.top) * canvas.height) / rect.height,
    };
  };

  const startDraw = (e: React.MouseEvent | React.TouchEvent) => {
    const ctx = canvasRef.current?.getContext("2d");
    if (!ctx) return;
    drawingRef.current = true;
    const { x, y } = getPos(e);
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineWidth = 2.5;
    ctx.lineCap = "round";
    ctx.strokeStyle = "#0F2952";
    setHasStroke(true);
  };

  const moveDraw = (e: React.MouseEvent | React.TouchEvent) => {
    if (!drawingRef.current) return;
    const ctx = canvasRef.current?.getContext("2d");
    if (!ctx) return;
    const { x, y } = getPos(e);
    ctx.lineTo(x, y);
    ctx.stroke();
  };

  const endDraw = () => {
    drawingRef.current = false;
  };

  const clearCanvas = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    ctx?.clearRect(0, 0, canvas.width, canvas.height);
    setHasStroke(false);
  };

  const handleSign = async () => {
    if (!canvasRef.current || !hasStroke || !consent || !session) return;
    setSubmitting(true);
    setErr("");
    try {
      const dataUrl = canvasRef.current.toDataURL("image/png");
      const res = await apiFetch(`/signing/${token}/sign`, {
        method: "POST",
        body: JSON.stringify({
          consent_accepted: true,
          signature_image_b64: dataUrl,
          expected_version: session.agreement.version,
        }),
      });
      setDone(res);
    } catch (e: any) {
      setErr(e?.message || "Failed to record signature.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <div className="p-16 text-center text-sm text-slate-500">Verifying secure signing session...</div>;

  if (err && !session) {
    return (
      <div className="mx-auto max-w-lg px-4 py-20 text-center space-y-3">
        <AlertCircle className="mx-auto h-12 w-12 text-rose-600" />
        <h1 className="text-xl font-extrabold text-rose-700">Signing Link Unavailable</h1>
        <p className="text-sm text-slate-600">{err}</p>
      </div>
    );
  }

  const ag = session?.agreement;
  const signer = session?.signer;

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-10">
      <div className="mx-auto max-w-3xl px-4 space-y-6">
        <div className="card-premium p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-3 py-1 text-[11px] font-extrabold text-indigo-800">
                <ShieldCheck className="h-3.5 w-3.5" /> Secure Remote Signing • v{ag.version}
              </span>
              <h1 className="mt-2 text-xl sm:text-2xl font-extrabold">Rental Agreement — {ag.agreement_number}</h1>
              <p className="text-xs text-[var(--color-text-muted)]">{ag.property_address}</p>
            </div>
            <a
              href={`${API_V1}/signing/${token}/pdf`}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-outline-light !py-2 text-xs"
            >
              <Download className="h-4 w-4" /> View / Download Full PDF
            </a>
          </div>

          <div className="grid gap-3 sm:grid-cols-3 rounded-2xl bg-[var(--color-surface)] p-4 text-xs">
            <div>
              <p className="text-[10px] font-bold uppercase text-[var(--color-text-muted)]">Signer</p>
              <p className="font-extrabold">{signer.signer_name} ({signer.role.toUpperCase()})</p>
            </div>
            <div>
              <p className="text-[10px] font-bold uppercase text-[var(--color-text-muted)]">Monthly Rent / Deposit</p>
              <p className="font-extrabold">₹{Math.round(ag.monthly_rent_inr).toLocaleString("en-IN")} / ₹{Math.round(ag.security_deposit_inr).toLocaleString("en-IN")}</p>
            </div>
            <div>
              <p className="text-[10px] font-bold uppercase text-[var(--color-text-muted)]">Tenure</p>
              <p className="font-extrabold">{ag.start_date} → {ag.end_date}</p>
            </div>
          </div>

          <p className="text-[11px] font-mono text-[var(--color-text-muted)] break-all">
            Document SHA-256 Hash: {ag.document_hash}
          </p>

          {done || signer.status === "signed" ? (
            <div className="rounded-2xl bg-emerald-50 border border-emerald-200 p-6 text-center space-y-2">
              <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
              <h2 className="text-base font-extrabold text-emerald-900">Signature Recorded Successfully</h2>
              <p className="text-xs text-emerald-800">
                Your electronic signature has been bound to {ag.agreement_number} (v{ag.version}) with timestamp and document hash.
              </p>
            </div>
          ) : !session.owner_approved_current_version ? (
            <div className="rounded-2xl bg-amber-50 border border-amber-200 p-5 text-xs font-bold text-amber-900">
              Signing is locked until the Property Owner explicitly approves version v{ag.version} in their NRI Dashboard.
            </div>
          ) : (
            <div className="space-y-4">
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-extrabold">Draw Your Signature Below (Mouse, Stylus, or Finger)</label>
                  <button type="button" onClick={clearCanvas} className="inline-flex items-center gap-1 text-xs font-bold text-slate-600 hover:text-rose-600">
                    <RotateCcw className="h-3.5 w-3.5" /> Clear / Redraw
                  </button>
                </div>
                <canvas
                  ref={canvasRef}
                  width={680}
                  height={180}
                  onMouseDown={startDraw}
                  onMouseMove={moveDraw}
                  onMouseUp={endDraw}
                  onMouseLeave={endDraw}
                  onTouchStart={startDraw}
                  onTouchMove={moveDraw}
                  onTouchEnd={endDraw}
                  className="w-full h-44 rounded-2xl border-2 border-dashed border-slate-300 bg-white touch-none cursor-crosshair"
                />
                <p className="mt-1 text-[11px] text-[var(--color-text-muted)]">
                  Method: Electronic Handwritten Signature Capture (distinct from CCA certificate-based eSign).
                </p>
              </div>

              <label className="flex items-start gap-2.5 text-xs">
                <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5" />
                <span>
                  I, <strong>{signer.signer_name}</strong>, confirm I have reviewed {ag.agreement_number} (v{ag.version}) and consent to applying my electronic signature to this agreement.
                </span>
              </label>

              {err && <p className="rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{err}</p>}

              <button
                type="button"
                disabled={!hasStroke || !consent || submitting}
                onClick={handleSign}
                className="btn-gradient-primary w-full !py-3 text-sm font-extrabold disabled:opacity-50"
              >
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" />}
                Confirm &amp; Submit Signature
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
