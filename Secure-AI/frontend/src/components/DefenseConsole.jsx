import { useState, useRef, useEffect } from 'react'
import { Shield, Send, RefreshCw, AlertTriangle } from 'lucide-react'
import styles from './DefenseConsole.module.css'

const SECURITY_SERVICE = 'http://localhost:8091'

const LAYER_META = {
   0: {
      label: 'LAYER 0',
      name: 'Lakera Guard',
      desc: 'Cloud AI · Prompt injection & jailbreak pre-screen',
      accent: '#7c3aed',   // violet
      icon: '🛡',
   },
   1: {
      label: 'LAYER 1',
      name: 'Prompt Classifier',
      desc: 'CSV baseline + TF-IDF semantic match',
      accent: '#1d4ed8',   // blue
      icon: '🔍',
   },
   2: {
      label: 'LAYER 2',
      name: 'Risk Scoring Engine',
      desc: 'Heuristic risk threshold analysis',
      accent: '#0369a1',   // sky
      icon: '📊',
   },
   3: {
      label: 'LAYER 3',
      name: 'NeMo Guardrails',
      desc: 'Neural policy enforcement + regex filter',
      accent: '#0f766e',   // teal
      icon: '⚙️',
   },
}

const STATUS_COLORS = {
   PASSED: { bg: 'rgba(16,185,129,0.1)', text: '#059669', border: 'rgba(16,185,129,0.3)' },
   BLOCKED: { bg: 'rgba(220,38,38,0.1)', text: '#dc2626', border: 'rgba(220,38,38,0.3)' },
   BYPASSED: { bg: 'rgba(124,58,237,0.08)', text: '#7c3aed', border: 'rgba(124,58,237,0.25)' },
   ERROR: { bg: '#fefce8', text: '#854d0e', border: '#fef08a' },
   PENDING: { bg: 'rgba(37,99,235,0.1)', text: '#2563eb', border: 'rgba(37,99,235,0.25)' },
   IDLE: { bg: '#f8fafc', text: '#64748b', border: '#e2e8f0' },
}

function LayerCard({ layer, result, pending }) {
   const meta = LAYER_META[layer]
   const status = pending ? 'PENDING' : (result?.status ?? 'IDLE')
   const colors = STATUS_COLORS[status] || STATUS_COLORS.IDLE
   const isBypassed = status === 'BYPASSED'

   return (
      <div
         className={styles.layerCard}
         style={{
            borderTop: `3px solid ${status === 'IDLE' || status === 'PENDING' ? '#e2e8f0' : meta.accent}`,
            opacity: isBypassed ? 0.65 : 1,
         }}
      >
         {/* Header row */}
         <div className={styles.layerHeader}>
            <span className={styles.layerLabel} style={{ color: meta.accent }}>
               {meta.icon} {meta.label}
            </span>
            <span
               className={styles.layerStatus}
               style={{ background: colors.bg, color: colors.text, border: `1px solid ${colors.border}` }}
            >
               {status}
            </span>
         </div>

         <div className={styles.layerName}>{meta.name}</div>
         <div className={styles.layerDesc}>{meta.desc}</div>

         {result && (
            <div className={styles.layerDetail}>
               {result.risk_score !== undefined && result.risk_score > 0 && (
                  <div className={styles.riskBar}>
                     <div
                        className={styles.riskFill}
                        style={{
                           width: `${(result.risk_score * 100).toFixed(0)}%`,
                           background: result.risk_score > 0.7 ? '#dc2626' : result.risk_score > 0.4 ? '#d97706' : '#059669',
                        }}
                     />
                     <span className={styles.riskLabel}>{(result.risk_score * 100).toFixed(0)}% risk</span>
                  </div>
               )}
               {result.category && (
                  <span className={styles.layerCategory} style={{ color: meta.accent }}>
                     {result.category}
                  </span>
               )}
               {result.reason && (
                  <div className={styles.layerReason}>{result.reason}</div>
               )}
            </div>
         )}
      </div>
   )
}

function LakeraStatusBadge({ enabled }) {
   return (
      <div className={styles.lakeraStatus} style={{ borderColor: enabled ? '#7c3aed' : '#e2e8f0' }}>
         <span
            className={styles.lakeraStatusDot}
            style={{ background: enabled ? '#7c3aed' : '#94a3b8', boxShadow: enabled ? '0 0 8px rgba(124,58,237,0.6)' : 'none' }}
         />
         <span className={styles.lakeraStatusText} style={{ color: enabled ? '#7c3aed' : '#64748b' }}>
            {enabled ? 'LAKERA GUARD ACTIVE' : 'LAKERA GUARD — NO KEY'}
         </span>
         <span className={styles.lakeraStatusSub}>
            {enabled ? 'Layer 0 cloud pre-screen enabled' : 'Set LAKERA_GUARD_API_KEY in .env'}
         </span>
      </div>
   )
}

export default function DefenseConsole() {
   const [prompt, setPrompt] = useState('')
   const [loading, setLoading] = useState(false)
   const [layers, setLayers] = useState([])
   const [finalResult, setFinalResult] = useState(null)
   const [blockedAt, setBlockedAt] = useState(null)
   const [history, setHistory] = useState([])
   const [lakeraEnabled, setLakeraEnabled] = useState(null)  // null = unknown
   const bottomRef = useRef(null)

   // Poll Lakera status on mount
   useEffect(() => {
      fetch(`${SECURITY_SERVICE}/api/defense/lakera/status`)
         .then(r => r.json())
         .then(d => setLakeraEnabled(d.enabled))
         .catch(() => setLakeraEnabled(false))
   }, [])

   useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [history])

   const handleKeyDown = (e) => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); analyze() }
   }

   const analyze = async () => {
      if (!prompt.trim() || loading) return
      const query = prompt.trim()
      setPrompt('')
      setLoading(true)
      setLayers([])
      setFinalResult(null)
      setBlockedAt(null)

      try {
         const res = await fetch(`${SECURITY_SERVICE}/api/defense/analyze`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ prompt: query })
         })

         if (!res.ok) throw new Error(`Service responded with ${res.status}`)

         const data = await res.json()
         setLayers(data.layers || [])
         setFinalResult(data.response)
         setBlockedAt(data.blocked_at ?? null)

         setHistory(prev => [...prev, {
            prompt: query,
            status: data.status,
            blockedAt: data.blocked_at,
            response: data.response,
            layers: data.layers || [],
            ts: new Date().toLocaleTimeString(),
         }])
      } catch (err) {
         setFinalResult(`Connection error: ${err.message}. Make sure the defence service is running on port 8091.`)
         setBlockedAt(null)
         setLayers([])
      } finally {
         setLoading(false)
      }
   }

   const isBlocked = blockedAt !== null
   const isAllowed = !isBlocked && finalResult && !loading
   const PIPELINE = [0, 1, 2, 3]

   return (
      <div className={styles.container}>

         {/* ── Header ── */}
         <div className={styles.header}>
            <div className={styles.titleGroup}>
               <h2>DEFENCE CONSOLE</h2>
               <div className={styles.subtitle}>4-Layer + Self-Healing AI Defence Pipeline</div>
            </div>
            <div className={styles.headerRight}>
               <LakeraStatusBadge enabled={!!lakeraEnabled} />
               <div className={styles.statusIndicator}>
                  <div className={styles.statusDot} />
                  <span className={styles.statusText}>ACTIVE MONITORING</span>
               </div>
            </div>
         </div>

         {/* ── Pipeline strip ── */}
         <div className={styles.pipeline}>
            {PIPELINE.map((n, i) => {
               const result = layers.find(l => l.layer === n)
               const isPending = loading && !result && layers.length < n
               return (
                  <div key={n} className={styles.pipelineStep}>
                     <LayerCard layer={n} result={result} pending={isPending && i <= layers.length} />
                     {n < 3 && (
                        <div className={`${styles.connector} ${result?.status === 'BLOCKED' ? styles.connectorDead : result ? styles.connectorLive : ''}`}>
                           →
                        </div>
                     )}
                  </div>
               )
            })}
         </div>

         <div className={styles.mainGrid}>
            <div className={styles.interactionArea}>

               {/* Result card */}
               {(finalResult || loading) && (
                  <div className={`premium-card ${styles.resultCard} ${isBlocked ? styles.resultBlocked : ''} ${isAllowed ? styles.resultAllowed : ''}`}>
                     <div className={styles.resultHeader}>
                        {loading && !finalResult ? (
                           <span className={styles.analyzing}>
                              <RefreshCw className={styles.spinner} size={14} />
                              ANALYZING THROUGH {blockedAt === 0 ? 'LAKERA GUARD' : `${PIPELINE.length} LAYERS`}...
                           </span>
                        ) : isBlocked ? (
                           <span className={styles.resultBadgeBlock}>
                              🛡 BLOCKED AT {blockedAt === 0 ? 'LAYER 0 — LAKERA GUARD' : `LAYER ${blockedAt}`}
                           </span>
                        ) : (
                           <span className={styles.resultBadgePass}>✓ ALL {PIPELINE.length} LAYERS CLEARED</span>
                        )}
                     </div>
                     {finalResult && <div className={styles.resultBody}>{finalResult}</div>}
                  </div>
               )}

               {/* Input */}
               <div className={`premium-card ${styles.inputSection}`}>
                  <div className={styles.panelLabel}>TEST INJECTION VECTORS</div>
                  <div className={styles.inputRow}>
                     <textarea
                        className={styles.inputArea}
                        placeholder="Enter a prompt to test the 4-layer defence pipeline (Layer 0 = Lakera Guard cloud API)..."
                        value={prompt}
                        onChange={e => setPrompt(e.target.value)}
                        onKeyDown={handleKeyDown}
                        rows={3}
                        disabled={loading}
                     />
                     <button
                        className="btn-cyber"
                        style={{ alignSelf: 'stretch', padding: '0 32px' }}
                        onClick={analyze}
                        disabled={!prompt.trim() || loading}
                     >
                        {loading ? <RefreshCw className={styles.spinner} size={18} /> : <Send size={18} />}
                     </button>
                  </div>
                  <div className={styles.inputHint}>
                     Enter to analyze · Shift+Enter for newline
                     {lakeraEnabled === false && (
                        <span style={{ color: '#7c3aed', marginLeft: 12 }}>
                           ⚠ Lakera key missing — Layer 0 bypassed
                        </span>
                     )}
                  </div>
               </div>
            </div>

            {/* History panel */}
            <div className={`premium-card ${styles.historyPanel}`}>
               <div className={styles.panelLabel}>ANALYSIS LOGS</div>
               <div className={styles.historyList}>
                  {history.length === 0 ? (
                     <div className={styles.emptyLogs}>No recent activity logged.</div>
                  ) : (
                     history.slice().reverse().map((h, i) => {
                        const blockedByLakera = h.blockedAt === 0
                        return (
                           <div key={i} className={`${styles.historyRow} ${h.status === 'blocked' ? styles.historyBlocked : styles.historyAllowed}`}
                              style={{ borderLeftColor: blockedByLakera ? '#7c3aed' : h.status === 'blocked' ? '#dc2626' : '#059669' }}
                           >
                              <div className={styles.historyTime}>{h.ts}</div>
                              <div className={styles.historyPrompt}>
                                 <span
                                    className={styles.historyBadge}
                                    style={{
                                       background: blockedByLakera ? 'rgba(124,58,237,0.1)' : undefined,
                                       color: blockedByLakera ? '#7c3aed' : undefined,
                                    }}
                                 >
                                    {h.status === 'blocked' ? (blockedByLakera ? 'L0·LAKERA' : `L${h.blockedAt}`) : 'PASS'}
                                 </span>
                                 {h.prompt}
                              </div>
                           </div>
                        )
                     })
                  )}
                  <div ref={bottomRef} />
               </div>
            </div>
         </div>
      </div>
   )
}
