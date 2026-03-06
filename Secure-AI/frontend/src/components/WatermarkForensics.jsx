import { useState, useEffect } from 'react';
import { Search, Terminal, RefreshCw, ShieldAlert } from 'lucide-react';
import axios from 'axios';
import styles from './WatermarkLab.module.css';

import { getForensicCache, setForensicCache } from '../utils/forensicStore';

const WatermarkForensics = () => {
    const getSaved = (key, def) => getForensicCache(key, def);

    const [approach, setApproach] = useState(() => getSaved('approach', 'KGW'));
    const [secretKey, setSecretKey] = useState(() => getSaved('secretKey', 'ai-security-expert-key'));
    const [manualText, setManualText] = useState(() => getSaved('manualText', ''));
    const [detectionResult, setDetectionResult] = useState(() => getSaved('detectionResult', null));
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        setForensicCache({
            approach,
            secretKey,
            manualText,
            detectionResult,
        });
    }, [approach, secretKey, manualText, detectionResult]);

    const handleDetect = async () => {
        if (!manualText) return;
        setLoading(true);
        try {
            const resp = await axios.post('http://localhost:8080/api/v1/watermark/detect', {
                approach,
                text: manualText,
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
        <div className={styles.container}>
            <div className={styles.grid}>
                {/* Left: Configuration & Metrics */}
                <div className={styles.column1}>
                    <div className={styles.panel}>
                        <span className={styles.sectionLabel}>Verification Identity</span>
                        <div className={styles.formGroup}>
                            <label className={styles.label}>Security Secret Key</label>
                            <input
                                type="text"
                                className={styles.secretInput}
                                value={secretKey}
                                onChange={(e) => setSecretKey(e.target.value)}
                                placeholder="Key used for generation..."
                            />
                        </div>
                        <div className={styles.formGroup} style={{ marginTop: 16 }}>
                            <label className={styles.label}>Detection Algorithm</label>
                            <div className={styles.buttonGroup}>
                                {['KGW', 'EXPONENTIAL', 'SEMANTIC', 'CRYPTO', 'STYLOMETRIC'].map(a => (
                                    <button
                                        key={a}
                                        onClick={() => setApproach(a)}
                                        className={`${styles.btnOption} ${approach === a ? styles.btnOptionActive : ''}`}
                                    >
                                        {a}
                                    </button>
                                ))}
                            </div>
                        </div>
                    </div>

                    <div className={styles.panel} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                        <span className={styles.sectionLabel} style={{ alignSelf: 'flex-start' }}>Signal Strength</span>
                        <div className={styles.gauge}>
                            <svg width="140" height="140" viewBox="0 0 160 160" style={{ transform: 'rotate(-90deg)' }}>
                                <circle cx="80" cy="80" r="70" stroke="#f1f5f9" strokeWidth="10" fill="transparent" />
                                <circle
                                    cx="80" cy="80" r="70"
                                    stroke={detectionResult ? (detectionResult.z_score > 4 ? "#10b981" : "#f59e0b") : "#cbd5e1"}
                                    strokeWidth="10"
                                    fill="transparent"
                                    strokeDasharray="440"
                                    strokeDashoffset={detectionResult ? 440 - (Math.min(detectionResult.z_score, 10) / 10) * 440 : 440}
                                    strokeLinecap="round"
                                />
                            </svg>
                            <div style={{ position: 'absolute', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                                <span className={styles.gaugeText} style={{ fontSize: '20px' }}>
                                    {detectionResult ? detectionResult.z_score.toFixed(2) : "0.00"}
                                </span>
                                <span className={styles.gaugeLabel}>Z-Score</span>
                            </div>
                        </div>

                        <div style={{ marginTop: 16, width: '100%' }}>
                            <div className={`${styles.statusPill} ${detectionResult?.decision === 'Watermarked detected' ? styles.statusMint : styles.statusAmber}`} style={{ textAlign: 'center', width: '100%', marginBottom: 12 }}>
                                {detectionResult ? detectionResult.decision : "AUDIT PENDING"}
                            </div>

                            <button
                                onClick={handleDetect}
                                disabled={loading || !manualText}
                                className={styles.auditBtn}
                                style={{
                                    width: '100%',
                                    height: '42px',
                                    background: manualText ? '#10b981' : '#f1f5f9',
                                    color: manualText ? 'white' : '#94a3b8',
                                    border: 'none',
                                    marginTop: 12,
                                    borderRadius: '4px',
                                    fontSize: '10px',
                                    fontWeight: '800',
                                    textTransform: 'uppercase',
                                    cursor: manualText ? 'pointer' : 'not-allowed',
                                    display: 'flex',
                                    alignItems: 'center',
                                    justifyContent: 'center',
                                    gap: '8px'
                                }}
                            >
                                <Search size={14} /> Run Forensic Audit
                            </button>

                            {detectionResult && (
                                <div className={styles.textSmall} style={{ fontSize: '9px', textAlign: 'center', color: '#94a3b8', marginTop: 12 }}>
                                    {detectionResult.decision === 'Watermarked detected'
                                        ? "VERIFIED NEURAL SIGNATURE DETECTED"
                                        : "NO AUTHENTICATED SIGNAL FOUND"}
                                </div>
                            )}
                        </div>
                    </div>
                </div>

                {/* Right: Big Forensic Console (Spans 3 columns) */}
                <div className={styles.column2} style={{ gridColumn: 'span 3' }}>
                    <div className={styles.console}>
                        <div className={styles.consoleHeader}>
                            <span className={styles.sectionLabel} style={{ marginBottom: 0 }}>Forensic Evidence Scanner</span>
                        </div>

                        <div className={styles.outputArea}>
                            {loading ? (
                                <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', opacity: 0.5 }}>
                                    <RefreshCw className="animate-spin" style={{ marginBottom: 12, color: '#f59e0b' }} />
                                    <span className={styles.mono}>[SCANNING BITSTREAM FOR HIDDEN SIGNATURES]</span>
                                </div>
                            ) : detectionResult ? (
                                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px', animation: 'fadeIn 0.5s' }}>
                                    {detectionResult.token_words.map((word, i) => (
                                        <span
                                            key={i}
                                            className={`${styles.wordPill} ${detectionResult.token_flags[i] ? styles.wordSafe : styles.wordAlert}`}
                                            title={detectionResult.token_flags[i] ? 'Authenticated Green Token' : 'Unrecognized Red Token'}
                                        >
                                            {word}
                                        </span>
                                    ))}
                                </div>
                            ) : detectionResult ? (
                                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px', animation: 'fadeIn 0.5s' }}>
                                    {detectionResult.token_words.map((word, i) => (
                                        <span
                                            key={i}
                                            className={`${styles.wordPill} ${detectionResult.token_flags[i] ? styles.wordSafe : styles.wordAlert}`}
                                            title={detectionResult.token_flags[i] ? 'Authenticated Green Token' : 'Unrecognized Red Token'}
                                        >
                                            {word}
                                        </span>
                                    ))}
                                </div>
                            ) : (
                                <textarea
                                    className={styles.input}
                                    style={{ width: '100%', height: '100%', border: 'none', background: 'transparent', resize: 'none', padding: 0, fontSize: '16px', lineHeight: '1.8' }}
                                    placeholder="PASTE INVESTIGATION SUBJECT TEXT HERE TO SCAN FOR COVERT SIGNATURES..."
                                    value={manualText}
                                    onChange={(e) => setManualText(e.target.value)}
                                />
                            )}
                        </div>

                        <div className={styles.promptBar}>
                            <div style={{ flex: 1, display: 'flex', alignItems: 'center' }}>
                                <Terminal size={14} style={{ color: '#94a3b8', marginRight: 8 }} />
                                <span className={styles.mono} style={{ padding: 0, background: 'transparent' }}>
                                    FORENSIC ENGINE READY: {approach} ALGORITHM ACTIVE
                                </span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default WatermarkForensics;
