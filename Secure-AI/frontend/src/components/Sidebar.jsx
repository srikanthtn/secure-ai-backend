import styles from './Sidebar.module.css'

const navItems = [
   {
      id: 'dashboard',
      label: 'Dashboard',
      svg: (
         <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect x="3" y="3" width="7" height="7" rx="1" />
            <rect x="14" y="3" width="7" height="7" rx="1" />
            <rect x="3" y="14" width="7" height="7" rx="1" />
            <rect x="14" y="14" width="7" height="7" rx="1" />
         </svg>
      )
   },
   {
      id: 'shield',
      label: 'Watermark',
      svg: (
         <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 1L3 5v6c0 5.6 3.9 10.7 9 12 5.1-1.3 9-6.4 9-12V5l-9-4z" />
         </svg>
      )
   },
   {
      id: 'deepteam',
      label: 'Deep Team',
      svg: (
         <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M3 3v18h18M7 16l4-4 4 4 4-8" />
         </svg>
      )
   },
   {
      id: 'lock',
      label: 'Defense',
      svg: (
         <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
            <path d="M7 11V7a5 5 0 0 1 10 0v4" />
         </svg>
      )
   },
   {
      id: 'social',
      label: 'Social',
      svg: (
         <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
            <circle cx="9" cy="7" r="4" />
            <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
            <path d="M16 3.13a4 4 0 0 1 0 7.75" />
         </svg>
      )
   },
   {
      id: 'agentdiscovery',
      label: 'AI Agent Discovery',
      svg: (
         <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="12" cy="12" r="3" />
            <path d="M12 1v4M12 19v4m-7.78-7.78 2.83 2.83m9.9-9.9 2.83 2.83M1 12h4m14 0h4M4.22 19.78l2.83-2.83M16.95 7.05l2.83-2.83" />
         </svg>
      )
   },
   {
      id: 'langfuse',
      label: 'Langfuse',
      svg: (
         <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
         </svg>
      )
   },
]

const bottomItems = [
   {
      id: 'settings',
      label: 'Settings',
      svg: (
         <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
         </svg>
      )
   },
]

export default function Sidebar({ currentTab, onTabChange }) {
   return (
      <aside className={styles.sidebar}>
         <div className={styles.logo}>
            <div className={styles.logoIcon}>S</div>
            <span className={styles.logoText}>Secure AI</span>
         </div>

         <nav className={styles.navGroup}>
            {navItems.map(item => (
               <button
                  key={item.id}
                  className={`${styles.iconBtn} ${currentTab === item.id ? styles.active : ''}`}
                  onClick={() => onTabChange(item.id)}
               >
                  {item.svg}
                  <span className={styles.navLabel}>{item.label}</span>
               </button>
            ))}
         </nav>

         <div className={styles.sidebarFooter}>
            <div className={styles.sidebarDivider} />
            {bottomItems.map(item => (
               <button
                  key={item.id}
                  className={`${styles.iconBtn} ${currentTab === item.id ? styles.active : ''}`}
                  onClick={() => onTabChange(item.id)}
               >
                  {item.svg}
                  <span className={styles.navLabel}>{item.label}</span>
               </button>
            ))}
         </div>
      </aside>
   )
}
