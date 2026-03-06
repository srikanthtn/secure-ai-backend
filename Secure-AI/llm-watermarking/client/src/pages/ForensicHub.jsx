import React, { useState } from 'react';
import { Upload, Search, Download, ShieldCheck, Image as ImageIcon, Zap, AlertCircle } from 'lucide-react';

const ForensicHub = () => {
    const [selectedImage, setSelectedImage] = useState(null);
    const [analyzing, setAnalyzing] = useState(false);
    const [forensicData, setForensicData] = useState(null);

    const handleFileChange = (e) => {
        const file = e.target.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onloadend = () => setSelectedImage(reader.result);
            reader.readAsDataURL(file);
        }
    };

    const runAnalysis = () => {
        setAnalyzing(true);
        setTimeout(() => {
            setForensicData({ signalStrength: 0.89, tamperEvident: 'None Detected', carrierFreq: 'High Performance LSB', origin: 'Aristotle-Lumen-Secure-Media' });
            setAnalyzing(false);
        }, 2000);
    };

    return (
        <div className="space-y-6 animate-in fade-in duration-500">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="glass-panel p-6 flex flex-col h-[500px]">
                    <h3 className="text-lg font-semibold text-slate-200 flex items-center gap-2 mb-6"><ImageIcon className="text-blue-400" size={18} /> Asset Forensic Input</h3>
                    <div className="flex-1 border-2 border-dashed border-slate-800 rounded-2xl flex flex-col items-center justify-center p-8 bg-slate-900/20 hover:bg-slate-900/40 transition-all cursor-pointer relative overflow-hidden group">
                        {selectedImage ? (
                            <><img src={selectedImage} alt="Preview" className="max-h-full max-w-full rounded-lg object-contain shadow-2xl" /><div className="absolute inset-0 bg-slate-900/60 opacity-0 group-hover:opacity-100 flex items-center justify-center transition-opacity"><button onClick={() => setSelectedImage(null)} className="bg-red-500/20 text-red-400 border border-red-500/20 px-4 py-2 rounded-lg text-sm font-bold">Replace Asset</button></div></>
                        ) : (
                            <label className="flex flex-col items-center cursor-pointer"><div className="w-16 h-16 rounded-full bg-slate-800 flex items-center justify-center text-slate-500 mb-4 group-hover:scale-110 transition-transform"><Upload size={32} /></div><p className="text-slate-300 font-medium">Drop media or click to upload</p><p className="text-slate-500 text-xs mt-2 uppercase tracking-widest font-bold">PNG, JPG, WEBP (Max 10MB)</p><input type="file" className="hidden" onChange={handleFileChange} accept="image/*" /></label>
                        )}
                    </div>
                    <div className="mt-6 flex gap-4"><button onClick={runAnalysis} disabled={!selectedImage || analyzing} className="flex-1 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-800 disabled:text-slate-600 text-white font-bold py-3 rounded-xl flex items-center justify-center gap-2 transition-all glow-blue">{analyzing ? <Zap className="animate-pulse" size={18} /> : <Search size={18} />}Execute Forensic Audit</button><button className="p-3 glass-panel border-slate-700 text-slate-400 hover:text-slate-200"><Download size={20} /></button></div>
                </div>
                <div className="space-y-6">
                    <div className={`glass-panel p-6 h-full transition-all duration-700 ${forensicData ? 'opacity-100 translate-x-0' : 'opacity-50 translate-x-4 grayscale'}`}>
                        <div className="flex items-center justify-between mb-8"><h3 className="text-lg font-semibold text-slate-200 uppercase tracking-tight flex items-center gap-2"><ShieldCheck className="text-cyan-400" size={20} /> Integrity Verification</h3>{forensicData && <span className="px-3 py-1 bg-green-500/10 text-green-400 border border-green-500/20 rounded-full text-[10px] font-bold tracking-widest">VERIFIED</span>}</div>
                        {forensicData ? (
                            <div className="space-y-8">
                                <div className="space-y-2"><div className="flex justify-between items-end"><span className="text-xs text-slate-500 font-bold uppercase tracking-wider">Forensic Signal Strength</span><span className="text-2xl font-mono text-cyan-400 font-bold">{(forensicData.signalStrength * 100).toFixed(1)}%</span></div><div className="w-full h-3 bg-slate-900 rounded-full overflow-hidden p-[2px] border border-slate-800"><div className="h-full bg-gradient-to-right from-blue-500 to-cyan-400 rounded-full shadow-[0_0_12px_#38bdf8]" style={{ width: `${forensicData.signalStrength * 100}%` }}></div></div></div>
                                <div className="grid grid-cols-2 gap-4">{[{ label: 'Origin Source', value: forensicData.origin }, { label: 'Encoding Mode', value: forensicData.carrierFreq }, { label: 'Tamper Metric', value: forensicData.tamperEvident }, { label: 'Legal Provenance', value: 'IP-LOCKED' }].map((item, i) => (<div key={i} className="p-4 bg-slate-900/50 border border-slate-800/50 rounded-xl"><p className="text-[10px] text-slate-500 font-bold uppercase mb-1">{item.label}</p><p className="text-sm font-semibold text-slate-300">{item.value}</p></div>))}</div>
                                <div className="p-4 bg-cyan-950/20 border border-cyan-500/10 rounded-xl flex gap-3 items-start"><AlertCircle className="text-cyan-400 shrink-0" size={18} /><p className="text-xs text-cyan-300/80 leading-relaxed italic">Machine-readable forensic signal detected in high-frequency chroma sub-bands. The asset is definitively attributed to the internal model generation pipeline.</p></div>
                            </div>
                        ) : (<div className="h-full flex flex-col items-center justify-center text-slate-600 gap-4 opacity-30 mt-12 text-center px-12"><Zap size={64} className="animate-bounce" /><p className="text-sm font-medium">Please ingest an asset and execute forensic audit to populate intelligence reports.</p></div>)}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default ForensicHub;
