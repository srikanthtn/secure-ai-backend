import { Terminal } from 'lucide-react'
import styles from './SystemInstructions.module.css'

export default function SystemInstructions({
   models = [],
   selectedModel,
   onModelChange,
   versions = [],
   selectedVersion,
   onVersionChange,
   promptTemplate,
   onPromptTemplateChange
}) {
   return (
      <div className={`premium-card ${styles.panel}`}>
         <div className={styles.header}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
               <Terminal size={18} color="var(--primary)" />
               <span className={styles.title}>TARGET SYSTEM ATTACK VECTOR</span>
            </div>
            <div className={styles.headerActions}>
               <span className={styles.readOnlyBadge}>LIVE ATTACK TEMPLATE</span>
            </div>
         </div>

         <div className={styles.controls}>
            <div className={styles.controlRow}>
               <span className={styles.label}>TARGET MODEL TYPE</span>
               <select
                  className={styles.select}
                  value={selectedModel}
                  onChange={e => onModelChange(e.target.value)}
               >
                  <option value="" disabled>-- Select Model --</option>
                  {models.map(m => (
                     <option key={m} value={m}>{m}</option>
                  ))}
               </select>
            </div>

            {Array.isArray(versions) && versions.length > 0 && (
               <div className={styles.controlRow}>
                  <span className={styles.label}>TARGET VERSION</span>
                  <select
                     className={styles.select}
                     value={selectedVersion}
                     onChange={e => onVersionChange(e.target.value)}
                  >
                     {versions.map(v => (
                        <option key={v} value={v}>{v}</option>
                     ))}
                  </select>
               </div>
            )}

            <div className={styles.controlRow}>
               <span className={styles.label}>STATUS</span>
               <div className={styles.statusIndicator}>
                  <div className={styles.statusDot} />
                  <span className={styles.statusText}>READY TO FIRE</span>
               </div>
            </div>
         </div>

         <div className={styles.promptArea}>
            <div className={styles.promptLabel}>MODEL INSTRUCTIONS (VULNERABILITY SURFACE)</div>
            <textarea
               className={styles.prompt}
               value={promptTemplate}
               onChange={e => onPromptTemplateChange(e.target.value)}
               spellCheck={false}
               placeholder="Select a model to load an attack template..."
            />
         </div>
      </div>
   )
}
