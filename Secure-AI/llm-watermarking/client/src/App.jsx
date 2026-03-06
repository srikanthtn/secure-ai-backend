import React, { useState } from 'react';
import {
    Shield,
    Cpu,
    Activity,
    FileSearch,
    AlertTriangle,
    Settings,
    LayoutDashboard,
    FlaskConical,
    Server,
    ShieldCheck,
    RefreshCw,
    User,
    Lock,
    ChevronRight,
    RotateCcw
} from 'lucide-react';
import WatermarkLab from './pages/WatermarkLab';

function App() {
    const [activeTab, setActiveTab] = useState('lab');

    const handleReset = () => {
        if (window.confirm("Are you sure you want to reset the environment? All saved configurations and results will be lost.")) {
            // Clear all watermark-related localStorage keys
            Object.keys(localStorage).forEach(key => {
                if (key.startsWith('watermark_')) {
                    localStorage.removeItem(key);
                }
            });
            window.location.reload();
        }
    };

    const handleRefresh = () => {
        window.location.reload();
    };

    const menuItems = [
        { id: 'dashboard', icon: <LayoutDashboard size={18} />, label: 'Dashboard' },
        { id: 'lab', icon: <FlaskConical size={18} />, label: 'Inference Lab' },
        { id: 'redteam', icon: <AlertTriangle size={18} />, label: 'Red-Team Audit' },
        { id: 'forensics', icon: <FileSearch size={18} />, label: 'Forensics' },
        { id: 'vault', icon: <Lock size={18} />, label: 'Key Vault' },
        { id: 'settings', icon: <Settings size={18} />, label: 'Registry' },
    ];

    return (
        <div className="flex h-screen overflow-hidden bg-white text-slate-900 font-sans">
            {/* Sidebar */}
            <aside className="w-16 lg:w-48 border-r border-slate-200 flex flex-col items-center lg:items-stretch py-4 bg-white">
                <div className="flex items-center gap-2 px-2 lg:px-6 mb-8">
                    <div className="w-8 h-8 lg:w-10 lg:h-10 bg-coral-500 bg-[#f87171] rounded-md flex items-center justify-center text-white shadow-sm">
                        <Shield size={20} fill="currentColor" />
                    </div>
                    <div className="hidden lg:block">
                        <h1 className="text-sm font-bold tracking-tighter uppercase">Secure AI</h1>
                        <p className="text-[10px] text-coral-500 text-[#f87171] font-bold leading-none">V2.1-OMEGA</p>
                    </div>
                </div>

                <nav className="flex-1 space-y-1 px-2 lg:px-3">
                    {menuItems.map((item) => (
                        <button
                            key={item.id}
                            onClick={() => setActiveTab(item.id)}
                            className={`w-full flex items-center gap-3 px-3 py-2 rounded transition-all ${activeTab === item.id
                                ? 'bg-slate-100 text-slate-900 shadow-inner'
                                : 'text-slate-400 hover:text-slate-600 hover:bg-slate-50'
                                }`}
                        >
                            <span className={activeTab === item.id ? 'text-slate-900' : 'text-slate-400'}>
                                {item.icon}
                            </span>
                            <span className="hidden lg:block text-xs font-semibold tracking-tight">{item.label}</span>
                        </button>
                    ))}
                </nav>

                <div className="px-4 mt-auto">
                    <div className="p-3 bg-slate-50 rounded border border-slate-200 hidden lg:block">
                        <div className="flex items-center gap-2 mb-2">
                            <Activity size={12} className="text-mint-500 text-[#10b981]" />
                            <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">Status: Secure</span>
                        </div>
                        <div className="text-[10px] font-mono text-slate-500 break-all leading-tight opacity-50">
                            NODE_RTX_4090_ACTIVE
                        </div>
                    </div>
                </div>
            </aside>

            {/* Main Content Area */}
            <main className="flex-1 flex flex-col overflow-hidden bg-[#f8fafc]">
                {/* Global Header / Breadcrumbs */}
                <header className="h-14 border-b border-slate-200 bg-white flex items-center justify-between px-6">
                    <div className="flex items-center gap-3">
                        <div className="flex items-center bg-slate-100 px-3 py-1 rounded border border-slate-200 gap-2">
                            <Activity size={12} className="text-slate-400" />
                            <span className="text-[11px] font-bold uppercase tracking-wide text-slate-600">Inference Lab</span>
                        </div>
                        <ChevronRight size={14} className="text-slate-300" />
                        <span className="text-[11px] font-bold uppercase tracking-wide text-slate-400">Forensic Intelligence Lab</span>
                    </div>

                    <div className="flex items-center gap-4">
                        <div className="px-3 py-1 rounded-full border border-[#10b981] bg-[#f0fdf4] text-[#10b981] flex items-center gap-2">
                            <div className="w-1.5 h-1.5 rounded-full bg-[#10b981] animate-pulse"></div>
                            <span className="text-[10px] font-bold uppercase">API: ONLINE</span>
                        </div>
                        <div className="flex bg-white rounded border border-slate-300 overflow-hidden shadow-sm">
                            <button
                                onClick={handleRefresh}
                                className="px-3 py-1.5 hover:bg-slate-50 text-slate-600 flex items-center gap-2 text-[11px] font-bold transition-colors border-r border-slate-200"
                                title="Reload Application"
                            >
                                <RotateCcw size={14} />
                                Refresh
                            </button>
                            <button
                                onClick={handleReset}
                                className="px-3 py-1.5 hover:bg-red-50 text-red-600 flex items-center gap-2 text-[11px] font-bold transition-colors"
                                title="Clear All Data and Reset"
                            >
                                <RefreshCw size={14} />
                                Reset Environment
                            </button>
                        </div>
                    </div>
                </header>

                {/* Workplace Overlay */}
                <div className="flex-1 overflow-y-auto p-6 lg:p-10">
                    <div className="max-w-7xl mx-auto h-full">
                        {activeTab === 'lab' ? (
                            <WatermarkLab />
                        ) : (
                            <div className="h-full flex flex-col items-center justify-center space-y-4">
                                <div className="p-10 border-2 border-dashed border-slate-200 rounded-3xl flex flex-col items-center">
                                    <ShieldCheck size={64} className="text-slate-200 mb-6" />
                                    <h2 className="text-2xl font-bold text-slate-300">Section Isolated</h2>
                                    <p className="text-slate-400 max-w-xs text-center mt-2">
                                        The <span className="font-bold underline uppercase">{activeTab}</span> environment is currently under maintenance.
                                    </p>
                                </div>
                            </div>
                        )}
                    </div>
                </div>
            </main>
        </div>
    );
}

export default App;
