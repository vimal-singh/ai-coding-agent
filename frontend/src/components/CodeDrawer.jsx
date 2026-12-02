import React from 'react';
import { CODE_LANGUAGES } from '../constants/modes';

export default function CodeDrawer({ codeLang, onCodeLangChange, attachedCode, onAttachedCodeChange }) {
  return (
    <div className="border-t border-[#30363d] bg-[#161b22] p-4 max-w-5xl mx-auto w-full">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-semibold text-white">Attach Code Snippet</span>
        <select
          value={codeLang}
          onChange={e => onCodeLangChange(e.target.value)}
          className="bg-[#21262d] border border-[#30363d] text-xs rounded px-2 py-1 text-white"
        >
          {CODE_LANGUAGES.map(lang => (
            <option key={lang.value} value={lang.value}>
              {lang.label}
            </option>
          ))}
        </select>
      </div>
      <textarea
        rows="5"
        value={attachedCode}
        onChange={e => onAttachedCodeChange(e.target.value)}
        placeholder="Paste code or file content here..."
        className="w-full bg-[#0d1117] border border-[#30363d] rounded-lg p-3 text-xs font-mono text-white focus:outline-none focus:border-emerald-500"
      />
    </div>
  );
}
