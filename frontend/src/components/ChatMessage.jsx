import React from 'react';
import { Terminal } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import MarkdownCodeBlock from './MarkdownCodeBlock';

export default function ChatMessage({ message }) {
  const isUser = message.role === 'user';

  return (
    <div className={`flex gap-3 max-w-4xl ${isUser ? 'ml-auto justify-end' : 'mr-auto justify-start'}`}>
      {!isUser && (
        <div className="w-7 h-7 rounded-full bg-blue-500/20 border border-blue-500/40 text-blue-400 flex items-center justify-center shrink-0 text-xs">
          <Terminal className="w-3.5 h-3.5" />
        </div>
      )}
      <div
        className={`rounded-2xl px-4 py-3 text-sm max-w-3xl ${
          isUser ? 'bg-[#21262d] text-white border border-[#30363d]' : 'bg-[#161b22] border border-[#30363d]'
        }`}
      >
        {isUser ? (
          <div className="whitespace-pre-wrap">{message.content}</div>
        ) : (
          <>
            <ReactMarkdown components={{ code: MarkdownCodeBlock }}>
              {message.content}
            </ReactMarkdown>
            {message.telemetry && (
              <div className="mt-2 pt-2 border-t border-[#30363d]/60 text-[11px] font-mono text-[#8b949e] flex items-center gap-2">
                {message.telemetry.tokens_per_sec && (
                  <span className="text-emerald-400 font-semibold">
                    ⚡ {message.telemetry.tokens_per_sec} tok/s
                  </span>
                )}
                {message.telemetry.eval_count && <span>• {message.telemetry.eval_count} tokens</span>}
                {message.telemetry.duration_sec && <span>• {message.telemetry.duration_sec}s</span>}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
