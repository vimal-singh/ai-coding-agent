export const MODES = [
  { id: 'general', name: 'General', desc: 'General Software Engineer' },
  { id: 'bug_finder', name: 'Bug Hunter', desc: 'Bug & Security Auditor' },
  { id: 'refactor', name: 'Refactor', desc: 'Clean Architecture & Refactoring' },
  { id: 'tests', name: 'Tests', desc: 'Unit & Integration Test Specialist' },
  { id: 'explainer', name: 'Explainer', desc: 'Code Explainer' },
];

export const CODE_LANGUAGES = [
  { value: 'python', label: 'Python' },
  { value: 'javascript', label: 'JavaScript / TypeScript' },
  { value: 'bash', label: 'Bash' },
  { value: 'sql', label: 'SQL' },
  { value: 'rust', label: 'Rust' },
  { value: 'go', label: 'Go' },
];

export const CTX_OPTIONS = [
  { value: 2048, label: '2k ctx' },
  { value: 4096, label: '4k ctx' },
  { value: 8192, label: '8k ctx' },
  { value: 16384, label: '16k ctx' },
  { value: 32768, label: '32k ctx' },
];

export const TEMP_OPTIONS = [
  { value: 0.0, label: '0.0T' },
  { value: 0.2, label: '0.2T' },
  { value: 0.5, label: '0.5T' },
  { value: 0.8, label: '0.8T' },
];
