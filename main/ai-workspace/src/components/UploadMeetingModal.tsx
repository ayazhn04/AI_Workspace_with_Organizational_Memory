import { X } from "lucide-react";
import { useState } from "react";
import { useWorkspace } from "../store/workspace";

export default function UploadMeetingModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const startUploadJob = useWorkspace((s) => s.startUploadJob);
  const jobs = useWorkspace((s) => s.uploadJobs);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");

  const active = jobs[0];

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50">
      <div className="absolute inset-0 bg-black/30" onClick={onClose} />
      <div className="absolute left-1/2 top-1/2 w-[95%] max-w-xl -translate-x-1/2 -translate-y-1/2 rounded-2xl border border-zinc-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-zinc-200 p-4">
          <div>
            <div className="text-sm font-semibold">Upload meeting</div>
            <div className="text-xs text-zinc-500">Transcribe, summarize, extract tasks/events</div>
          </div>
          <button className="rounded-xl p-2 hover:bg-zinc-100" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <div className="p-4 space-y-4">
          <div className="grid gap-2">
            <label className="text-xs font-semibold text-zinc-600">Meeting title (optional)</label>
            <input
              className="rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Weekly Sync"
            />
          </div>

          <div className="grid gap-2">
            <label className="text-xs font-semibold text-zinc-600">Video or audio file</label>
            <input
              type="file"
              accept=".mp4,.m4a,.mp3,.wav,.webm,video/mp4,video/webm,audio/mp4,audio/mpeg,audio/mp3,audio/wav,audio/webm"
              className="rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none file:mr-3 file:rounded-xl file:border-0 file:bg-zinc-900 file:px-3 file:py-1.5 file:text-white"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </div>

          <button
            onClick={() => file && void startUploadJob(file, title.trim() || undefined)}
            disabled={!file}
            className="w-full rounded-2xl bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Upload and process
          </button>

          {active && (
            <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-3">
              <div className="text-sm font-semibold">Pipeline</div>
              <div className="mt-2 text-xs text-zinc-600">Status: {active.status}</div>

              <div className="mt-3 h-2 w-full rounded-full bg-zinc-200">
                <div className="h-2 rounded-full bg-zinc-900" style={{ width: `${active.progress}%` }} />
              </div>

              <div className="mt-3 grid grid-cols-5 gap-2 text-[11px] text-zinc-600">
                {["uploading", "transcribing", "summarizing", "extracting", "done"].map((s) => (
                  <div
                    key={s}
                    className={`rounded-xl border px-2 py-1 text-center ${
                      active.status === s ? "border-zinc-900 bg-white text-zinc-900" : "border-zinc-200 bg-white"
                    }`}
                  >
                    {s}
                  </div>
                ))}
              </div>

              {active.status === "done" && (
                <div className="mt-3 text-xs text-zinc-600">✅ Meeting created. Open Meetings page.</div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
