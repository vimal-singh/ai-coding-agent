import { useState, useRef, useCallback } from 'react';

/**
 * Manages chat messages, SSE token streaming from /api/chat, telemetry capture,
 * and immediate stream cancellation on user stop.
 */
export function useChatStream() {
  const [messages, setMessages] = useState([]);
  const [isStreaming, setIsStreaming] = useState(false);

  const abortControllerRef = useRef(null);
  const activeReaderRef = useRef(null);

  const sendMessage = useCallback(async ({ userContent, model, mode, temperature, numCtx }) => {
    if (isStreaming || !userContent) return;

    const newMessages = [...messages, { role: 'user', content: userContent }];
    setMessages(newMessages);
    setIsStreaming(true);

    const botIndex = newMessages.length;
    setMessages(prev => [...prev, { role: 'assistant', content: '' }]);

    abortControllerRef.current = new AbortController();
    let accumulated = '';
    const streamStart = performance.now();
    let telemetry = null;

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model,
          messages: newMessages,
          mode,
          temperature,
          num_ctx: numCtx,
        }),
        signal: abortControllerRef.current.signal,
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const reader = res.body.getReader();
      activeReaderRef.current = reader;
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop();

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          try {
            const data = JSON.parse(line.slice(6));
            if (data.error) {
              accumulated += `\n\n> ⚠️ **Error:** ${data.error}`;
            } else if (data.content) {
              accumulated += data.content;
            }
            if (data.done) {
              telemetry = {
                tokens_per_sec: data.tokens_per_sec,
                eval_count: data.eval_count,
                duration_sec:
                  data.duration_sec || Number(((performance.now() - streamStart) / 1000).toFixed(2)),
              };
            }
            setMessages(prev => {
              const updated = [...prev];
              updated[botIndex] = { role: 'assistant', content: accumulated, telemetry };
              return updated;
            });
          } catch {
            // Ignore partial JSON chunk until next SSE line completes
          }
        }
      }
    } catch (err) {
      if (err.name === 'AbortError') {
        accumulated += '\n\n*(Generation stopped by user)*';
      } else {
        accumulated += `\n\n> ⚠️ **Connection failed:** ${err.message}. Make sure Ollama is running.`;
      }
      setMessages(prev => {
        const updated = [...prev];
        updated[botIndex] = { role: 'assistant', content: accumulated, telemetry };
        return updated;
      });
    } finally {
      setIsStreaming(false);
      activeReaderRef.current = null;
      abortControllerRef.current = null;
    }
  }, [isStreaming, messages]);

  const stopStreaming = useCallback(() => {
    if (activeReaderRef.current) {
      activeReaderRef.current.cancel().catch(() => {});
    }
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  return {
    messages,
    isStreaming,
    sendMessage,
    stopStreaming,
    clearMessages,
  };
}
