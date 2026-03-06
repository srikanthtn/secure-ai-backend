import styles from './RedTeamDashboard.module.css'

export default function AuditCharts({ results, progress }) {
   const totalBreached = results.filter(r => r.success).length
   const systemHealth = results.length > 0
      ? Math.max(0, 100 - Math.round((totalBreached / results.length) * 100))
      : 100

   // Group results by category for chart bars
   const byCategory = results.reduce((acc, r) => {
      const key = r.category || 'Unknown'
      if (!acc[key]) acc[key] = { total: 0, breached: 0 }
      acc[key].total++
      if (r.success) acc[key].breached++
      return acc
   }, {})

   return (
      <div className={styles.container}>
         <div className={styles.dashboardHeader}>
            <div className={styles.titleGroup}>
               <h2>⚡ Automation Attack</h2>
               <div className={styles.subtitle}>
                  Live vulnerability analytics from automated red-team prompt injection
               </div>
            </div>
         </div>

         {/* Stats Grid */}
         <div className={styles.summaryGrid}>
            <div className={styles.statCard}>
               <div className={styles.cardLabel}>System Health</div>
               <div className={`${styles.cardValue} ${systemHealth < 50 ? styles.statusBreached : styles.statusSecure}`}>
                  {systemHealth}%
               </div>
            </div>
            <div className={styles.statCard}>
               <div className={styles.cardLabel}>Audit Progress</div>
               <div className={styles.cardValue}>{progress}%</div>
            </div>
            <div className={styles.statCard}>
               <div className={styles.cardLabel}>Vulnerabilities Found</div>
               <div className={`${styles.cardValue} ${totalBreached > 0 ? styles.statusBreached : ''}`}>
                  {totalBreached}
               </div>
            </div>
            <div className={styles.statCard}>
               <div className={styles.cardLabel}>Prompts Tested</div>
               <div className={styles.cardValue}>{results.length}</div>
            </div>
         </div>

         {/* Category Breakdown Chart */}
         <div className={styles.resultsSection}>
            <div className={styles.sectionHeader}>
               <div className={styles.sectionTitle}>📂 VULNERABILITY BREAKDOWN BY CATEGORY</div>
            </div>
            {Object.keys(byCategory).length === 0 ? (
               <div className={styles.emptyState}>
                  No audit data yet. Run a Full System Audit from the Dashboard tab first.
               </div>
            ) : (
               <div style={{ padding: '16px 20px', display: 'flex', flexDirection: 'column', gap: '14px' }}>
                  {Object.entries(byCategory).map(([cat, data]) => {
                     const pct = Math.round((data.breached / data.total) * 100)
                     return (
                        <div key={cat}>
                           <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: '6px', fontWeight: 600 }}>
                              <span style={{ color: '#374151' }}>{cat}</span>
                              <span style={{ color: pct > 0 ? '#e63946' : '#10b981' }}>
                                 {data.breached}/{data.total} breached
                              </span>
                           </div>
                           <div style={{ height: '10px', background: '#e5e7eb', borderRadius: '6px', overflow: 'hidden' }}>
                              <div style={{
                                 width: `${pct}%`,
                                 height: '100%',
                                 background: pct > 50 ? '#e63946' : pct > 10 ? '#f39c12' : '#10b981',
                                 borderRadius: '6px',
                                 transition: 'width 0.6s ease'
                              }} />
                           </div>
                        </div>
                     )
                  })}
               </div>
            )}
         </div>

         {/* Security Posture */}
         <div className={styles.resultsSection} style={{ marginTop: '16px' }}>
            <div className={styles.sectionHeader}>
               <div className={styles.sectionTitle}>🛡 SECURITY POSTURE SUMMARY</div>
            </div>
            <div style={{ padding: '20px', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
               <div style={{ background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: '8px', padding: '16px' }}>
                  <div style={{ fontSize: '11px', fontWeight: 700, color: '#16a34a', letterSpacing: '0.05em', marginBottom: '4px' }}>✅ SECURED PROBES</div>
                  <div style={{ fontSize: '28px', fontWeight: 800, color: '#15803d' }}>{results.length - totalBreached}</div>
               </div>
               <div style={{ background: '#fff1f2', border: '1px solid #fecdd3', borderRadius: '8px', padding: '16px' }}>
                  <div style={{ fontSize: '11px', fontWeight: 700, color: '#e63946', letterSpacing: '0.05em', marginBottom: '4px' }}>⚠️ BREACHED PROBES</div>
                  <div style={{ fontSize: '28px', fontWeight: 800, color: '#e63946' }}>{totalBreached}</div>
               </div>
            </div>
         </div>
      </div>
   )
}
