import React, { useEffect, useRef } from 'react';
import { Sparkles } from 'lucide-react';
import ChatMessage from './ChatMessage';

export default function ChatFeed({ messages }) {
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  return (
    <main className="flex-1 overflow-y-auto px-4 py-6 space-y-6 max-w-5xl mx-auto w-full">
      {messages.length === 0 ? (
        <div className="border border-[#30363d] bg-[#161b22]/80 rounded-xl p-8 text-center space-y-4 my-8">
          <div className="w-12 h-12 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 mx-auto flex items-center justify-center">
            <Sparkles className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-white">Your Local Llama 3 AI Coding Assistant</h2>
          <p className="text-sm text-[#8b949e] max-w-lg mx-auto">
            Ready to write, audit, optimize, and test code completely offline and private on your machine.
          </p>
        </div>
      ) : (
        messages.map((msg, i) => <ChatMessage key={i} message={msg} />)
      )}
      <div ref={messagesEndRef} />
    </main>
  );
}
