import React, { useState } from 'react';
import { Shield, Bug, Wind, Info, Target, Zap, BarChart3, AlertTriangle } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';

const AttackSimulator = () => {
    const [activeScenario, setActiveScenario] = useState('Paraphrasing');
    const [isRunning, setIsRunning] = useState(false);
    const scenarios = [
        { id: 'Paraphrasing', icon: <Bug size={18} />, desc: 'AI-assisted rewriting to shift token distributions.', risk: 'CRITICAL' },
        { id: 'Token Noise', icon: <Wind size={18} />, desc: 'Random injection of synonymous tokens to break Z-score.', risk: 'HIGH' },
        { id: 'Translation Hijack', icon: <Wind size={18} />, desc: 'Multi-hop translation to remove structural signatures.', risk: 'MEDIUM' },
        { id: 'Greedy Re-sampling', icon: <Target size={18} />, desc: 'Forcing low-entropy generation to mask the green-list.', risk: 'HIGH' },
    ];
    const [attackData, setAttackData] = useState([
        { name: 'KGW', robustness: 85, fill: '#38bdf8' },
        { name: 'Exponential', robustness: 92, fill: '#22d3ee' },
        { name: 'Semantic', robustness: 78, fill: '#818cf8' },
    ]);
    const runSimulation = () => {
        setIsRunning(true);
        setTimeout(() => {
            setAttackData(prev => prev.map(d => ({ ...d, robustness: Math.floor(Math.random() * (95 - 60 + 1) + 60) })));
            setIsRunning(false);
        }, 1500);
    };
    return (
        <div className="space-y-6 animate-in fade-in duration-500">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="glass-panel p-6 space-y-4">
                    <h3 className="text-lg font-semibold text-slate-200 flex items-center gap-2 mb-4"><AlertTriangle className="text-amber-400" size={18} /> Attack Vectors</h3>
                    <div className="space-y-3">{scenarios.map((s) => (<button key={s.id} onClick={() => setActiveScenario(s.id)} className={`w-full p-4 rounded-xl border text-left transition-all ${activeScenario === s.id ? 'bg-amber-500/10 border-amber-500/30' : 'bg-slate-900/50 border-slate-800'}`}><div className="flex justify-between items-center mb-1"><div className="flex items-center gap-2 text-slate-200 font-bold text-sm"><span className={activeScenario === s.id ? 'text-amber-400' : 'text-slate-500'}>{s.icon}</span>{s.id}</div><span className={`text-[9px] font-bold px-1.5 py-0.5 rounded ${s.risk === 'CRITICAL' ? 'bg-red-500/20 text-red-400' : 'bg-amber-500/20 text-amber-400'}`}>{s.risk}</span></div><p className="text-xs text-slate-500 leading-relaxed">{s.desc}</p></button>))}</div>
                    <button onClick={runSimulation} disabled={isRunning} className="w-full mt-4 bg-amber-600 hover:bg-amber-500 text-white font-bold py-4 rounded-xl flex items-center justify-center gap-3 transition-all">{isRunning ? <Zap size={20} className="animate-spin" /> : <Shield size={20} />}Initialize Stress Test</button>
                </div>
                <div className="lg:col-span-2 space-y-6">
                    <div className="glass-panel p-6"><div className="flex justify-between items-center mb-8"><div><h3 className="text-lg font-semibold text-slate-200">Robustness Benchmark: {activeScenario}</h3><p className="text-xs text-slate-500 uppercase tracking-widest font-bold mt-1">Simulated Resilience Score (%)</p></div><BarChart3 className="text-slate-700" size={24} /></div>
                        <div className="h-64"><ResponsiveContainer width="100%" height="100%"><BarChart data={attackData} layout="vertical" margin={{ left: 20 }}><CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} /><XAxis type="number" domain={[0, 100]} hide /><YAxis dataKey="name" type="category" stroke="#94a3b8" fontSize={12} width={100} /><Tooltip cursor={{ fill: 'transparent' }} contentStyle={{ backgroundColor: '#1e293b', border: '1px solid #334155' }} /><Bar dataKey="robustness" radius={[0, 4, 4, 0]} barSize={32}>{attackData.map((entry, index) => (<Cell key={`cell-${index}`} fill={entry.fill} />))}</Bar></BarChart></ResponsiveContainer></div>
                        <div className="mt-8 grid grid-cols-1 md:grid-cols-2 gap-4"><div className="p-4 bg-slate-900/50 border border-slate-800 rounded-xl flex gap-3"><div className="p-2 bg-blue-500/10 rounded-lg shrink-0"><Zap className="text-blue-400" size={18} /></div><div><p className="text-[10px] text-slate-500 font-bold uppercase mb-1">Best Performer</p><p className="text-sm font-bold text-slate-200">Exponential Watermark</p></div></div><div className="p-4 bg-slate-900/50 border border-slate-800 rounded-xl flex gap-3"><div className="p-2 bg-red-500/10 rounded-lg shrink-0"><AlertTriangle className="text-red-400" size={18} /></div><div><p className="text-[10px] text-slate-500 font-bold uppercase mb-1">Vulnerability Type</p><p className="text-sm font-bold text-slate-200">Semantic Drift</p></div></div></div>
                    </div>
                    <div className="glass-panel p-6 border-t-4 border-t-amber-500/50"><h4 className="text-slate-200 font-bold mb-3 flex items-center gap-2"><Info size={18} className="text-amber-400" /> Security Recommendation</h4><p className="text-sm text-slate-400 leading-relaxed">Under {activeScenario} pressure, the KGW algorithm exhibits a sensitivity drop of approx 12%. <span className="text-amber-400 font-medium"> Recommendation:</span> Increase Logit Bias to 4.5 or switch to Exponential watermarking for this specific model context.</p></div>
                </div>
            </div>
        </div>
    );
};

export default AttackSimulator;
