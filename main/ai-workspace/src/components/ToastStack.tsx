import { X } from "lucide-react";
import { useWorkspace } from "../store/workspace";

export default function ToastStack() {
  const toasts = useWorkspace((s) => s.toasts);
  const dismissToast = useWorkspace((s) => s.dismissToast);

  return (
    <div className="fixed bottom-4 right-4 z-[60] flex w-[320px] flex-col gap-2">
      {toasts.map((t) => (
        <div
          key={t.id}
          className="flex items-start gap-2 rounded-2xl border border-zinc-200 bg-white px-4 py-3 text-sm shadow-lg"
        >
          <span className="flex-1">{t.text}</span>
          <button
            type="button"
            onClick={() => dismissToast(t.id)}
            className="rounded-lg p-1 hover:bg-zinc-100 text-zinc-500"
            aria-label="Dismiss"
          >
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}