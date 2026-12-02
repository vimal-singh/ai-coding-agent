import React, { useState } from 'react';
import Header from './components/Header';
import ChatFeed from './components/ChatFeed';
import CodeDrawer from './components/CodeDrawer';
import ChatInput from './components/ChatInput';
import { useOllamaHealth } from './hooks/useOllamaHealth';
import { useChatStream } from './hooks/useChatStream';

export default function App() {
  const [input, setInput] = useState('');
  const [attachedCode, setAttachedCode] = useState('');
  const [codeLang, setCodeLang] = useState('python');
  const [showCodeDrawer, setShowCodeDrawer] = useState(false);
  const [mode, setMode] = useState('general');
  const [numCtx, setNumCtx] = useState(8192);
  const [temperature, setTemperature] = useState(0.2);

  const { ollamaStatus, models, selectedModel, setSelectedModel } = useOllamaHealth();
  const { messages, isStreaming, sendMessage, stopStreaming, clearMessages } = useChatStream();

  const handleSend = e => {
    if (e) e.preventDefault();
    if (isStreaming) return;

    let userContent = input.trim();
    if (!userContent && !attachedCode.trim()) return;

    if (attachedCode.trim()) {
      userContent += `\n\n\`\`\`${codeLang}\n${attachedCode.trim()}\n\`\`\``;
      setAttachedCode('');
      setShowCodeDrawer(false);
    }

    setInput('');
    sendMessage({
      userContent,
      model: selectedModel,
      mode,
      temperature,
      numCtx,
    });
  };

  return (
    <div className="flex flex-col h-screen bg-[#0d1117] text-[#c9d1d9]">
      <Header
        mode={mode}
        onModeChange={setMode}
        models={models}
        selectedModel={selectedModel}
        onModelChange={setSelectedModel}
        ollamaStatus={ollamaStatus}
        onClearChat={clearMessages}
      />

      <ChatFeed messages={messages} />

      {showCodeDrawer && (
        <CodeDrawer
          codeLang={codeLang}
          onCodeLangChange={setCodeLang}
          attachedCode={attachedCode}
          onAttachedCodeChange={setAttachedCode}
        />
      )}

      <ChatInput
        input={input}
        onInputChange={setInput}
        showCodeDrawer={showCodeDrawer}
        onToggleCodeDrawer={() => setShowCodeDrawer(prev => !prev)}
        numCtx={numCtx}
        onNumCtxChange={setNumCtx}
        temperature={temperature}
        onTemperatureChange={setTemperature}
        isStreaming={isStreaming}
        onSend={handleSend}
        onStop={stopStreaming}
      />
    </div>
  );
}
