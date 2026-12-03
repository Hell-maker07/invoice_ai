import React, { useEffect, useRef, useState } from "react";
import { ClipboardCheck, FileSearch, FileText, LoaderCircle, ShieldCheck, UploadCloud, X } from "lucide-react";
import { api } from "../api/client";
import { DemoScenarios } from "../components/DemoScenarios";

interface UploadPageProps {
  onStartedExecution: (invoiceId: number) => void;
}

const ACCEPTED_EXTS = [".pdf", ".jpg", ".jpeg", ".png"];
const STEPS = [
  { title: "Read the invoice", detail: "Extract the vendor, PO number, line items and totals.", icon: FileSearch },
  { title: "Match and recalculate", detail: "Compare items with the purchase order and check the math.", icon: ClipboardCheck },
  { title: "See the decision", detail: "Open the report or review a flagged case.", icon: ShieldCheck },
];

export function UploadPage({ onStartedExecution }: UploadPageProps) {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const busy = uploading || demoBusy;

  useEffect(() => {
    if (!file?.type.startsWith("image/")) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const selectFile = (selected: File | null) => {
    if (!selected || busy) return;
    setError(null);
    setFile(null);
    const extension = selected.name.slice(selected.name.lastIndexOf(".")).toLowerCase();
    if (!ACCEPTED_EXTS.includes(extension)) {
      setError("Choose a PDF, JPG, JPEG or PNG file.");
    } else if (selected.size === 0) {
      setError("This file is empty. Choose a different invoice.");
    } else if (selected.size > 20 * 1024 * 1024) {
      setError("This file exceeds the 20 MB limit.");
    } else {
      setFile(selected);
    }
  };

  const start = async () => {
    if (!file || busy) return;
    setUploading(true);
    setError(null);
    try {
      const detail = await api.uploadInvoice(file, true);
      onStartedExecution(detail.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not upload this invoice.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <header>
        <h1 className="workspace-title">Verify an invoice</h1>
        <p className="mt-1.5 text-sm text-[#53685d]">Upload a supplier invoice to check it against a purchase order.</p>
      </header>

      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1.75fr)_minmax(270px,1fr)]">
        <section aria-labelledby="upload-heading" className="workspace-surface p-4 sm:p-6">
          <h2 id="upload-heading" className="text-base font-bold text-[#19352c]">Invoice document</h2>
          <input
            ref={inputRef}
            type="file"
            aria-label="Choose an invoice"
            accept={ACCEPTED_EXTS.join(",")}
            className="hidden"
            onChange={(event) => {
              const selected = event.currentTarget.files?.item(0) ?? null;
              event.currentTarget.value = "";
              selectFile(selected);
            }}
          />

          <div
            onDragOver={(event) => {
              event.preventDefault();
              if (!busy) setDragOver(true);
            }}
            onDragLeave={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragOver(false);
            }}
            onDrop={(event) => {
              event.preventDefault();
              setDragOver(false);
              if (busy) return;
              if (event.dataTransfer.files.length !== 1) {
                setFile(null);
                setError("Upload one invoice at a time.");
                return;
              }
              selectFile(event.dataTransfer.files.item(0));
            }}
            className={`mt-4 grid justify-items-center rounded-xl border-2 border-dashed p-5 text-center sm:p-9 ${dragOver ? "border-[#178361] bg-[#e6f5ec]" : "border-[#bad2c4] bg-[#f7fbf8]"}`}
          >
            <span className="grid h-12 w-12 place-items-center rounded-xl bg-[#e6f3eb] text-[#17694f]">
              <UploadCloud size={25} aria-hidden="true" />
            </span>
            <p className="mt-3 text-sm font-semibold text-[#19352c]">Drag and drop an invoice</p>
            <p className="mt-1 text-xs text-[#53685d]">PDF, JPG, JPEG or PNG up to 20 MB</p>
            <button type="button" className="workspace-secondary mt-4" disabled={busy} onClick={() => inputRef.current?.click()}>
              {file ? "Replace file" : "Choose file"}
            </button>
          </div>

          {error && <p role="alert" className="workspace-error mt-4">{error}</p>}

          {file && (
            <div className="mt-4 space-y-4">
              <div className="flex min-w-0 items-center gap-3 rounded-xl border border-[#dce6df] bg-[#f7fbf8] px-3 py-2.5">
                <FileText size={19} className="shrink-0 text-[#17694f]" aria-hidden="true" />
                <div className="min-w-0 grow">
                  <p className="break-words text-sm font-semibold text-[#19352c]">{file.name}</p>
                  <p className="text-xs text-[#53685d]">{(file.size / 1024).toFixed(1)} KB</p>
                </div>
                <button type="button" disabled={busy} aria-label="Remove selected file" className="rounded-lg p-2 text-[#53685d] hover:bg-[#e8f0ea]"
                  onClick={() => { setFile(null); setError(null); }}>
                  <X size={17} aria-hidden="true" />
                </button>
              </div>
              {previewUrl && <img src={previewUrl} alt="Selected invoice preview" className="mx-auto max-h-56 rounded-lg border border-[#dce6df] object-contain" />}
              <button type="button" className="workspace-primary w-full sm:w-auto" disabled={busy} onClick={() => void start()}>
                {uploading ? <LoaderCircle size={17} className="motion-safe:animate-spin" /> : <ShieldCheck size={17} />}
                {uploading ? "Starting verification…" : "Start verification"}
              </button>
            </div>
          )}
        </section>

        <aside className="workspace-surface p-5" aria-labelledby="process-heading">
          <h2 id="process-heading" className="text-base font-bold text-[#19352c]">What happens next</h2>
          <ol className="mt-4 space-y-4">
            {STEPS.map(({ title, detail, icon: Icon }) => (
              <li key={title} className="flex gap-3">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-[#eaf4ed] text-[#17694f]"><Icon size={17} aria-hidden="true" /></span>
                <div>
                  <h3 className="text-sm font-semibold text-[#19352c]">{title}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-[#53685d]">{detail}</p>
                </div>
              </li>
            ))}
          </ol>
        </aside>
      </div>

      <DemoScenarios disabled={uploading} onStartedExecution={onStartedExecution} onBusyChange={setDemoBusy} />
    </div>
  );
}
