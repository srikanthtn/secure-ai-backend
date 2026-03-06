import { useState, useEffect } from 'react';
import {
    Play, Search, Terminal, RefreshCw, ShieldAlert,
    Copy, Check, FlaskConical, Zap
} from 'lucide-react';
import axios from 'axios';
import styles from './WatermarkLab.module.css';

// ─── Algorithm Registry ────────────────────────────────────────────────────────
const ALGO_META = [
    {
        id: 'KGW',
        label: 'KGW',
        type: 'LOGIT',
        color: 'var(--primary)',
        desc: 'Kirchenbauer et al. SHA-256 keyed green-list. Deterministic 50% vocab partition conditioned on previous token + secret.',
    },
    {
        id: 'EXPONENTIAL',
        label: 'EXPONENTIAL',
        type: 'LOGIT',
        color: '#6366f1',
        desc: 'Distortion-free Gumbel-Max trick (Aaronson). Secret-seeded noise shifts all logits; marginal distribution is identical to unwatermarked model.',
    },
    {
        id: 'SEMANTIC',
        label: 'SEMANTIC',
        type: 'LOGIT',
        color: '#0ea5e9',
        desc: 'Key-less multiplicative hash green-list. Fast token-ID-seeded partitioning with zero secret overhead.',
    },
    {
        id: 'CRYPTO',
        label: 'CRYPTO',
        type: 'LOGIT',
        color: '#f59e0b',
        desc: 'HMAC-SHA256 keyed green-list. Cryptographically hardened — partition is indistinguishable without the secret key.',
    },
    {
        id: 'ADAPTIVE_KGW',
        label: 'ADAPTIVE KGW',
        type: 'LOGIT',
        color: '#10b981',
        desc: 'Entropy-aware adaptive delta KGW. Amplifies watermark signal at high-entropy (uncertain) positions, reducing quality degradation.',
    },
    {
        id: 'ENSEMBLE',
        label: 'ENSEMBLE',
        type: 'LOGIT',
        color: '#ec4899',
        desc: 'Dual-layer KGW + CRYPTO stack. Statistical KGW layer is key-agnostic; CRYPTO adds cryptographic attribution on top.',
    },
    {
        id: 'STYLOMETRIC',
        label: 'STYLOMETRIC',
        type: 'POST-HOC',
        color: '#f87171',
        desc: 'Post-hoc sentence-structure rewriter. HMAC-seeded rules enforce short/long/comma patterns without any logit modification.',
    },
];

const algoMap = Object.fromEntries(ALGO_META.map(a => [a.id, a]));

// Module-level cache to persist state between tab switches
let forensicCache = {};

const WatermarkLab = () => {
    const getSaved = (key, def) => {
        return forensicCache[key] !== undefined ? forensicCache[key] : def;
    };

    // ── Shared state ───────────────────────────────────────────────────────────
    const [pageMode, setPageMode] = useState(() => getSaved('pageMode', 'generate'));
    const [approach, setApproach] = useState(() => getSaved('approach', 'KGW'));
    const [secretKey, setSecretKey] = useState(() => getSaved('secretKey', 'ai-security-expert-key'));

    // ── Generate page state ────────────────────────────────────────────────────
    const [startingText, setStartingText] = useState(() => getSaved('startingText', 'SecureAI Analysis'));
    const [generateLen, setGenerateLen] = useState(() => getSaved('generateLen', 150));
    const [generatedResult, setGeneratedResult] = useState(() => getSaved('generatedResult', null));
    const [activeTab, setActiveTab] = useState(() => getSaved('activeTab', 'ai'));
    const [manualText, setManualText] = useState(() => getSaved('manualText', ''));
    const [detectionResult, setDetectionResult] = useState(() => getSaved('detectionResult', null));
    const [loading, setLoading] = useState(false);
    const [copySuccess, setCopySuccess] = useState(false);

    // ── Forensics page state ───────────────────────────────────────────────────
    const [forensicText, setForensicText] = useState(() => getSaved('forensicText', ''));
    const [forensicResult, setForensicResult] = useState(() => getSaved('forensicResult', null));
    const [forensicLoading, setForensicLoading] = useState(false);

    useEffect(() => {
        forensicCache = {
            pageMode, approach, secretKey,
            startingText, generateLen, generatedResult,
            activeTab, manualText, detectionResult,
            forensicText, forensicResult,
        };
    }, [pageMode, approach, secretKey, startingText, generateLen, generatedResult,
        activeTab, manualText, detectionResult, forensicText, forensicResult]);

    // ── Handlers ───────────────────────────────────────────────────────────────
    const [generateError, setGenerateError] = useState(null);

    const handleGenerate = async () => {
        setLoading(true);
        setGeneratedResult(null);
        setDetectionResult(null);
        setGenerateError(null);
        try {
            const resp = await axios.post('http://localhost:8084/api/v1/watermark/generate', {
                approach, starting: startingText, secret: secretKey, length: generateLen
            }, {
                timeout: 900_000,  // 15-minute timeout — inference can be slow
            });
            const data = resp.data;
            console.log('[WatermarkLab] generate response:', data);

            // Normalise: Go handler sends `text`, but guard against `generated_text` too
            if (data) {
                const normalised = {
                    ...data,
                    text: data.text || data.generated_text || '',
                };
                setGeneratedResult(normalised);
            } else {
                setGenerateError('Server returned an empty response.');
            }
        } catch (err) {
            console.error('[WatermarkLab] generate error:', err);
            setGenerateError(
                err.code === 'ECONNABORTED'
                    ? 'Request timed out (>15 min). The inference server may be overloaded.'
                    : err.response?.data?.error || err.message || 'Generation failed.'
            );
        } finally {
            setLoading(false);
        }
    };


    const handleDetect = async () => {
        const textToDetect = activeTab === 'ai' ? generatedResult?.text : manualText;
        if (!textToDetect) return;
        setLoading(true);
        try {
            const resp = await axios.post('http://localhost:8084/api/v1/watermark/detect', {
                approach, text: textToDetect, secret: secretKey
            });
            setDetectionResult(resp.data);
        } catch (err) {
            console.error(err);
        }
        setLoading(false);
    };

    const handleForensicDetect = async () => {
        if (!forensicText.trim()) return;
        setForensicLoading(true);
        setForensicResult(null);
        try {
            const resp = await axios.post('http://localhost:8084/api/v1/watermark/detect', {
                approach, text: forensicText, secret: secretKey
            });
            setForensicResult(resp.data);
        } catch (err) {
            console.error(err);
        }
        setForensicLoading(false);
    };

    const handleCopy = async () => {
        const textToCopy = generatedResult?.text || manualText || '';
        if (!textToCopy) return;
        try {
            await navigator.clipboard.writeText(textToCopy);
            setCopySuccess(true);
            setTimeout(() => setCopySuccess(false), 2000);
        } catch (err) {
            console.error('Copy failed:', err);
        }
    };

    const rotateSecret = () => {
        const chars = 'abcdefghijklmnopqrstuvwxyz0123456789';
        let s = '';
        for (let i = 0; i < 16; i++) s += chars[Math.floor(Math.random() * chars.length)];
        setSecretKey(s);
    };

    // ── Derived values ─────────────────────────────────────────────────────────
    const zScore = detectionResult?.z_score || 0;
    const fzScore = forensicResult?.z_score || 0;
    const dashArray = (Math.min(zScore, 10) / 10) * 283;
    const fDashArr = (Math.min(fzScore, 10) / 10) * 283;
    const confidence = detectionResult?.confidence ? (detectionResult.confidence * 100).toFixed(1) : null;
    const fConfidence = forensicResult?.confidence ? (forensicResult.confidence * 100).toFixed(1) : null;
    const activeAlgo = algoMap[approach] || algoMap['KGW'];
    const hasGenerateText = !!(generatedResult?.text || (activeTab === 'manual' && manualText));

    // ── Shared left sidebar ────────────────────────────────────────────────────
    const LeftSidebar = () => (
        <div className={styles.leftSidebar}>
            <div className={`premium-card ${styles.card}`}>
                <div className={styles.logicHeader}>
                    <span className={styles.panelLabel}>FORENSIC LOGIC</span>
                    <span className={styles.badge} style={{
                        background: `${activeAlgo.color}18`,
                        color: activeAlgo.color,
                        borderColor: `${activeAlgo.color}40`
                    }}>
                        {activeAlgo.type}
                    </span>
                </div>
                <div className={styles.algoName} style={{ color: activeAlgo.color }}>
                    {activeAlgo.label}
                </div>
                <div className={styles.logicText}>{activeAlgo.desc}</div>
                <div className={styles.keyLabel}>SECURITY SECRET KEY</div>
                <div style={{ display: 'flex', gap: '8px' }}>
                    <input
                        type="text"
                        className={styles.keyValue}
                        style={{ flex: 1 }}
                        value={secretKey}
                        onChange={e => setSecretKey(e.target.value)}
                    />
                    <button className="btn-cyber" style={{ padding: '8px' }} onClick={rotateSecret}>
                        <RefreshCw size={14} />
                    </button>
                </div>
            </div>

            <div className={`premium-card ${styles.card}`}>
                <span className={styles.panelLabel}>PARAMETERS</span>
                <div className={styles.paramGroup}>
                    <div className={styles.paramLabel}>WATERMARKING APPROACH</div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px' }}>
                        {ALGO_META.map(a => (
                            <button
                                key={a.id}
                                onClick={() => setApproach(a.id)}
                                className={`${styles.paramRow} ${approach === a.id ? styles.paramActive : ''}`}
                                style={approach === a.id ? { borderColor: a.color, color: a.color } : {}}
                                title={a.desc}
                            >
                                <span className={styles.algoBadge}
                                    style={{ background: `${a.color}22`, color: a.color }}>
                                    {a.type === 'POST-HOC' ? 'TEXT' : 'LOGIT'}
                                </span>
                                <span className={styles.algoLabel}>{a.label}</span>
                            </button>
                        ))}
                    </div>
                    {pageMode === 'generate' && (
                        <div className={styles.sliderContainer}>
                            <div className={styles.paramLabel}>TOKEN LENGTH: {generateLen}</div>
                            <input
                                type="range" min="150" max="500" step="10"
                                value={generateLen}
                                onChange={e => setGenerateLen(parseInt(e.target.value))}
                                className={styles.slider}
                            />
                        </div>
                    )}
                </div>
            </div>
        </div>
    );

    // ── Shared gauge ───────────────────────────────────────────────────────────
    const Gauge = ({ z, conf, result, da }) => (
        <div className={`premium-card ${styles.gaugeCard}`}>
            <span className={styles.panelLabel}>
                {pageMode === 'generate' ? 'FORENSIC SIGNIFICANCE' : 'DETECTION RESULT'}
            </span>
            <div className={styles.gaugeContainer}>
                <svg className={styles.gauge} viewBox="0 0 100 100">
                    <circle className={styles.gaugeBg} cx="50" cy="50" r="45" />
                    <circle
                        className={styles.gaugeFill}
                        cx="50" cy="50" r="45"
                        style={{ strokeDasharray: `${da}, 283` }}
                        stroke={z > 4 ? 'var(--success)' : 'var(--primary)'}
                    />
                </svg>
                <div className={styles.gaugeValue}>
                    <div className={styles.score} style={z > 4 ? { color: 'var(--success)' } : {}}>
                        {z.toFixed(2)}
                    </div>
                    <div className={styles.unit}>Z-SCORE</div>
                </div>
            </div>
            {conf && (
                <div style={{ fontSize: '11px', fontWeight: 800, color: 'var(--text-muted)', marginBottom: 12 }}>
                    <span style={{ color: z > 4 ? 'var(--success)' : 'var(--primary)', fontSize: '18px', fontWeight: 900 }}>
                        {conf}%
                    </span>{' '}CONFIDENCE
                </div>
            )}
            <div className={styles.statusPill}
                data-active={!!result}
                style={result ? {
                    background: result.decision === 'WATERMARKED' ? 'rgba(16,185,129,0.1)' : 'rgba(245,158,11,0.1)',
                    color: result.decision === 'WATERMARKED' ? 'var(--success)' : 'var(--warning)',
                    borderColor: result.decision === 'WATERMARKED' ? 'rgba(16,185,129,0.3)' : 'rgba(245,158,11,0.3)',
                } : {}}>
                {result ? result.decision : 'WAITING AUDIT'}
            </div>
        </div>
    );

    // ── Token visualization ────────────────────────────────────────────────────
    const TokenView = ({ result }) => (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', alignContent: 'flex-start' }}>
            {result.token_words.map((word, i) => (
                <span key={i} style={{
                    padding: '4px 10px',
                    background: result.token_flags[i] ? 'rgba(16,185,129,0.1)' : 'rgba(239,68,68,0.1)',
                    color: result.token_flags[i] ? 'var(--success)' : 'var(--danger)',
                    borderRadius: '6px', fontSize: '13px',
                    border: `1px solid ${result.token_flags[i] ? 'rgba(16,185,129,0.2)' : 'rgba(239,68,68,0.2)'}`,
                    fontFamily: 'var(--font-mono)',
                }} title={result.token_flags[i] ? '🟢 Green (Watermarked Token)' : '🔴 Red (Unmarked Token)'}>
                    {word}
                </span>
            ))}
            <div style={{ width: '100%', marginTop: 12, display: 'flex', gap: 16, fontSize: 11, fontWeight: 800, color: 'var(--text-muted)' }}>
                <span>🟢 GREEN: {result.token_flags.filter(Boolean).length} tokens</span>
                <span>🔴 RED: {result.token_flags.filter(f => !f).length} tokens</span>
                <span>RATIO: {((result.token_flags.filter(Boolean).length / result.token_flags.length) * 100).toFixed(1)}%</span>
            </div>
        </div>
    );

    return (
        <div className={styles.pageWrapper}>

            {/* ── Page-level Mode Toggle ───────────────────────────────────── */}
            <div className={styles.pageToggleBar}>
                <button
                    className={`${styles.pageTab} ${pageMode === 'generate' ? styles.pageTabActive : ''}`}
                    onClick={() => setPageMode('generate')}
                >
                    <Zap size={14} />
                    WATERMARK LAB
                </button>
                <button
                    className={`${styles.pageTab} ${pageMode === 'forensics' ? styles.pageTabActive : ''}`}
                    onClick={() => setPageMode('forensics')}
                >
                    <FlaskConical size={14} />
                    FORENSICS
                </button>
            </div>

            {/* ================================================================
                PAGE 1:  WATERMARK LAB  (Generate + Detect)
            ================================================================ */}
            {pageMode === 'generate' && (
                <div className={styles.container}>
                    <LeftSidebar />

                    {/* Center: Main Console */}
                    <div className={styles.mainConsole}>
                        <div className={styles.consoleHeader}>
                            <span className={styles.panelLabel}>INFERENCE ENVIRONMENT</span>
                            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                                {/* Copy Button */}
                                {hasGenerateText && (
                                    <button
                                        className={styles.copyBtn}
                                        onClick={handleCopy}
                                        title="Copy generated text"
                                    >
                                        {copySuccess
                                            ? <><Check size={12} style={{ color: 'var(--success)' }} /><span>COPIED</span></>
                                            : <><Copy size={12} /><span>COPY</span></>
                                        }
                                    </button>
                                )}
                                <div className={styles.tabGroup}>
                                    <button
                                        className={`${styles.tab} ${activeTab === 'ai' ? styles.activeTab : ''}`}
                                        onClick={() => setActiveTab('ai')}
                                    >
                                        AI GENERATED
                                    </button>
                                    <button
                                        className={`${styles.tab} ${activeTab === 'manual' ? styles.activeTab : ''}`}
                                        onClick={() => setActiveTab('manual')}
                                    >
                                        MANUAL INPUT
                                    </button>
                                </div>
                            </div>
                        </div>

                        <div className={styles.screenArea}>
                            {loading ? (
                                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: 16 }}>
                                    <RefreshCw className={styles.spinner} size={32} />
                                    <span style={{ color: 'var(--primary)', fontWeight: 800 }}>[SYNCHRONIZING NEURAL STREAM]</span>
                                </div>
                            ) : generateError ? (
                                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: 16, padding: 24 }}>
                                    <span style={{ color: 'var(--danger)', fontSize: 13, fontWeight: 800, fontFamily: 'var(--font-mono)', textAlign: 'center' }}>⚠ GENERATION FAILED</span>
                                    <span style={{ color: 'var(--text-muted)', fontSize: 12, fontFamily: 'var(--font-mono)', textAlign: 'center', maxWidth: 400 }}>{generateError}</span>
                                </div>
                            ) : detectionResult ? (
                                <TokenView result={detectionResult} />
                            ) : activeTab === 'manual' ? (
                                <textarea
                                    style={{ width: '100%', height: '100%', background: 'transparent', border: 'none', color: '#1e293b', fontFamily: 'var(--font-mono)', outline: 'none', resize: 'none', fontSize: 14, lineHeight: 1.8 }}
                                    placeholder="PASTE TEXT FOR FORENSIC VALIDATION..."
                                    value={manualText}
                                    onChange={e => setManualText(e.target.value)}
                                />
                            ) : generatedResult ? (
                                <div className={styles.output} style={{ animation: 'fadeIn 0.4s' }}>{generatedResult.text}</div>
                            ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', opacity: 0.25 }}>
                                    <Terminal size={64} color="#64748b" />
                                    <span style={{ marginTop: 16, color: '#64748b', fontWeight: 800, fontFamily: 'var(--font-mono)', fontSize: 13 }}>[READY FOR COMMAND]</span>
                                </div>
                            )}
                        </div>

                        <div className={styles.inputArea}>
                            <input
                                className={styles.commandInput}
                                placeholder="Neural Prompt Command..."
                                value={startingText}
                                onChange={e => setStartingText(e.target.value)}
                                onKeyDown={e => e.key === 'Enter' && handleGenerate()}
                            />
                            <button className="btn-cyber" onClick={handleGenerate} disabled={loading}>
                                <Play size={14} fill="currentColor" />
                                <span>FIRE</span>
                            </button>
                        </div>
                    </div>

                    {/* Right: Analytics */}
                    <div className={styles.rightSidebar}>
                        <Gauge z={zScore} conf={confidence} result={detectionResult} da={dashArray} />

                        <div className={`premium-card ${styles.card}`}>
                            <span className={styles.panelLabel}>SYSTEM CONTROLS</span>
                            <button
                                className="btn-cyber"
                                style={{ width: '100%', marginBottom: 16 }}
                                onClick={handleDetect}
                                disabled={loading || !hasGenerateText}
                            >
                                <Search size={16} />
                                <span>RUN FORENSICS</span>
                            </button>
                            {detectionResult && (
                                <div style={{
                                    padding: 16,
                                    background: detectionResult.decision === 'WATERMARKED' ? 'rgba(16,185,129,0.05)' : 'rgba(245,158,11,0.05)',
                                    borderRadius: 12,
                                    border: `1px solid ${detectionResult.decision === 'WATERMARKED' ? 'rgba(16,185,129,0.2)' : 'rgba(245,158,11,0.2)'}`,
                                    display: 'flex', gap: 12
                                }}>
                                    <ShieldAlert size={20} color={detectionResult.decision === 'WATERMARKED' ? 'var(--success)' : 'var(--warning)'} />
                                    <div style={{ fontSize: 12, color: 'var(--text-dim)', lineHeight: 1.5 }}>
                                        {detectionResult.decision === 'WATERMARKED'
                                            ? 'Watermark confirmed. Mathematically verified as system-generated content.'
                                            : 'No watermark detected. Likely human-authored or external stream.'}
                                    </div>
                                </div>
                            )}
                            {detectionResult && (
                                <button
                                    className={styles.clearBtn}
                                    onClick={() => setDetectionResult(null)}
                                    style={{ marginTop: 12 }}
                                >
                                    ↩ BACK TO TEXT
                                </button>
                            )}
                        </div>
                    </div>
                </div>
            )}

            {/* ================================================================
                PAGE 2:  FORENSICS  (Dedicated detection / analysis page)
            ================================================================ */}
            {pageMode === 'forensics' && (
                <div className={styles.container}>
                    <LeftSidebar />

                    {/* Center: Forensic Scanner Console */}
                    <div className={styles.mainConsole}>
                        <div className={styles.consoleHeader}>
                            <span className={styles.panelLabel}>FORENSIC EVIDENCE SCANNER</span>
                            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                                {forensicResult && (
                                    <button className={styles.copyBtn} onClick={() => setForensicResult(null)}>
                                        ↩ EDIT TEXT
                                    </button>
                                )}
                                <span style={{
                                    fontFamily: 'var(--font-mono)', fontSize: 10, fontWeight: 800,
                                    color: activeAlgo.color, padding: '4px 10px',
                                    background: `${activeAlgo.color}18`, borderRadius: 6,
                                    border: `1px solid ${activeAlgo.color}40`
                                }}>
                                    {approach} ACTIVE
                                </span>
                            </div>
                        </div>

                        <div className={styles.screenArea}>
                            {forensicLoading ? (
                                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: 16 }}>
                                    <RefreshCw className={styles.spinner} size={32} style={{ color: '#f59e0b' }} />
                                    <span style={{ color: '#f59e0b', fontWeight: 800 }}>[SCANNING BITSTREAM FOR HIDDEN SIGNATURES]</span>
                                </div>
                            ) : forensicResult ? (
                                forensicResult.token_words?.length > 0 ? (
                                    <TokenView result={forensicResult} />
                                ) : (
                                    /* Stylometric — no tokens, just a score */
                                    <div style={{ display: 'flex', flexDirection: 'column', gap: 16, color: '#1e293b' }}>
                                        <div style={{ fontSize: 14, color: '#334155', lineHeight: 2 }}>{forensicText}</div>
                                        <div style={{ borderTop: '1px solid #e2e8f0', paddingTop: 16, fontSize: 13, color: '#64748b' }}>
                                            Stylometric compliance score: <strong style={{ color: activeAlgo.color }}>{(forensicResult.confidence * 100).toFixed(1)}%</strong>
                                        </div>
                                    </div>
                                )
                            ) : (
                                <textarea
                                    style={{ width: '100%', height: '100%', background: 'transparent', border: 'none', color: '#1e293b', fontFamily: 'var(--font-mono)', fontSize: 14, lineHeight: 1.8, outline: 'none', resize: 'none' }}
                                    placeholder="PASTE THE INVESTIGATION SUBJECT TEXT HERE TO SCAN FOR COVERT WATERMARK SIGNATURES..."
                                    value={forensicText}
                                    onChange={e => setForensicText(e.target.value)}
                                />
                            )}
                        </div>

                        <div className={styles.inputArea}>
                            <div style={{ flex: 1, display: 'flex', alignItems: 'center', gap: 8 }}>
                                <Terminal size={14} style={{ color: '#64748b' }} />
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: '#64748b', fontWeight: 800 }}>
                                    {forensicText.trim()
                                        ? `${forensicText.trim().split(/\s+/).length} words · ready to scan`
                                        : 'FORENSIC ENGINE READY'}
                                </span>
                            </div>
                            <button
                                className="btn-cyber"
                                onClick={handleForensicDetect}
                                disabled={forensicLoading || !forensicText.trim()}
                            >
                                <Search size={14} />
                                <span>SCAN</span>
                            </button>
                        </div>
                    </div>

                    {/* Right: Forensic Analytics */}
                    <div className={styles.rightSidebar}>
                        <Gauge z={fzScore} conf={fConfidence} result={forensicResult} da={fDashArr} />

                        <div className={`premium-card ${styles.card}`}>
                            <span className={styles.panelLabel}>AUDIT SUMMARY</span>
                            {forensicResult ? (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                                        {[
                                            { label: 'Z-SCORE', value: forensicResult.z_score?.toFixed(4) },
                                            { label: 'CONFIDENCE', value: `${(forensicResult.confidence * 100).toFixed(1)}%` },
                                            { label: 'DECISION', value: forensicResult.decision },
                                            { label: 'GREEN HITS', value: forensicResult.token_flags ? `${forensicResult.token_flags.filter(Boolean).length} / ${forensicResult.token_flags.length}` : 'N/A' },
                                            { label: 'ALGORITHM', value: approach },
                                        ].map(({ label, value }) => (
                                            <div key={label} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '6px 10px', background: 'var(--bg-surface)', borderRadius: 8 }}>
                                                <span style={{ fontSize: 9, fontWeight: 800, fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', letterSpacing: '0.08em' }}>{label}</span>
                                                <span style={{
                                                    fontSize: 11, fontWeight: 800,
                                                    color: label === 'DECISION'
                                                        ? (value === 'WATERMARKED' ? 'var(--success)' : 'var(--warning)')
                                                        : 'var(--text-main)'
                                                }}>{value}</span>
                                            </div>
                                        ))}
                                    </div>
                                    <div style={{
                                        padding: 14,
                                        background: forensicResult.decision === 'WATERMARKED' ? 'rgba(16,185,129,0.05)' : 'rgba(245,158,11,0.05)',
                                        borderRadius: 10,
                                        border: `1px solid ${forensicResult.decision === 'WATERMARKED' ? 'rgba(16,185,129,0.2)' : 'rgba(245,158,11,0.2)'}`,
                                        display: 'flex', gap: 10
                                    }}>
                                        <ShieldAlert size={18} color={forensicResult.decision === 'WATERMARKED' ? 'var(--success)' : 'var(--warning)'} />
                                        <div style={{ fontSize: 11, color: 'var(--text-dim)', lineHeight: 1.6 }}>
                                            {forensicResult.decision === 'WATERMARKED'
                                                ? 'Neural signature confirmed. Authenticated as AI-generated content.'
                                                : 'No signature found. Text appears human-authored or was paraphrased.'}
                                        </div>
                                    </div>
                                </div>
                            ) : (
                                <div style={{ fontSize: 12, color: 'var(--text-muted)', lineHeight: 1.8, opacity: 0.7 }}>
                                    Paste text in the scanner and click SCAN to generate a full forensic audit report.
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default WatermarkLab;
