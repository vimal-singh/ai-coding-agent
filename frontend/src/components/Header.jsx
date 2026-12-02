import React from 'react';
import { Terminal, Cpu, RefreshCw } from 'lucide-react';
import { MODES } from '../constants/modes';

export default function Header({
  mode,
  onModeChange,
  models,
  selectedModel,
  onModelChange,
  ollamaStatus,
  onClearChat,
}) {
  return (
    <header className="h-14 border-b border-[#30363d] bg-[#161b22] px-4 flex items-center justify-between">
      <div className="flex items-center space-x-3">
        <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
          <Terminal className="w-4 h-4" />
        </div>
        <div>
          <h1 className="text-sm font-bold text-white flex items-center gap-2">
            Llama 3 Code Assistant
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
              Local Ollama
            </span>
          </h1>
        </div>
      </div>

      <div className="flex items-center space-x-2">
        <div className="flex items-center bg-[#21262d] border border-[#30363d] rounded-lg p-0.5 text-xs">
          {MODES.map(m => (
            <button
              key={m.id}
              onClick={() => onModeChange(m.id)}
              title={m.desc}
              className={`px-2.5 py-1 rounded-md font-medium transition ${
                mode === m.id ? 'bg-emerald-600 text-white' : 'text-[#8b949e] hover:text-white'
              }`}
            >
              {m.name}
            </button>
          ))}
        </div>

        <div className="flex items-center space-x-1 bg-[#21262d] border border-[#30363d] rounded-lg px-2 py-1">
          <Cpu className="w-3.5 h-3.5 text-[#8b949e]" />
          <select
            value={selectedModel}
            onChange={e => onModelChange(e.target.value)}
            className="bg-transparent text-xs text-white focus:outline-none cursor-pointer"
          >
            {models.map(m => (
              <option key={m} value={m} className="bg-[#161b22]">
                {m}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="flex items-center space-x-3">
        <div className="flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full bg-[#21262d] border border-[#30363d]">
          <span
            className={`w-2 h-2 rounded-full ${
              ollamaStatus === 'connected' ? 'bg-emerald-400' : 'bg-rose-500 animate-pulse'
            }`}
          />
          <span className="text-[#8b949e]">
            {ollamaStatus === 'connected' ? `Ollama (${models.length} models)` : 'Ollama Offline'}
          </span>
        </div>
        <button
          onClick={onClearChat}
          title="Clear chat"
          className="p-1.5 text-[#8b949e] hover:text-white rounded-md hover:bg-[#21262d]"
        >
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>
    </header>
  );
}
