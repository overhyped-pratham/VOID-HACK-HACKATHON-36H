import React, { useState, useRef, useEffect } from "react";
import { Bot, Send, X, Sparkles, Trash2, AlertCircle, User } from "lucide-react";
import { askGeminiChat } from "../api";

const QUICK_PROMPTS = [
  "Summarize the loaded dataset and mule counts",
  "Explain the active victim's money trail",
  "Which accounts should be frozen first?",
  "How does the MP1–MP8 scoring engine work?",
];

export default function GeminiChatbot({ activeVictim }) {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [modelName, setModelName] = useState("gemini-3.5-flash-lite");
  const [messages, setMessages] = useState([
    {
      role: "model",
      text: "I am the Abhedya-Chakra Forensic Copilot powered by Gemini. Ask me about the loaded dataset, mule scores, freeze candidates, or the currently selected victim trace.",
    },
  ]);

  const endRef = useRef(null);

  useEffect(() => {
    if (open) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, open, loading]);

  const sendMessage = async (textOverride) => {
    const text = (textOverride ?? input).trim();
    if (!text || loading) return;

    const history = messages
      .slice(-10)
      .map((m) => ({ role: m.role, text: m.text }));

    setMessages((prev) => [...prev, { role: "user", text }]);
    if (!textOverride) setInput("");
    setLoading(true);
    setError(null);

    try {
      const res = await askGeminiChat({
        message: text,
        history,
        victim: activeVictim || null,
      });
      if (res.model) setModelName(res.model);
      setMessages((prev) => [...prev, { role: "model", text: res.reply }]);
    } catch (err) {
      setError(err.message || "Failed to reach Gemini Copilot.");
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const clearChat = () => {
    setError(null);
    setMessages([
      {
        role: "model",
        text: "Chat cleared. Ask any question about the dataset, flagged mules, or active victim trace.",
      },
    ]);
  };

  return (
    <>
      {/* Floating launcher button */}
      {!open && (
        <button
          onClick={() => setOpen(true)}
          title="Open Gemini Forensic Copilot"
          className="fixed bottom-12 right-5 z-50 flex items-center gap-2 px-4 py-2.5 rounded-full bg-[#2C2623] hover:bg-[#1E1A18] text-white text-xs font-bold shadow-lg border border-[#D96B27]/60 cursor-pointer transition-transform hover:scale-105"
        >
          <Sparkles className="w-4 h-4 text-[#D96B27]" />
          <span>Gemini Copilot</span>
        </button>
      )}

      {/* Chat Drawer */}
      {open && (
        <div className="fixed bottom-5 right-5 z-50 w-[390px] max-w-[calc(100vw-2rem)] h-[540px] max-h-[calc(100vh-3rem)] bg-white border border-[#E2D9C8] rounded-lg shadow-2xl flex flex-col overflow-hidden">
          {/* Header */}
          <div className="bg-[#2C2623] text-white px-4 py-3 flex items-center justify-between border-b border-[#D96B27]/40">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-md bg-[#D96B27]/20 border border-[#D96B27] flex items-center justify-center">
                <Bot className="w-4 h-4 text-[#D96B27]" />
              </div>
              <div>
                <div className="text-xs font-bold tracking-wide">Abhedya Gemini Copilot</div>
                <div className="text-[10px] font-mono text-[#CFC6BC] flex items-center gap-1.5">
                  <span>{modelName}</span>
                  {activeVictim && (
                    <span className="px-1.5 py-0.2 bg-[#D96B27]/25 text-[#FDBA8C] rounded">
                      {activeVictim}
                    </span>
                  )}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={clearChat}
                title="Clear conversation"
                className="p-1.5 text-[#CFC6BC] hover:text-white rounded hover:bg-white/10 cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setOpen(false)}
                title="Close"
                className="p-1.5 text-[#CFC6BC] hover:text-white rounded hover:bg-white/10 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-3.5 space-y-3 bg-[#FAF6EE]">
            {messages.map((m, idx) => {
              const isUser = m.role === "user";
              return (
                <div key={idx} className={`flex gap-2 ${isUser ? "justify-end" : "justify-start"}`}>
                  {!isUser && (
                    <div className="w-6 h-6 rounded-full bg-[#2C2623] text-[#D96B27] flex items-center justify-center shrink-0 mt-0.5">
                      <Bot className="w-3.5 h-3.5" />
                    </div>
                  )}
                  <div
                    className={`max-w-[82%] rounded-md px-3 py-2 text-xs leading-relaxed whitespace-pre-wrap ${
                      isUser
                        ? "bg-[#D96B27] text-white font-medium"
                        : "bg-white border border-[#E8E2D5] text-[#2C2623] shadow-2xs"
                    }`}
                  >
                    {m.text}
                  </div>
                  {isUser && (
                    <div className="w-6 h-6 rounded-full bg-[#E8E2D5] text-[#2C2623] flex items-center justify-center shrink-0 mt-0.5">
                      <User className="w-3.5 h-3.5" />
                    </div>
                  )}
                </div>
              );
            })}

            {loading && (
              <div className="flex gap-2 items-center text-xs text-[#746D65] font-mono">
                <div className="w-6 h-6 rounded-full bg-[#2C2623] text-[#D96B27] flex items-center justify-center">
                  <Sparkles className="w-3.5 h-3.5 animate-pulse" />
                </div>
                <span>Analyzing forensic context...</span>
              </div>
            )}

            {error && (
              <div className="bg-[#FDF2F2] border border-[#F8B4B4] rounded p-2.5 text-[11px] text-[#991B1B] flex items-start gap-2">
                <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <div ref={endRef} />
          </div>

          {/* Quick prompts */}
          {messages.length <= 2 && !loading && (
            <div className="px-3 py-2 bg-white border-t border-[#EFEAE1] flex flex-wrap gap-1.5">
              {QUICK_PROMPTS.map((q) => (
                <button
                  key={q}
                  onClick={() => sendMessage(q)}
                  className="text-[10px] font-mono px-2 py-1 rounded bg-[#FAF6EE] hover:bg-[#FFF4EC] border border-[#E8E2D5] hover:border-[#D96B27] text-[#2C2623] cursor-pointer text-left"
                >
                  {q}
                </button>
              ))}
            </div>
          )}

          {/* Input */}
          <div className="p-2.5 bg-white border-t border-[#E8E2D5] flex items-end gap-2">
            <textarea
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about mules, traces, freeze targets..."
              className="flex-1 resize-none rounded-sm border border-[#E8E2D5] bg-[#FAF6EE] px-2.5 py-2 text-xs text-[#2C2623] focus:outline-none focus:border-[#D96B27]"
            />
            <button
              onClick={() => sendMessage()}
              disabled={loading || !input.trim()}
              className="px-3 py-2 rounded-sm bg-[#D96B27] hover:bg-[#C25B1C] disabled:opacity-40 text-white cursor-pointer flex items-center justify-center"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}
    </>
  );
}
