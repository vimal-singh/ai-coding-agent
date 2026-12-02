import React from 'react';
import { Code, Send, Square } from 'lucide-react';
import { CTX_OPTIONS, TEMP_OPTIONS } from '../constants/modes';

export default function ChatInput({
  input,
  onInputChange,
  showCodeDrawer,
  onToggleCodeDrawer,
  numCtx,
  onNumCtxChange,
  temperature,
  onTemperatureChange,
  isStreaming,
  onSend,
  onStop,
}) {
  const handleKeyDown = e => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      onSend();
    }
  };

  return (
    <footer className="border-t border-[#30363d] bg-[#161b22] p-4">
      <div className="max-w-5xl mx-auto">
        <form onSubmit={onSend} className="relative flex flex-col bg-[#0d1117] border border-[#30363d] rounded-xl">
          <textarea
            rows="2"
            value={input}
            onChange={e => onInputChange(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a coding question, request refactoring, or paste an issue... (Enter to send, Shift+Enter for newline)"
            className="w-full bg-transparent px-4 pt-3 pb-10 text-sm text-[#c9d1d9] focus:outline-none resize-none"
          />
          <div className="absolute bottom-2 left-3 right-3 flex items-center justify-between pointer-events-none">
            <div className="flex items-center space-x-2 pointer-events-auto">
              <button
                type="button"
                onClick={onToggleCodeDrawer}
                className={`px-2 py-1 rounded border text-[11px] font-mono flex items-center gap-1 transition ${
                  showCodeDrawer
                    ? 'bg-emerald-500/10 border-emerald-500/40 text-emerald-300'
                    : 'bg-[#21262d] hover:bg-[#30363d] border-[#30363d] text-[#8b949e] hover:text-white'
                }`}
              >
                <Code className="w-3 h-3 text-emerald-400" />
                <span>Attach Code</span>
              </button>
              <select
                value={numCtx}
                onChange={e => onNumCtxChange(Number(e.target.value))}
                className="bg-[#21262d] border border-[#30363d] rounded px-2 py-1 text-[11px] font-mono text-[#8b949e] focus:outline-none"
                title="Context Window (num_ctx)"
              >
                {CTX_OPTIONS.map(opt => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              <select
                value={temperature}
                onChange={e => onTemperatureChange(Number(e.target.value))}
                className="bg-[#21262d] border border-[#30363d] rounded px-2 py-1 text-[11px] font-mono text-[#8b949e] focus:outline-none"
                title="Temperature"
              >
                {TEMP_OPTIONS.map(opt => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="pointer-events-auto flex items-center gap-2">
              {isStreaming ? (
                <button
                  type="button"
                  onClick={onStop}
                  className="px-2.5 py-1 rounded-lg bg-rose-600 hover:bg-rose-500 text-xs font-medium text-white flex items-center gap-1.5"
                >
                  <Square className="w-3 h-3 fill-white" />
                  Stop
                </button>
              ) : (
                <button
                  type="submit"
                  className="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-medium text-white flex items-center gap-1.5"
                >
                  <span>Send</span>
                  <Send className="w-3 h-3" />
                </button>
              )}
            </div>
          </div>
        </form>
      </div>
    </footer>
  );
}
