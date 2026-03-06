// Shared memory for forensic state between tabs
let sharedCache = {
    approach: 'KGW',
    startingText: 'SecureAI Analysis',
    secretKey: 'ai-security-expert-key',
    generateLen: 150,
    generatedResult: null,
    manualText: '',
    detectionResult: null
};

export const getForensicCache = (key, def) => {
    return sharedCache[key] !== undefined ? sharedCache[key] : def;
};

export const setForensicCache = (updates) => {
    sharedCache = { ...sharedCache, ...updates };
};
