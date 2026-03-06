import React, { useState } from 'react';
import { Shield, Search, AlertTriangle, Zap, Activity, Info, Server, BarChart2 } from 'lucide-react';
import axios from 'axios';

const TheftMonitor = () => {
    const [suspectUrl, setSuspectUrl] = useState('https://api.suspect-model-x.ai/v1');
    const [apiKey, setApiKey] = useState('');
    const [probing, setProbing] = useState(false);
    const [probeResult, setProbeResult] = useState(null);

    const runTheftProbe = async () => {
        setProbing(true);
        setProbeResult(null);
        try {
            const resp = await axios.post('http://localhost:8083/api/v1/security/probe-theft', {
                suspect_api_url: suspectUrl,
                api_key: apiKey,
                model_id: "Suspect-Llama-3-Distilled",
                probe_count: 8
            });
            setProbeResult(resp.data);
        } catch (err) {
            console.error(err);
            alert('Error connecting to Forensic Engine.');
        }
        setProbing(false);
    };

    return (
        <div className="space-y-6 animate-in fade-in duration-500">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="glass-panel p-6 space-y-6">
                    <h3 className="text-lg font-semibold text-slate-200 flex items-center gap-2">
                        <Server className="text-amber-400" size={18} /> Probing Configuration
                    </h3>
                    <div className="space-y-4">
                        <div>
                            <label className="block text-xs font-medium text-slate-500 uppercase mb-2">Suspect Endpoint</label>
                            <input
                                type="text"
                                value={suspectUrl}
                                onChange={(e) => setSuspectUrl(e.target.value)}
                                className="w-full bg-slate-900/50 border border-slate-800 rounded-lg p-2 text-sm text-slate-200 focus:outline-none focus:border-amber-500/50 font-mono mb-4"
                                placeholder="https://api.openai.com/v1/chat/completions"
                            />

                            <label className="block text-xs font-medium text-slate-500 uppercase mb-2">API Key (Optional)</label>
                            <input
                                type="password"
                                value={apiKey}
                                onChange={(e) => setApiKey(e.target.value)}
                                className="w-full bg-slate-900/50 border border-slate-800 rounded-lg p-2 text-sm text-slate-200 focus:outline-none focus:border-amber-500/50 font-mono"
                                placeholder="sk-..."
                            />
                        </div>
                        <div className="p-4 bg-slate-900/50 border border-slate-800 rounded-lg">
                            <p className="text-xs text-slate-500 leading-relaxed italic">
                                Active Probing sends trap queries to the endpoint and analyzes responses for latent watermark signatures indicative of model distillation.
                            </p>
                        </div>
                    </div>
                    <button
                        onClick={runTheftProbe}
                        disabled={probing}
                        className="w-full bg-amber-600 hover:bg-amber-500 text-white font-bold py-4 rounded-xl flex items-center justify-center gap-3 transition-all glow-amber"
                    >
                        {probing ? <Zap className="animate-spin" size={20} /> : <Activity size={20} />}
                        Execute Theft Probe
                    </button>
                </div>

                <div className="lg:col-span-2 space-y-6">
                    <div className={`glass-panel p-6 h-full transition-all duration-700 ${probeResult ? 'opacity-100 translate-y-0' : 'opacity-50 translate-y-4 grayscale'}`}>
                        <div className="flex justify-between items-center mb-8">
                            <div>
                                <h3 className="text-lg font-semibold text-slate-200 uppercase tracking-tight flex items-center gap-2">
                                    <BarChart2 className="text-amber-400" size={20} /> Forensic Probing Results
                                </h3>
                                <p className="text-xs text-slate-500 uppercase tracking-widest font-bold mt-1">Cross-Model Correlation Engine</p>
                            </div>
                            {probeResult && (
                                <span className={`px-4 py-1 rounded-full text-[10px] font-bold tracking-widest border ${probeResult.theft_confirmed ? 'bg-red-500/10 text-red-400 border-red-500/20' : 'bg-green-500/10 text-green-400 border-green-500/20'}`}>
                                    {probeResult.theft_confirmed ? 'THEFT_CONFIRMED' : 'NO_SIGNAL_DETECTED'}
                                </span>
                            )}
                        </div>

                        {probeResult ? (
                            <div className="space-y-6">
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <div className="p-6 bg-slate-900/50 border border-slate-800 rounded-2xl text-center">
                                        <p className="text-xs text-slate-500 uppercase font-bold mb-2">Theft Confidence</p>
                                        <p className="text-4xl font-bold font-mono text-amber-400">{(probeResult.overall_confidence * 100).toFixed(1)}%</p>
                                    </div>
                                    <div className="p-6 bg-slate-900/50 border border-slate-800 rounded-2xl text-center">
                                        <p className="text-xs text-slate-500 uppercase font-bold mb-2">Probes Executed</p>
                                        <p className="text-4xl font-bold font-mono text-slate-200">{probeResult.detailed_probes.length}</p>
                                    </div>
                                </div>

                                <div className="space-y-3">
                                    <h4 className="text-xs font-bold text-slate-400 uppercase tracking-widest">Detaild Trace</h4>
                                    <div className="max-h-48 overflow-y-auto space-y-2 pr-2">
                                        {probeResult.detailed_probes.map((p, i) => (
                                            <div key={i} className="flex justify-between items-center p-3 bg-slate-950/50 border border-slate-800/50 rounded-lg text-xs">
                                                <span className="text-slate-500 font-mono tracking-tighter italic">{p.query}</span>
                                                <div className="flex items-center gap-4">
                                                    <span className="text-slate-400 font-mono">Z: {p.z_score.toFixed(2)}</span>
                                                    <span className={p.status === 'WATERMARK_DETECTED' ? 'text-red-400' : 'text-slate-600'}>
                                                        {p.status}
                                                    </span>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                </div>

                                <div className={`p-4 rounded-xl flex gap-3 items-start border ${probeResult.theft_confirmed ? 'bg-red-500/10 border-red-500/20 text-red-300/80' : 'bg-green-500/10 border-green-500/20 text-green-300/80'}`}>
                                    <AlertTriangle size={18} className="shrink-0" />
                                    <p className="text-xs leading-relaxed italic">{probeResult.forensic_summary}</p>
                                </div>
                            </div>
                        ) : (
                            <div className="h-64 flex flex-col items-center justify-center text-slate-600 gap-4 opacity-30 mt-12 text-center px-12">
                                <Search size={64} className="animate-pulse" />
                                <p className="text-sm font-medium">Initialize probe to investigate suspected surrogate APIs.</p>
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default TheftMonitor;
