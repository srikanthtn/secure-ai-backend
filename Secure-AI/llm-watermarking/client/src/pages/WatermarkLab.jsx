import React, { useState } from 'react';
import { Play, Search, Hash, ShieldCheck, Info, ChevronRight, Copy, Settings, Activity, Edit3, Terminal, Lock, ShieldAlert, Cpu, BarChart3, AlertCircle, RefreshCw } from 'lucide-react';
import axios from 'axios';

const WatermarkLab = () => {
    // Persistence Helpers
    const getSaved = (key, def) => {
        const val = localStorage.getItem(`watermark_${key}`);
        if (!val) return def;
        try { return JSON.parse(val); } catch { return val; }
    };

    const [approach, setApproach] = useState(() => getSaved('approach', 'TinyLlama'));
    const [startingText, setStartingText] = useState(() => getSaved('startingText', 'SecureAI Analysis'));
    const [secretKey, setSecretKey] = useState(() => getSaved('secretKey', 'ai-security-expert-key'));
    const [generateLen, setGenerateLen] = useState(() => getSaved('generateLen', 60));

    const [generatedResult, setGeneratedResult] = useState(() => getSaved('generatedResult', null));
    const [manualText, setManualText] = useState(() => getSaved('manualText', ''));
    const [detectionResult, setDetectionResult] = useState(() => getSaved('detectionResult', null));
    const [loading, setLoading] = useState(false);
    const [activeTab, setActiveTab] = useState(() => getSaved('activeTab', 'ai'));

    // Save to localStorage on changes
    React.useEffect(() => {
        localStorage.setItem('watermark_approach', JSON.stringify(approach));
        localStorage.setItem('watermark_startingText', JSON.stringify(startingText));
        localStorage.setItem('watermark_secretKey', JSON.stringify(secretKey));
        localStorage.setItem('watermark_generateLen', JSON.stringify(generateLen));
        localStorage.setItem('watermark_generatedResult', JSON.stringify(generatedResult));
        localStorage.setItem('watermark_manualText', JSON.stringify(manualText));
        localStorage.setItem('watermark_detectionResult', JSON.stringify(detectionResult));
        localStorage.setItem('watermark_activeTab', JSON.stringify(activeTab));
    }, [approach, startingText, secretKey, generateLen, generatedResult, manualText, detectionResult, activeTab]);

    const handleGenerate = async () => {
        setLoading(true);
        setGeneratedResult(null);
        setDetectionResult(null);
        setActiveTab('ai');
        try {
            const resp = await axios.post('http://localhost:8083/api/v1/watermark/generate', {
                approach,
                starting: startingText,
                secret: secretKey,
                length: generateLen
            });
            setGeneratedResult(resp.data);
        } catch (err) {
            console.error(err);
        }
        setLoading(false);
    };

    const handleDetect = async () => {
        const textToDetect = activeTab === 'ai' ? generatedResult?.text : manualText;
        if (!textToDetect) return;
        setLoading(true);
        try {
            const resp = await axios.post('http://localhost:8083/api/v1/watermark/detect', {
                approach,
                text: textToDetect,
                secret: secretKey
            });
            setDetectionResult(resp.data);
        } catch (err) {
            console.error(err);
        }
        setLoading(false);
    };

    const handleManualTextChange = (e) => {
        setManualText(e.target.value);
        setDetectionResult(null);
    };

    return (
        <div className="h-full flex flex-col gap-6 animate-in fade-in duration-700">
            <div className="flex-1 grid grid-cols-1 lg:grid-cols-4 gap-6 min-h-0">
                {/* Left: Component Instructions/Info */}
                <div className="lg:col-span-1 flex flex-col gap-6">
                    <div className="glass-panel p-5 bg-white flex flex-col gap-4">
                        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                            <span className="section-label">Forensic Logic</span>
                            <span className="status-pill status-mint">Active</span>
                        </div>
                        <div className="text-[12px] text-slate-500 leading-relaxed font-medium">
                            The Kirchenbauer-Standard (KGW) is currently enforced for all {approach} inference loops.
                            <br /><br />
                            <span className="font-bold text-slate-700 uppercase block mb-1">Strict Rule:</span>
                            Sequence-dependent partitioning ensures that every token generated carries a verifiable watermark bias calculated from the preceding context.
                        </div>
                        <div className="mt-2 p-3 bg-slate-50 border border-slate-100 rounded text-[10px] font-mono text-slate-400">
                            // Current Security Secret: <br />
                            {secretKey.substring(0, 12)}***
                        </div>
                    </div>

                    <div className="glass-panel p-5 flex-1 flex flex-col bg-white">
                        <span className="section-label mb-4 border-b border-slate-100 pb-2">Generation Params</span>
                        <div className="space-y-4">
                            <div>
                                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block mb-2">Inference Model</label>
                                <div className="grid grid-cols-1 gap-1">
                                    {['KGW', 'TinyLlama'].map(a => (
                                        <button
                                            key={a}
                                            onClick={() => setApproach(a)}
                                            className={`text-[11px] font-bold py-2 px-3 rounded border text-left transition-all ${approach === a
                                                ? 'bg-[#f0fdf4] border-[#10b981] text-[#10b981]'
                                                : 'bg-white border-slate-200 text-slate-400 hover:border-slate-300'
                                                }`}
                                        >
                                            {a === 'TinyLlama' ? 'ARISTOTLE-V4-1.1B' : 'KGW-STATISTICAL-MOCK'}
                                        </button>
                                    ))}
                                </div>
                            </div>
                            <div>
                                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block mb-2">Token Sequence Length</label>
                                <div className="flex items-center gap-3">
                                    <input type="range" min="10" max="200" step="10" value={generateLen} onChange={(e) => setGenerateLen(parseInt(e.target.value))} className="flex-1 accent-[#f87171]" />
                                    <span className="font-mono text-[11px] font-bold text-slate-600">{generateLen}</span>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Center: Live Console Output */}
                <div className="lg:col-span-2 flex flex-col gap-4 min-h-0">
                    <div className="glass-panel flex-1 flex flex-col bg-white overflow-hidden">
                        <div className="h-10 border-b border-slate-100 px-5 flex items-center justify-between bg-slate-50/50">
                            <span className="section-label">Real-Time Inference Console</span>
                            <div className="flex gap-2">
                                <button onClick={() => setActiveTab('ai')} className={`text-[10px] font-bold uppercase transition-colors px-2 py-1 rounded ${activeTab === 'ai' ? 'bg-slate-200 text-slate-900' : 'text-slate-400 hover:text-slate-600'}`}>Automated</button>
                                <button onClick={() => setActiveTab('manual')} className={`text-[10px] font-bold uppercase transition-colors px-2 py-1 rounded ${activeTab === 'manual' ? 'bg-slate-200 text-slate-900' : 'text-slate-400 hover:text-slate-600'}`}>Manual Audit</button>
                            </div>
                        </div>

                        <div className="flex-1 p-8 font-serif text-[17px] leading-[1.8] text-slate-800 overflow-y-auto bg-white/50 relative">
                            {loading ? (
                                <div className="h-full flex flex-col items-center justify-center opacity-40">
                                    <RefreshCw className="animate-spin mb-4 text-[#f87171]" size={32} />
                                    <span className="mono-font text-[11px] uppercase tracking-widest">[Synchronizing Neural Stream]</span>
                                </div>
                            ) : detectionResult ? (
                                <div className="flex flex-wrap gap-x-1 gap-y-2 animate-in slide-in-from-top-4 duration-500">
                                    {detectionResult.token_words.map((word, i) => (
                                        <span
                                            key={i}
                                            className={`px-1.5 py-0.5 rounded transition-all duration-300 border ${detectionResult.token_flags[i]
                                                ? 'bg-[#f0fdf4] text-[#10b981] border-[#86efac]'
                                                : 'bg-[#fef2f2] text-[#f87171] border-[#fecaca]'
                                                }`}
                                            title={detectionResult.token_flags[i] ? 'Authenticated (Green List)' : 'Untrusted (Red List)'}
                                        >
                                            {word}
                                        </span>
                                    ))}
                                </div>
                            ) : activeTab === 'manual' ? (
                                <textarea
                                    className="w-full h-full bg-transparent border-none outline-none resize-none font-serif text-[17px] placeholder:text-slate-200"
                                    placeholder="PASTE EXTERNAL AGENT TEXT HERE FOR FORENSIC VALIDATION..."
                                    value={manualText}
                                    onChange={handleManualTextChange}
                                />
                            ) : generatedResult ? (
                                <div className="animate-in fade-in duration-500">{generatedResult.text}</div>
                            ) : (
                                <div className="h-full flex flex-col items-center justify-center text-slate-200 opacity-50">
                                    <Terminal size={48} strokeWidth={1} />
                                    <p className="mono-font text-[11px] mt-4 tracking-widest">[WAITING FOR COMMAND EXECUTION]</p>
                                </div>
                            )}
                        </div>

                        {/* Bottom Prompt Bar - Only in AI mode */}
                        <div className="p-4 border-t border-slate-100 flex items-center gap-3 bg-white">
                            <div className="flex-1 relative">
                                <input
                                    type="text"
                                    value={startingText}
                                    onChange={(e) => setStartingText(e.target.value)}
                                    placeholder="Enter system prompt for inference loop..."
                                    className="w-full bg-[#f8fafc] border border-slate-200 rounded py-3 px-4 text-xs font-semibold focus:border-coral-500 focus:bg-white transition-all outline-none"
                                />
                                <div className="absolute right-4 top-1/2 -translate-y-1/2 text-[9px] font-mono text-slate-300 font-bold uppercase tracking-tighter">Enter to send</div>
                            </div>
                            <button
                                onClick={handleGenerate}
                                disabled={loading}
                                className="bg-[#f87171] hover:bg-[#ef4444] text-white px-6 py-3 rounded font-bold text-[11px] uppercase tracking-widest shadow-sm transition-all flex items-center gap-2 active:scale-95 disabled:opacity-50"
                            >
                                <Play size={14} fill="currentColor" />
                                Execute Prompt
                            </button>
                        </div>
                    </div>
                </div>

                {/* Right: Forensic Verification */}
                <div className="lg:col-span-1 flex flex-col gap-6">
                    <div className="glass-panel p-6 bg-white flex flex-col items-center">
                        <span className="section-label mb-6 self-start">Forensic Significance</span>
                        <div className="relative w-40 h-40 flex flex-col items-center justify-center">
                            <svg className="w-full h-full transform -rotate-90">
                                <circle cx="80" cy="80" r="70" stroke="#f1f5f9" strokeWidth="8" fill="transparent" />
                                <circle
                                    cx="80" cy="80" r="70"
                                    stroke={detectionResult ? (detectionResult.z_score > 4 ? "#10b981" : "#f59e0b") : "#cbd5e1"}
                                    strokeWidth="8"
                                    fill="transparent"
                                    strokeDasharray={440}
                                    strokeDashoffset={detectionResult ? 440 - (Math.min(detectionResult.z_score, 10) / 10) * 440 : 440}
                                    strokeLinecap="round"
                                    className="transition-all duration-1000 ease-out"
                                />
                            </svg>
                            <div className="absolute flex flex-col items-center">
                                <span className="text-3xl font-bold font-mono text-slate-800">
                                    {detectionResult ? detectionResult.z_score.toFixed(2) : "0.00"}
                                </span>
                                <span className="text-[9px] font-bold uppercase text-slate-400 tracking-tighter">Z-Score</span>
                            </div>
                        </div>
                        <div className="mt-4 flex flex-col items-center gap-1">
                            <div className={`status-pill ${detectionResult?.decision === 'WATERMARKED' ? 'status-mint' : 'text-slate-300 border-slate-200'}`}>
                                {detectionResult ? detectionResult.decision : "WAITING AUDIT"}
                            </div>
                            <p className="text-[10px] text-slate-400 font-bold mt-2">ID: {Math.random().toString(36).substr(2, 9).toUpperCase()}</p>
                        </div>
                    </div>

                    <div className="glass-panel p-5 bg-white flex-1 flex flex-col gap-4">
                        <span className="section-label mb-2 border-b border-slate-100 pb-2">Integrated Controls</span>
                        <div className="space-y-3">
                            <button
                                onClick={handleDetect}
                                disabled={loading || (!generatedResult && !manualText)}
                                className="w-full py-3 px-4 border border-slate-300 rounded font-bold text-[11px] uppercase tracking-widest text-slate-600 hover:bg-slate-50 transition-all flex items-center justify-center gap-2"
                            >
                                <Search size={14} />
                                Audit Forensics
                            </button>
                            <div className="flex gap-2">
                                <button className="flex-1 py-2 px-3 border border-slate-200 rounded text-slate-400 hover:text-slate-600 text-[10px] font-bold uppercase tracking-wider flex items-center justify-center gap-2">
                                    <Copy size={12} /> Copy Output
                                </button>
                                <button className="p-2 border border-slate-200 rounded text-slate-400 hover:text-slate-600">
                                    <Lock size={14} />
                                </button>
                            </div>
                        </div>

                        {detectionResult && (
                            <div className={`mt-auto p-4 rounded border flex gap-3 animate-in zoom-in-95 duration-300 ${detectionResult.decision === 'WATERMARKED' ? 'bg-[#f0fdf4] border-[#86efac] text-[#065f46]' : 'bg-[#fffbeb] border-[#fde68a] text-[#92400e]'}`}>
                                <ShieldAlert size={18} className="shrink-0" />
                                <div className="text-[11px] font-medium leading-tight">
                                    {detectionResult.decision === 'WATERMARKED'
                                        ? "Watermark is confirmed. The sequence is mathematically verified as system-generated."
                                        : "Forensic confidence low. Text likely human-authored or external model output."}
                                </div>
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default WatermarkLab;
