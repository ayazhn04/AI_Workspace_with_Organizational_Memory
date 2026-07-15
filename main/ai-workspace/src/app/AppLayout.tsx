import { Outlet } from "react-router-dom";
import { useState, useEffect } from "react";
import Sidebar from "../components/Sidebar";
import { useWorkspace } from "../store/workspace";
import Topbar from "../components/Topbar";
import ToastStack from "../components/ToastStack";
import SuggestionsPanel from "../components/SuggestionsPanel";
import DetailsDrawer from "../components/DetailsDrawer";
import UploadMeetingModal from "../components/UploadMeetingModal";
import CommandPalette from "../components/CommandPalette";
import MobileSidebar from "../components/MobileSidebar";

// Keep your existing AIDrawer if you want; optional
import AIDrawer from "../components/AIDrawer";

export default function AppLayout() {
  const [aiOpen, setAiOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);
  const loadFromApi = useWorkspace((s) => s.loadFromApi);
  const connectRealtime = useWorkspace((s) => s.connectRealtime);
  const disconnectRealtime = useWorkspace((s) => s.disconnectRealtime);
  const apiLoading = useWorkspace((s) => s.apiLoading);
  const apiError = useWorkspace((s) => s.apiError);
  const apiReady = useWorkspace((s) => s.apiReady);

  useEffect(() => {
    loadFromApi();
    connectRealtime();
    return () => disconnectRealtime();
  }, [loadFromApi, connectRealtime, disconnectRealtime]);

  return (
    <div className="min-h-screen bg-zinc-50 text-zinc-900" style={{ backgroundColor: "#f4f4f5", color: "#18181b" }}>
      <div className="flex">
        <Sidebar />

        <div className="flex min-h-screen flex-1 flex-col">
          <Topbar
            onOpenAI={() => setAiOpen(true)}
            onOpenUpload={() => setUploadOpen(true)}
            onOpenMobileMenu={() => setMobileMenu(true)}
          />

          <main className="flex-1 p-5">
            {apiLoading && (
              <div className="mx-auto mb-3 w-full max-w-7xl rounded-xl border border-zinc-200 bg-white px-4 py-2 text-sm text-zinc-600">
                Loading backend data...
              </div>
            )}
            {!apiLoading && !apiReady && apiError && (
              <div className="mx-auto mb-3 w-full max-w-7xl rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
                Backend unavailable: {apiError}
              </div>
            )}
            <div className="mx-auto w-full max-w-7xl grid grid-cols-1 gap-5 lg:grid-cols-12">
              <div className="lg:col-span-9">
                <Outlet />
              </div>
              <div className="lg:col-span-3 space-y-5">
                <SuggestionsPanel />
              </div>
            </div>
          </main>
        </div>
      </div>

      <MobileSidebar open={mobileMenu} onClose={() => setMobileMenu(false)} />
      <CommandPalette />
      <AIDrawer open={aiOpen} onClose={() => setAiOpen(false)} />
      <UploadMeetingModal open={uploadOpen} onClose={() => setUploadOpen(false)} />
      <DetailsDrawer />
      <ToastStack />
    </div>
  );
}
