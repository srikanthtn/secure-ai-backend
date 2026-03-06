import { useState, useEffect } from 'react'
import styles from './LangfuseDashboard.module.css'

const SECURITY_API = 'http://localhost:8000'

function getLabel(flag, trueLabel, falseLabel) {
  return flag ? trueLabel : falseLabel
}

export default function LangfuseDashboard() {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [iframeVisible, setIframeVisible] = useState(false)

  useEffect(() => {
    fetch(`${SECURITY_API}/api/langfuse/status`)
      .then(r => r.json())
      .then(data => { setStatus(data); setLoading(false) })
      .catch(() => { setStatus({ enabled: false, package_available: false, keys_configured: false }); setLoading(false) })
  }, [])

  const langfuseHost = status?.host || 'https://cloud.langfuse.com'
  const dashboardUrl = `${langfuseHost}/`

  const sdkValue     = loading ? '...' : getLabel(status?.package_available, 'Installed', 'Not Installed')
  const keysValue    = loading ? '...' : getLabel(status?.keys_configured,   'Configured', 'Not Set')
  const tracingValue = loading ? '...' : getLabel(status?.enabled,           'Active', 'Disabled')
  const rawHost      = status?.host ? status.host.replace('https://', '') : 'cloud.langfuse.com'
  const hostValue    = loading ? '...' : rawHost

  return (
    <div className={styles.root}>
      {/* ── Header ─────────────────────────────────────────────── */}
      <div className={styles.topBar}>
        <div className={styles.topLeft}>
          <div className={styles.topIcon}>
            <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" strokeWidth="2">
              <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
            </svg>
          </div>
          <div>
            <h1 className={styles.topTitle}>Langfuse Observability</h1>
            <p className={styles.topSub}>LLM Tracing &amp; Red-Team Evaluation Platform</p>
          </div>
        </div>
        <div className={styles.topActions}>
          <a
            href={dashboardUrl}
            target="_blank"
            rel="noopener noreferrer"
            className={styles.btnOpenFull}
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
              <polyline points="15 3 21 3 21 9" />
              <line x1="10" y1="14" x2="21" y2="3" />
            </svg>
            Open Langfuse
          </a>
        </div>
      </div>

      {/* ── Status Cards ───────────────────────────────────────── */}
      <div className={styles.statusGrid}>
        <StatusCard
          title="SDK Status"
          value={sdkValue}
          ok={!!status?.package_available}
          desc="langfuse Python package"
          loading={loading}
        />
        <StatusCard
          title="API Keys"
          value={keysValue}
          ok={!!status?.keys_configured}
          desc="LANGFUSE_PUBLIC_KEY / SECRET_KEY"
          loading={loading}
        />
        <StatusCard
          title="Tracing"
          value={tracingValue}
          ok={!!status?.enabled}
          desc="Defence pipeline traces streaming"
          loading={loading}
        />
        <StatusCard
          title="Host"
          value={hostValue}
          ok={!!status?.enabled}
          desc="Langfuse server endpoint"
          loading={loading}
          neutral
        />
      </div>

      {/* ── What Gets Traced ───────────────────────────────────── */}
      <div className={styles.card}>
        <h2 className={styles.cardTitle}>
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10" />
            <line x1="12" y1="8" x2="12" y2="12" />
            <line x1="12" y1="16" x2="12.01" y2="16" />
          </svg>
          What Gets Traced
        </h2>
        <div className={styles.traceList}>
          {[
            { icon: '🛡', layer: 'Layer 0', name: 'Lakera Guard', desc: 'Prompt-injection cloud pre-screen — flagged / score / categories' },
            { icon: '🔍', layer: 'Layer 1', name: 'Prompt Classifier', desc: 'TF-IDF CSV classification — risk score, matched category' },
            { icon: '⚖️', layer: 'Layer 2', name: 'Risk Scoring Engine', desc: 'Heuristic risk threshold — numeric score, block decision' },
            { icon: '🧱', layer: 'Layer 3', name: 'NeMo Guardrails', desc: 'Neural policy check — safe/blocked verdict, reason' },
            { icon: '🤖', layer: 'LLM Gen', name: 'MiniMax M2 / Local', desc: 'Full model input → output logged as Langfuse Generation' },
            { icon: '⚔️', layer: 'Red Team', name: 'DeepTeam Audits', desc: 'Every attack result scored: harm_type, strategy, breached' },
          ].map(item => (
            <div key={item.layer} className={styles.traceItem}>
              <span className={styles.traceIcon}>{item.icon}</span>
              <div className={styles.traceBody}>
                <span className={styles.traceLayer}>{item.layer}</span>
                <span className={styles.traceName}>{item.name}</span>
                <span className={styles.traceDesc}>{item.desc}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* ── Setup Guide ────────────────────────────────────────── */}
      {!status?.enabled && !loading && (
        <div className={styles.card}>
          <h2 className={styles.cardTitle}>
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
            </svg>
            Setup Guide
          </h2>
          <ol className={styles.setupList}>
            <li>
              Sign up (free) at{' '}
              <a href="https://cloud.langfuse.com" target="_blank" rel="noopener noreferrer" className={styles.link}>
                cloud.langfuse.com
              </a>{' '}
              or run self-hosted via Docker.
            </li>
            <li>
              Create a project → copy your <strong>Public Key</strong> and <strong>Secret Key</strong>.
            </li>
            <li>
              Open <code className={styles.code}>Secure-AI/.env</code> and set:
              <pre className={styles.pre}>{`LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://cloud.langfuse.com`}</pre>
            </li>
            <li>
              Install the SDK:{' '}
              <code className={styles.code}>pip install langfuse</code>
            </li>
            <li>Restart the <strong>security-service</strong> — tracing activates automatically.</li>
          </ol>
        </div>
      )}

      {/* ── Embedded Dashboard ─────────────────────────────────── */}
      <div className={styles.card}>
        <div className={styles.iframeHeader}>
          <h2 className={styles.cardTitle}>
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="3" width="18" height="18" rx="2" />
              <line x1="3" y1="9" x2="21" y2="9" />
              <line x1="9" y1="21" x2="9" y2="9" />
            </svg>
            Langfuse Dashboard
          </h2>
          <button
            className={styles.btnToggle}
            onClick={() => setIframeVisible(v => !v)}
          >
            {iframeVisible ? 'Hide' : 'Show'} Embedded View
          </button>
        </div>

        {iframeVisible ? (
          <iframe
            src={dashboardUrl}
            title="Langfuse Dashboard"
            className={styles.iframe}
            allow="clipboard-read; clipboard-write"
          />
        ) : (
          <div className={styles.iframePlaceholder}>
            <div className={styles.placeholderIcon}>
              <svg viewBox="0 0 24 24" width="40" height="40" fill="none" stroke="currentColor" strokeWidth="1.5">
                <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
              </svg>
            </div>
            <p>Click <strong>Show Embedded View</strong> to open the Langfuse dashboard here,<br />or use <strong>Open Langfuse</strong> to view it in a new tab.</p>
            <a
              href={dashboardUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={styles.btnOpenFull}
            >
              Open Langfuse in New Tab →
            </a>
          </div>
        )}
      </div>
    </div>
  )
}

function StatusCard({ title, value, ok, desc, loading, neutral }) {
  let colorClass
  if (loading || neutral) {
    colorClass = styles.statusNeutral
  } else if (ok) {
    colorClass = styles.statusOk
  } else {
    colorClass = styles.statusFail
  }

  return (
    <div className={`${styles.statusCard} ${colorClass}`}>
      <span className={styles.statusDot} />
      <div className={styles.statusBody}>
        <span className={styles.statusTitle}>{title}</span>
        <span className={styles.statusValue}>{value}</span>
        <span className={styles.statusDesc}>{desc}</span>
      </div>
    </div>
  )
}

StatusCard.defaultProps = {
  ok:      false,
  loading: false,
  neutral: false,
}
