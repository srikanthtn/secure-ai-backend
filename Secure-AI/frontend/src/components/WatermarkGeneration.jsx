import { useState, useEffect } from 'react';
import { Play, Terminal, RefreshCw } from 'lucide-react';
import axios from 'axios';
import styles from './WatermarkLab.module.css';

import { getForensicCache, setForensicCache } from '../utils/forensicStore';

const WatermarkGeneration = () => {
    const getSaved = (key, def) => getForensicCache(key, def);

    const [approach, setApproach] = useState(() => getSaved('approach', 'KGW'));
    const [startingText, setStartingText] = useState(() => getSaved('startingText', 'SecureAI Analysis'));
    const [secretKey, setSecretKey] = useState(() => getSaved('secretKey', 'ai-security-expert-key'));
    const [generateLen, setGenerateLen] = useState(() => getSaved('generateLen', 150));

    const [generatedResult, setGeneratedResult] = useState(() => getSaved('generatedResult', null));
    const [streamingText, setStreamingText] = useState('');
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        setForensicCache({
            approach,
            startingText,
            secretKey,
            generateLen,
            generatedResult,
        });
    }, [approach, startingText, secretKey, generateLen, generatedResult]);

    const handleGenerate = async () => {
        setLoading(true);
        setGeneratedResult(null);
        setStreamingText('');
        try {
            const resp = await axios.post('http://localhost:8080/api/v1/watermark/generate', {
                approach,
                starting: startingText,
                secret: secretKey,
                length: generateLen
            });
            const data = resp.data;
            setGeneratedResult(data);
            console.log("[WatermarkGen] data:", data);

            if (data.token_words && data.token_words.length > 0) {
                let currentText = '';
                for (let i = 0; i < data.token_words.length; i++) {
                    currentText += data.token_words[i];
                    setStreamingText(currentText);
                    const delay = Math.max(10, Math.min(60, data.token_words[i].length * 10));
                    await new Promise(r => setTimeout(r, delay));
                }
                setStreamingText(data.text);
            } else if (data.text) {
                setStreamingText(data.text);
            }
        } catch (err) {
            console.error(err);
        }
        setLoading(false);
    };

    const rotateSecret = () => {
        const chars = 'abcdefghijklmnopqrstuvwxyz0123456789';
        let newSecret = '';
        for (let i = 0; i < 16; i++) {
            newSecret += chars.charAt(Math.floor(Math.random() * chars.length));
        }
        setSecretKey(newSecret);
    };

    return (
        <div className={styles.container}>
            <div className={styles.grid}>
                {/* Left: Configuration */}
                <div className={styles.column1}>
                    <div className={styles.panel}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                            <span className={styles.sectionLabel}>Inference Settings</span>
                        </div>
                        <div className={styles.textSmall}>

                        </div>
                        <div style={{ marginTop: 12 }}>
                            <label className={styles.label}>Security Secret Key</label>
                            <div style={{ position: 'relative' }}>
                                <input
                                    type="text"
                                    className={styles.secretInput}
                                    value={secretKey}
                                    onChange={(e) => setSecretKey(e.target.value)}
                                    placeholder="Enter secret key..."
                                />
                                <button
                                    type="button"
                                    onClick={rotateSecret}
                                    className={styles.rotateBtnInside}
                                    title="Rotate Secret Key"
                                >
                                    <RefreshCw size={10} />
                                </button>
                            </div>
                        </div>
                    </div>

                    <div className={styles.panel} style={{ flex: 1 }}>
                        <span className={styles.sectionLabel}>Hyperparameters</span>
                        <div className={styles.formGroup}>
                            <label className={styles.label}>Watermarking Approach</label>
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
                        <div className={styles.formGroup} style={{ marginTop: 16 }}>
                            <label className={styles.label}>Model: ARISTOTLE-V4-1.1B</label>
                            <div className={`${styles.statusPill} ${styles.statusMint}`} style={{ textAlign: 'center', width: '100%' }}>
                                NEURAL ENGINE READY
                            </div>
                        </div>
                        <div className={styles.formGroup}>
                            <label className={styles.label}>Token Length: {generateLen}</label>
                            <input
                                type="range"
                                min="150"
                                max="500"
                                step="10"
                                value={generateLen}
                                onChange={(e) => setGenerateLen(parseInt(e.target.value))}
                                className={styles.slider}
                            />
                        </div>
                    </div>
                </div>

                {/* Right: Output Console (Spans 3 columns since Forensics is removed) */}
                <div className={styles.column2} style={{ gridColumn: 'span 3' }}>
                    <div className={styles.console}>
                        <div className={styles.consoleHeader}>
                            <span className={styles.sectionLabel} style={{ marginBottom: 0 }}>Synthetic Inference Stream</span>
                        </div>

                        <div className={styles.outputArea}>
                            {loading && streamingText.length === 0 ? (
                                <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', opacity: 0.5 }}>
                                    <RefreshCw className="animate-spin" style={{ marginBottom: 12, color: '#f87171' }} />
                                    <span className={styles.mono}>[INITIALIZING SECURE KV-CACHE]</span>
                                </div>
                            ) : streamingText.length > 0 ? (
                                <div style={{ fontSize: '18px', whiteSpace: 'pre-wrap', wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                                    {streamingText}
                                </div>
                            ) : generatedResult ? (
                                <div style={{ fontSize: '18px', whiteSpace: 'pre-wrap', wordBreak: 'break-word', overflowWrap: 'anywhere' }}>{generatedResult.text}</div>
                            ) : (
                                <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', opacity: 0.2 }}>
                                    <Terminal size={48} />
                                    <p className={styles.mono} style={{ marginTop: 12 }}>[WAITING FOR PROMPT INPUT]</p>
                                </div>
                            )}
                        </div>

                        <div className={styles.promptBar}>
                            <input
                                type="text"
                                className={styles.input}
                                value={startingText}
                                onChange={(e) => setStartingText(e.target.value)}
                                placeholder="Enter system prompt for watermarked generation..."
                            />
                            <button
                                onClick={handleGenerate}
                                disabled={loading}
                                className={styles.executeBtn}
                            >
                                <Play size={14} fill="currentColor" />
                                Generate
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default WatermarkGeneration;
