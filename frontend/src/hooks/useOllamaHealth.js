import { useState, useEffect, useCallback } from 'react';

/**
 * Polls /api/health to track Ollama connectivity and available local models.
 */
export function useOllamaHealth(pollIntervalMs = 15000) {
  const [models, setModels] = useState(['llama3']);
  const [selectedModel, setSelectedModel] = useState('llama3');
  const [ollamaStatus, setOllamaStatus] = useState('checking'); // 'connected' | 'disconnected' | 'checking'

  const checkHealth = useCallback(async () => {
    try {
      const res = await fetch('/api/health');
      const data = await res.json();
      if (data?.ollama?.status === 'connected') {
        setOllamaStatus('connected');
        const available = data.ollama.models;
        if (available?.length > 0) {
          setModels(available);
          setSelectedModel(prev => (available.includes(prev) ? prev : available[0]));
        }
      } else {
        setOllamaStatus('disconnected');
      }
    } catch {
      setOllamaStatus('disconnected');
    }
  }, []);

  useEffect(() => {
    checkHealth();
    const interval = setInterval(checkHealth, pollIntervalMs);
    return () => clearInterval(interval);
  }, [checkHealth, pollIntervalMs]);

  return {
    ollamaStatus,
    models,
    selectedModel,
    setSelectedModel,
    checkHealth,
  };
}
