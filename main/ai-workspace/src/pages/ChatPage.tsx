import { useMemo, useState } from "react";
import { useWorkspace } from "../store/workspace";

export default function ChatPage() {
  const chats = useWorkspace((s) => s.chats);
  const messages = useWorkspace((s) => s.messages);
  const selectedChatId = useWorkspace((s) => s.selectedChatId);
  const selectChat = useWorkspace((s) => s.selectChat);
  const sendMessage = useWorkspace((s) => s.sendMessage);
  const openDrawer = useWorkspace((s) => s.openDrawer);

  const [text, setText] = useState("");

  const chatMessages = useMemo(
    () => messages.filter((m) => m.chatId === selectedChatId),
    [messages, selectedChatId]
  );

  const selectedChat = chats.find((c) => c.id === selectedChatId) ?? chats[0];
  const meId = useWorkspace((s) => s.meId);

  if (!selectedChat) {
    return (
      <div className="rounded-2xl border border-dashed border-zinc-200 bg-zinc-50 p-8 text-center text-sm text-zinc-500">
        No chats yet. Create a chat to get started.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      <div className="lg:col-span-3">
        <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <div className="text-sm font-semibold">Chats</div>
            <button className="rounded-xl border border-zinc-200 px-3 py-1.5 text-sm hover:bg-zinc-50">
              + New
            </button>
          </div>

          <div className="mt-3 space-y-2">
            {chats.map((c) => {
              const isActive = c.id === selectedChatId;
              const last = messages.filter((m) => m.chatId === c.id).slice(-1)[0]?.text;

              return (
                <button
                  key={c.id}
                  onClick={() => selectChat(c.id)}
                  className={`w-full rounded-2xl border p-3 text-left transition ${
                    isActive ? "border-zinc-900 bg-zinc-900 text-white" : "border-zinc-200 bg-zinc-50 hover:bg-zinc-100"
                  }`}
                >
                  <div className="text-sm font-semibold">{c.name}</div>
                  <div className={`mt-1 text-xs ${isActive ? "text-white/70" : "text-zinc-500"} line-clamp-1`}>
                    {last ?? "No messages yet"}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <div className="lg:col-span-9">
        <div className="flex h-[70vh] flex-col rounded-2xl border border-zinc-200 bg-white shadow-sm">
          <div className="border-b border-zinc-200 p-4">
            <div className="text-sm font-semibold">{selectedChat.name}</div>
            <div className="text-xs text-zinc-500">AI moderator → Suggestions queue</div>
          </div>

          <div className="flex-1 space-y-3 overflow-auto p-4">
            {chatMessages.length === 0 && (
              <div className="flex flex-1 items-center justify-center rounded-2xl border border-dashed border-zinc-200 bg-zinc-50/50 p-6 text-center text-sm text-zinc-500">
                No messages yet. Send one below or try “I’ll finish the report by Friday” to see AI suggestions.
              </div>
            )}
            {chatMessages.map((m) => (
              <div
                key={m.id}
                role="button"
                tabIndex={0}
                onClick={() => openDrawer({ kind: "message", id: m.id })}
                onKeyDown={(e) => e.key === "Enter" && openDrawer({ kind: "message", id: m.id })}
                className={`max-w-[80%] cursor-pointer rounded-2xl p-3 text-sm transition hover:opacity-90 ${
                  m.senderId === meId
                    ? "ml-auto bg-zinc-900 text-white"
                    : m.senderId === "AI_MOD"
                    ? "border border-zinc-200 bg-amber-50/80 text-zinc-800"
                    : "bg-white border border-zinc-200 text-zinc-800"
                }`}
              >
                <div className="text-xs font-medium opacity-70">{m.senderId}</div>
                <div className="mt-1">{m.text}</div>
              </div>
            ))}
          </div>

          <div className="border-t border-zinc-200 p-4">
            <div className="flex items-center gap-2 rounded-2xl border border-zinc-200 bg-white px-3 py-2">
              <input
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    sendMessage(text);
                    setText("");
                  }
                }}
                placeholder="Try: 'finish UI today' or 'build calendar tomorrow'"
                className="w-full text-sm outline-none"
              />
              <button
                className="rounded-xl bg-zinc-900 px-3 py-2 text-sm font-medium text-white hover:bg-zinc-800"
                onClick={() => {
                  sendMessage(text);
                  setText("");
                }}
              >
                Send
              </button>
            </div>
            <div className="mt-2 text-xs text-zinc-500">
              Chat creates suggestions (not silent changes) → apply from Suggestions panel.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}