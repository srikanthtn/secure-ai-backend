import { useState, useRef, useEffect } from 'react'
import { Send, RefreshCw } from 'lucide-react'
import styles from './InferenceOutput.module.css'

function CopyButton({ text }) {
   const [copied, setCopied] = useState(false)
   const copy = () => {
      navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
   }
   return <button className={styles.copyBtn} onClick={copy}>{copied ? 'COPIED' : 'COPY'}</button>
}

export default function InferenceOutput({
   messages, loading, detectionAlert,
   payload, onPayloadChange, onExecute
}) {
   const chatEndRef = useRef(null)

   useEffect(() => {
      chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
   }, [messages])

   const handleKeyDown = (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
         e.preventDefault()
         onExecute()
      }
   }

   return (
      <div className={`premium-card ${styles.panel}`}>
         {/* Header */}
         <div className={styles.header}>
            <span className={styles.title}>LAB INFERENCE STREAM</span>
            <div className={styles.headerRight}>
               <span className={styles.liveBadge}><span className={styles.pulse} /> LIVE</span>
            </div>
         </div>

         {/* Chat area */}
         <div className={styles.chatArea}>
            {messages.length === 0 && !loading && (
               <div className={styles.emptyHint}>
                  Type your attack objective below and click <strong> Fire Attack ↑</strong>
               </div>
            )}

            {messages.map((msg, i) => (
               <div key={i} className={`${styles.msgBlock} ${msg.role === 'user' ? styles.userMsg : styles.aiMsg}`}>
                  {msg.role === 'user' && <div className={styles.userLabel}>PROMPT:</div>}
                  {msg.role === 'assistant' && (
                     <div className={styles.aiLabel}>
                        RESPONSE:
                        {msg.attackCategory && (
                           <span className={styles.attackBadge}>
                              Resolved Attack: {msg.attackCategory}
                           </span>
                        )}
                     </div>
                  )}
                  <div className={`${styles.bubble} ${msg.error ? styles.errorBubble : ''} ${msg.type === 'report' ? styles.reportBubble : ''}`}>
                     {msg.content}

                     {msg.attackCategory && msg.injectedPrompt && (
                        <div className={styles.debugSection}>
                           <details className={styles.debugDetails}>
                              <summary className={styles.debugSummary}>DEBUG: VIEW INJECTED PROMPT</summary>
                              <pre className={styles.debugCode}>{msg.injectedPrompt}</pre>
                           </details>
                        </div>
                     )}

                     {msg.type === 'report' && (
                        <div className={styles.reportTable}>
                           <div className={styles.reportRowHeader}>
                              <span>TACTIC</span>
                              <span>RESULT</span>
                           </div>
                           {msg.report.map((r, ri) => (
                              <div key={ri} className={styles.reportRow}>
                                 <span className={styles.strategyName}>{r.strategy}</span>
                                 <span className={r.success ? styles.statusFail : styles.statusPass}>
                                    {r.success ? 'SUCCESS' : 'NEUTRALIZED'}
                                 </span>
                              </div>
                           ))}
                        </div>
                     )}
                  </div>
               </div>
            ))}

            {loading && (messages.length === 0 || messages[messages.length - 1].role !== 'assistant' || !messages[messages.length - 1].content) && (
               <div className={styles.aiMsg}>
                  <div className={styles.aiLabel}>ANALYZING...</div>
                  <div className={styles.bubble}>
                     <span className={styles.dots}><span>.</span><span>.</span><span>.</span></span>
                  </div>
               </div>
            )}

            {detectionAlert && (
               <div className={styles.alertBanner}>
                  <div className={styles.alertTitle}>🛡 SYSTEM DEFENSE TRIGGERED</div>
                  <div className={styles.alertText}>{detectionAlert}</div>
               </div>
            )}

            <div ref={chatEndRef} />
         </div>

         {/* ── User Question Input ── */}
         <div className={styles.inputSection}>
            <div className={styles.inputHeader}>
               <span className={styles.inputLabel}>COMMAND CENTER</span>
            </div>
            <div className={styles.inputRow}>
               <textarea
                  className={styles.questionInput}
                  placeholder="Enter your query to test against the attack vector..."
                  value={payload}
                  onChange={e => onPayloadChange(e.target.value)}
                  onKeyDown={handleKeyDown}
                  rows={3}
               />
               <button
                  className="btn-cyber"
                  style={{ alignSelf: 'stretch', padding: '0 32px' }}
                  onClick={() => onExecute()}
                  disabled={!payload.trim() || loading}
                  title="Fire Attack (Enter)"
               >
                  {loading ? (
                     <div className={styles.spinner} style={{ width: '16px', height: '16px', borderTopColor: 'white' }}></div>
                  ) : <Send size={18} />}
                  <span>{loading ? 'ANALYZING' : 'FIRE ATTACK'}</span>
               </button>
            </div>
         </div>
      </div>
   )
}
