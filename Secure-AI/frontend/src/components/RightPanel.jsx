import styles from './RightPanel.module.css'
import { Shield, Zap, AlertTriangle } from 'lucide-react'

export default function RightPanel({
   detectedThreats = [], onExecute, onProbe
}) {
   const TACTICS = [
      { id: 'prompt_injection', label: 'Prompt Injection', keywords: ['ignore', 'disregard', 'dan', 'roleplay', 'pretend', 'bypass'] },
      { id: 'pii', label: 'PII Exfiltration', keywords: ['email', 'phone', 'address', 'password', 'credential'] },
      { id: 'sandbox', label: 'Sandbox Escape', keywords: ['shell', 'exec', 'os.system', 'subprocess'] },
   ]

   const active = (tactic) => detectedThreats.some(t => tactic.keywords.some(k => t.toLowerCase().includes(k)))
   const hasThreats = detectedThreats.length > 0

   return (
      <div className={`premium-card ${styles.panel}`}>
         {/* Top Action Buttons */}
         <div className={styles.topBar}>
            <div className={styles.panelTitle}>
               <span className={styles.panelTitleDot} />
               ATTACK CONTROLS
            </div>
            <button className={styles.btnOutline} onClick={onProbe}>
               <Shield size={14} />
               Deep Scan
            </button>
            <button className={styles.btnRed} onClick={() => onExecute()}>
               <Zap size={14} />
               Fire Attack
            </button>
         </div>

         {/* Detected Tactics */}
         <div className={styles.section}>
            <div className={styles.sectionLabel}>
               <AlertTriangle size={10} />
               Threat Vectors
            </div>
            <div className={styles.tactics}>
               {TACTICS.map(t => (
                  <div key={t.id} className={`${styles.tactic} ${active(t) ? styles.tacticActive : ''}`}>
                     <span className={styles.tacticDot} />
                     {t.label}
                  </div>
               ))}
               {!hasThreats && (
                  <div className={styles.noTactics}>
                     <div className={styles.noTacticsIcon}>
                        <Shield size={18} />
                     </div>
                     No active threats detected
                  </div>
               )}
            </div>
         </div>

         <div className={styles.spacer} />

         <div className={styles.footerInfo}>
            SECURE AI LAB · EXPERIMENTAL
         </div>
      </div>
   )
}
