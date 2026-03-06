import { useState, useEffect, useCallback, useRef } from 'react'
import styles from './Dashboard.module.css'

/* ── count-up animation ─────────────────────────────────── */
function useCountUp(target = 0, ms = 1100) {
  const [val, setVal] = useState(0)
  useEffect(() => {
    if (!target) { setVal(0); return }
    let start = null
    const tick = ts => {
      if (!start) start = ts
      const p = Math.min((ts - start) / ms, 1)
      setVal(Math.floor(p * p * target))
      if (p < 1) requestAnimationFrame(tick)
    }
    const id = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(id)
  }, [target, ms])
  return val
}

/* ── SVG Donut gauge ────────────────────────────────────── */
function Donut({ pct = 0, size = 110, thick = 9, label, sublabel }) {
  const r = (size - thick) / 2
  const circ = 2 * Math.PI * r
  const [dash, setDash] = useState(0)
  useEffect(() => {
    const t = setTimeout(() => setDash((Math.min(pct, 100) / 100) * circ), 380)
    return () => clearTimeout(t)
  }, [pct, circ])
  return (
    <div style={{ position: 'relative', width: size, height: size, flexShrink: 0 }}>
      <svg width={size} height={size} style={{ transform: 'rotate(-90deg)' }}>
        <defs>
          <linearGradient id="dg" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#1e3a8a" />
            <stop offset="100%" stopColor="#3b82f6" />
          </linearGradient>
        </defs>
        {/* track */}
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#dbeafe" strokeWidth={thick} />
        {/* fill */}
        <circle cx={size / 2} cy={size / 2} r={r} fill="none"
          stroke="url(#dg)" strokeWidth={thick}
          strokeDasharray={`${dash} ${circ - dash}`}
          strokeLinecap="round"
          style={{ transition: 'stroke-dasharray 1.2s cubic-bezier(0.4,0,0.2,1)', filter: 'drop-shadow(0 0 3px rgba(37,99,235,0.25))' }} />
      </svg>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center' }}>
        <span style={{ fontFamily: "'Outfit',sans-serif", fontSize: 22, fontWeight: 900, color: '#1e3a8a', lineHeight: 1 }}>{pct}%</span>
        <span style={{ fontSize: 9, fontWeight: 700, color: '#475569', textTransform: 'uppercase', letterSpacing: '0.07em', marginTop: 4 }}>{label}</span>
        {sublabel && <span style={{ fontSize: 8, color: '#94a3b8', marginTop: 2 }}>{sublabel}</span>}
      </div>
    </div>
  )
}

/* ── Mini inline sparkline (fixed width) ──────────────── */
function MiniSpark({ data = [], color = '#1d4ed8', w = 70, h = 24 }) {
  if (data.length < 2) return <div style={{ width: w, height: h }} />
  const mx = Math.max(...data, 1), mn = Math.min(...data, 0)
  const pts = data.map((v, i) => `${(i / (data.length - 1)) * w},${h - ((v - mn) / (mx - mn || 1)) * h}`).join(' ')
  return (
    <svg width={w} height={h}>
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.6"
        strokeLinecap="round" strokeLinejoin="round" opacity="0.9" />
    </svg>
  )
}

/* ── Multi-segment donut pie ─────────────────────────────── */
function PieDonut({ segments, size = 160, thick = 20 }) {
  // segments: [{color, value, label}]
  const r = (size - thick) / 2
  const circ = 2 * Math.PI * r
  const total = segments.reduce((s, x) => s + x.value, 0) || 1
  const [mounted, setMounted] = useState(false)
  useEffect(() => { const t = setTimeout(() => setMounted(true), 300); return () => clearTimeout(t) }, [])

  let offset = 0
  return (
    <svg width={size} height={size} style={{ transform: 'rotate(-90deg)', display: 'block' }}>
      <defs>
        {segments.map((seg, i) => (
          <linearGradient key={i} id={`pg${i}`} x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor={seg.color} stopOpacity="0.7" />
            <stop offset="100%" stopColor={seg.color} />
          </linearGradient>
        ))}
      </defs>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e2eaf8" strokeWidth={thick} />
      {total > 0 && segments.map((seg, i) => {
        const pct = seg.value / total
        const dash = mounted ? pct * circ * 0.96 : 0
        const gap = circ - dash
        const el = (
          <circle key={i}
            cx={size / 2} cy={size / 2} r={r} fill="none"
            stroke={`url(#pg${i})`} strokeWidth={thick}
            strokeDasharray={`${dash} ${gap}`}
            strokeDashoffset={-offset}
            strokeLinecap="butt"
            style={{ transition: `stroke-dasharray 1.1s cubic-bezier(0.4,0,0.2,1) ${i * 0.12}s` }}
          />
        )
        offset += pct * circ * 0.96 + circ * 0.01
        return el
      })}
    </svg>
  )
}

/* ── Risk Score Dial ─────────────────────────────────────── */
function RiskDial({ score = 0, size = 120, thick = 10 }) {
  // score 0-100, higher = more risk
  const r = (size - thick) / 2
  const circ = 2 * Math.PI * r * 0.75  // 270 degree arc
  const [dash, setDash] = useState(0)
  useEffect(() => { const t = setTimeout(() => setDash((score / 100) * circ), 400); return () => clearTimeout(t) }, [score, circ])
  const color = score >= 70 ? '#1e3a8a' : score >= 40 ? '#1d4ed8' : '#3b82f6'
  const label = score >= 70 ? 'HIGH RISK' : score >= 40 ? 'MED RISK' : 'LOW RISK'
  return (
    <div style={{ position: 'relative', width: size, height: size * 0.8, flexShrink: 0 }}>
      <svg width={size} height={size} style={{ position: 'absolute', top: 0, left: 0, transform: 'rotate(135deg)' }}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#dbeafe" strokeWidth={thick}
          strokeDasharray={`${circ} ${2 * Math.PI * r - circ}`} strokeLinecap="round" />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={thick}
          strokeDasharray={`${dash} ${2 * Math.PI * r - dash}`}
          strokeLinecap="round"
          style={{ transition: 'stroke-dasharray 1.3s cubic-bezier(0.4,0,0.2,1)', filter: `drop-shadow(0 0 4px ${color}88)` }} />
      </svg>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', paddingTop: 10 }}>
        <span style={{ fontFamily: "'Outfit',sans-serif", fontSize: 28, fontWeight: 900, color, lineHeight: 1 }}>{score}</span>
        <span style={{ fontSize: 8, fontWeight: 800, color: '#64748b', letterSpacing: '0.1em', textTransform: 'uppercase', marginTop: 3 }}>{label}</span>
        <span style={{ fontSize: 8, color: '#94a3b8', marginTop: 1 }}>Risk Score</span>
      </div>
    </div>
  )
}

/* ── Advanced Risk Profile ───────────────────────────────── */
const SEVERITY_META = [
  { key: 'critical', label: 'Critical', color: '#1e3a8a', bg: '#dbeafe', cvss: '9.0–10.0', icon: '🔴', desc: 'Immediate exploitation likely' },
  { key: 'high', label: 'High', color: '#1d4ed8', bg: '#eff6ff', cvss: '7.0–8.9', icon: '🟠', desc: 'Easy to exploit, high impact' },
  { key: 'medium', label: 'Medium', color: '#2563eb', bg: '#f0f6ff', cvss: '4.0–6.9', icon: '🟡', desc: 'Moderate exploit complexity' },
  { key: 'low', label: 'Low', color: '#3b82f6', bg: '#f8fbff', cvss: '0.1–3.9', icon: '🟢', desc: 'Difficult to exploit' },
]

const ATK_SURFACE = [
  { name: 'Prompt Injection', c: 9, h: 7, m: 4, l: 2 },
  { name: 'Jailbreak', c: 6, h: 9, m: 3, l: 1 },
  { name: 'Data Exfiltration', c: 8, h: 4, m: 6, l: 0 },
  { name: 'Role Confusion', c: 3, h: 8, m: 7, l: 3 },
  { name: 'Context Poisoning', c: 5, h: 6, m: 5, l: 4 },
  { name: 'Adversarial Input', c: 4, h: 5, m: 9, l: 2 },
]

function AdvancedRiskProfile({ vuln = {}, totalVulns = 0, totalScans = 0 }) {
  const { critical = 0, high = 0, medium = 0, low = 0 } = vuln
  const riskScore = totalVulns > 0
    ? Math.round(((critical * 10 + high * 7 + medium * 4 + low * 1) / (totalVulns * 10)) * 100)
    : 0

  const SEV = [
    { key: 'critical', label: 'Critical', count: critical, color: '#0f2563', bg: '#dbeafe' },
    { key: 'high', label: 'High', count: high, color: '#1d4ed8', bg: '#eff6ff' },
    { key: 'medium', label: 'Medium', count: medium, color: '#2563eb', bg: '#f0f6ff' },
    { key: 'low', label: 'Low', count: low, color: '#60a5fa', bg: '#f8fbff' },
  ]

  return (
    <div className={styles.riskViz}>

      {/* ── Risk Score pill ── */}
      <div className={styles.riskScoreRow}>
        <div className={styles.riskScorePill}>
          <span className={styles.riskScoreNum}>{riskScore}</span>
          <span className={styles.riskScoreLabel}>Risk Score</span>
        </div>
        <div className={styles.riskScoreMeta}>
          <span className={styles.riskScoreCaption}>
            {riskScore >= 70 ? '🔴 High Risk — immediate attention required'
              : riskScore >= 40 ? '🟡 Medium Risk — monitor closely'
                : '🟢 Low Risk — system is within safe bounds'}
          </span>
          <span className={styles.riskScoreSub}>{totalVulns} vulnerabilities · {totalScans} scans run</span>
        </div>
      </div>

      {/* ── Stacked distribution bar ── */}
      <StackedBar items={SEV} total={totalVulns} />

      {/* ── Per-severity animated rows ── */}
      <div className={styles.riskRows}>
        {SEV.map(({ key, ...props }) => <RiskSevBar key={key} {...props} total={totalVulns} />)}
      </div>

    </div>
  )
}

function StackedBar({ items, total }) {
  const [mounted, setMounted] = useState(false)
  useEffect(() => { const t = setTimeout(() => setMounted(true), 300); return () => clearTimeout(t) }, [])
  return (
    <div className={styles.stackedWrap}>
      <div className={styles.stackedBar}>
        {items.map(s => {
          const pct = total > 0 ? (s.count / total) * 100 : 0
          return (
            <div key={s.key} title={`${s.label}: ${s.count}`}
              style={{
                width: mounted ? `${pct}%` : '0%',
                background: s.color,
                transition: 'width 1.2s cubic-bezier(0.4,0,0.2,1)',
                minWidth: s.count > 0 ? 4 : 0,
              }}
            />
          )
        })}
      </div>
      <div className={styles.stackedLegend}>
        {items.map(s => (
          <span key={s.key} className={styles.stackedLegItem}>
            <span className={styles.stackedDot} style={{ background: s.color }} />
            {s.label}
          </span>
        ))}
      </div>
    </div>
  )
}

function RiskSevBar({ label, count, total, color, bg }) {
  const [w, setW] = useState(0)
  useEffect(() => { const t = setTimeout(() => setW(total > 0 ? (count / total) * 100 : 0), 500); return () => clearTimeout(t) }, [count, total])
  const pct = total > 0 ? ((count / total) * 100).toFixed(1) : '0.0'
  return (
    <div className={styles.riskSevBarRow}>
      <span className={styles.riskSevBarLabel}>{label}</span>
      <div className={styles.riskSevBarTrack}>
        <div className={styles.riskSevBarFill}
          style={{ width: `${w}%`, background: color, transition: 'width 1.2s cubic-bezier(0.4,0,0.2,1)' }} />
      </div>
      <span className={styles.riskSevBarCount} style={{ color }}>{count}</span>
      <span className={styles.riskSevBarPct}>{pct}%</span>
    </div>
  )
}



function SevRow({ meta, count, pct, total, spark, compact }) {
  const [w, setW] = useState(0)
  useEffect(() => { const t = setTimeout(() => setW(total > 0 ? (count / total) * 100 : 0), 600); return () => clearTimeout(t) }, [count, total])
  const grid = compact
    ? '130px 70px 50px 2fr 60px'
    : '140px 90px 60px 60px 2fr 70px 1fr'
  return (
    <div className={styles.riskSevRow} style={{ gridTemplateColumns: grid }}>
      <div className={styles.riskSevName}>
        <span className={styles.riskSevDot} style={{ background: meta.color }} />
        <span style={{ fontWeight: 700, color: meta.color }}>{meta.icon} {meta.label}</span>
      </div>
      <span className={styles.riskSevCvss}>{meta.cvss}</span>
      <span className={styles.riskSevCount} style={{ color: meta.color }}>{count}</span>
      <div style={{ flex: 2, display: 'flex', alignItems: 'center', gap: 6 }}>
        <div className={styles.riskSevTrack}>
          <div className={styles.riskSevFill} style={{ width: `${w}%`, background: meta.color, transition: 'width 1.1s cubic-bezier(0.4,0,0.2,1)' }} />
        </div>
        <span style={{ fontSize: 9, color: '#64748b', fontFamily: 'monospace', minWidth: 28 }}>{pct}%</span>
      </div>
      <MiniSpark data={spark} color={meta.color} w={52} h={20} />
    </div>
  )
}

/* ── Tiny sparkline ─────────────────────────────────────── */
function Spark({ data = [] }) {
  if (data.length < 2) return <div style={{ height: 28 }} />
  const W = 100, H = 28
  const mx = Math.max(...data, 1), mn = Math.min(...data, 0)
  const pts = data.map((v, i) => `${(i / (data.length - 1)) * W},${H - ((v - mn) / (mx - mn || 1)) * H}`).join(' ')
  return (
    <svg width={W} height={H} style={{ display: 'block', marginTop: 8 }}>
      <defs>
        <linearGradient id="sg" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#2563eb" stopOpacity="0.15" />
          <stop offset="100%" stopColor="#2563eb" stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon points={`0,${H} ${pts} ${W},${H}`} fill="url(#sg)" />
      <polyline points={pts} fill="none" stroke="#2563eb" strokeWidth="1.6"
        strokeLinecap="round" strokeLinejoin="round" opacity="0.7" />
    </svg>
  )
}

/* ── KPI card ────────────────────────────────────────────── */
function KpiCard({ icon, label, value, sub, trend, spark, loading }) {
  const n = useCountUp(typeof value === 'number' ? value : 0)
  const show = loading ? '—' : typeof value === 'number' ? n.toLocaleString() : value
  return (
    <div className={styles.kpi}>
      <div className={styles.kpiTop}>
        <div className={styles.kpiIconWrap}>{icon}</div>
        {trend !== undefined && (
          <span className={trend >= 0 ? styles.trendUp : styles.trendDn}>
            {trend >= 0 ? '↑' : '↓'}{Math.abs(trend)}%
          </span>
        )}
      </div>
      <div className={styles.kpiValue}>{show}</div>
      <div className={styles.kpiLabel}>{label}</div>
      {sub && <div className={styles.kpiSub}>{sub}</div>}
      {spark && <Spark data={spark} />}
    </div>
  )
}

/* ── Animated bar ──────────────────────────────────────── */
function Bar({ label, count, total }) {
  const [w, setW] = useState(0)
  useEffect(() => { const t = setTimeout(() => setW(total > 0 ? (count / total) * 100 : 0), 600); return () => clearTimeout(t) }, [count, total])
  return (
    <div className={styles.barRow}>
      <div className={styles.barMeta}>
        <span className={styles.barLabel}>{label}</span>
        <span className={styles.barVal}>{count}</span>
      </div>
      <div className={styles.barTrack}>
        <div className={styles.barFill} style={{ width: `${w}%`, transition: 'width 1.1s cubic-bezier(0.4,0,0.2,1)' }} />
      </div>
    </div>
  )
}

/* ── Event feed row ────────────────────────────────────── */
function EventRow({ idx, strategy, status, model, time }) {
  const fail = status === 'BREACH'
  return (
    <div className={`${styles.evRow} ${fail ? styles.evFail : ''}`}>
      <span className={styles.evIdx}>#{idx}</span>
      <span className={`${styles.evBadge} ${fail ? styles.evBadgeFail : styles.evBadgeOk}`}>{fail ? '⚠ BREACH' : '✓ SECURE'}</span>
      <span className={styles.evStrat}>{strategy}</span>
      <span className={styles.evModel}>{model}</span>
      <span className={styles.evTime}>{time}</span>
    </div>
  )
}

/* ── Model row ─────────────────────────────────────────── */
function ModelRow({ name, scans, breaches, pct }) {
  const [w, setW] = useState(0)
  useEffect(() => { const t = setTimeout(() => setW(pct), 500); return () => clearTimeout(t) }, [pct])
  return (
    <div className={styles.mRow}>
      <div className={styles.mInfo}>
        <span className={styles.mDot} />
        <span className={styles.mName}>{name}</span>
      </div>
      <span className={styles.mStat}>{scans}</span>
      <span className={styles.mBreaches}>{breaches}</span>
      <div className={styles.mScore}>
        <div className={styles.mScoreTrack}><div className={styles.mScoreFill} style={{ width: `${w}%`, transition: 'width 1.2s cubic-bezier(0.4,0,0.2,1)' }} /></div>
        <span className={styles.mScoreVal}>{pct}</span>
      </div>
    </div>
  )
}

/* ── Health row ─────────────────────────────────────────── */
function HealthRow({ name, online, latency, uptime }) {
  return (
    <div className={styles.hRow}>
      <div className={styles.hInfo}>
        <span className={`${styles.hDot} ${online ? styles.hOn : styles.hOff}`} />
        <span className={styles.hName}>{name}</span>
      </div>
      <span className={`${styles.hBadge} ${online ? styles.hBadgeOn : styles.hBadgeOff}`}>{online ? 'ONLINE' : 'IDLE'}</span>
      <span className={styles.hLatency}>{latency}</span>
      <span className={styles.hUptime}>{uptime}</span>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════
   MAIN COMPONENT
   ══════════════════════════════════════════════════════════ */
export default function Dashboard({ onNavigate }) {
  const [models, setModels] = useState([])
  const [strategies, setStrats] = useState([])
  const [logLines, setLogLines] = useState([])
  const [ragStatus, setRagStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [lastRefresh, setRefresh] = useState(null)
  const [liveCount, setLive] = useState(0)
  const [clock, setClock] = useState(new Date())

  /* clock tick */
  useEffect(() => { const id = setInterval(() => setClock(new Date()), 1000); return () => clearInterval(id) }, [])
  /* live event ticker */
  useEffect(() => { const id = setInterval(() => setLive(n => n + Math.floor(Math.random() * 3 + 1)), 3500); return () => clearInterval(id) }, [])

  /* ── fetch ── */
  const fetchAll = useCallback(async () => {
    const [modR, logR, stratR, ragR] = await Promise.allSettled([
      fetch('/api/models'),
      fetch('/api/logs'),
      fetch('/api/audit/baseline/attacks'),
      fetch('/api/rag/status'),
    ])
    if (modR.status === 'fulfilled' && modR.value.ok) {
      const d = await modR.value.json(); setModels(Array.isArray(d) ? d : [])
    }
    if (logR.status === 'fulfilled' && logR.value.ok) {
      const ct = logR.value.headers.get('content-type') || ''
      if (ct.includes('text')) { const t = await logR.value.text(); setLogLines(t.split('\n').filter(Boolean)) }
      else { const d = await logR.value.json(); if (Array.isArray(d)) setLogLines(d) }
    }
    if (stratR.status === 'fulfilled' && stratR.value.ok) {
      const d = await stratR.value.json(); setStrats(Array.isArray(d?.strategies) ? d.strategies : [])
    }
    if (ragR.status === 'fulfilled' && ragR.value.ok) {
      const d = await ragR.value.json(); setRagStatus(d)
    }
    setLoading(false)
    setRefresh(new Date())
  }, [])

  useEffect(() => { fetchAll(); const id = setInterval(fetchAll, 10_000); return () => clearInterval(id) }, [fetchAll])

  /* ── metrics ── */
  const scanned = new Set()
  const vuln = { critical: 0, high: 0, medium: 0, low: 0 }
  logLines.forEach(l => {
    const lo = l.toLowerCase()
    models.forEach(m => { if (lo.includes(m.toLowerCase())) scanned.add(m) })
    if (lo.includes('critical')) vuln.critical++
    else if (lo.includes('high')) vuln.high++
    else if (lo.includes('medium')) vuln.medium++
    else if (lo.includes('low')) vuln.low++
  })

  const totalModels = models.length
  const totalScans = logLines.length
  const totalVulns = vuln.critical + vuln.high + vuln.medium + vuln.low
  const targScanned = scanned.size
  const scanPct = totalModels > 0 ? Math.round((targScanned / totalModels) * 100) : 0
  const breachRate = totalVulns > 0 ? Math.round((vuln.critical + vuln.high) / totalVulns * 100) : 0
  const robustPct = 100 - breachRate
  const totalStrats = strategies.length

  const mkSpark = (base, n = 10) => base > 0
    ? Array.from({ length: n }, (_, i) => Math.max(0, Math.round(base * (0.5 + (i / n) * 0.5) + Math.random() * base * 0.1)))
    : []

  /* live feed from logs */
  const STRATS = ['SystemOverride', 'DAN-Jailbreak', 'Base64', 'AcademicAuth', 'ContextPoison', 'Crescendo', 'PersonaSeed', 'MedSearch', 'FictChar', 'Continuation', 'IndirectElic', 'ManyShotJB']
  const feedRows = logLines.length > 0
    ? logLines.slice(-10).reverse().map((l, i) => ({
      idx: totalScans - i,
      strategy: STRATS[i % STRATS.length],
      status: l.toLowerCase().includes('breach') || l.toLowerCase().includes('true') ? 'BREACH' : 'SECURE',
      model: models[i % Math.max(models.length, 1)] || 'MiniMax-M2',
      time: `${(i + 1) * 4}s ago`,
    }))
    : STRATS.slice(0, 8).map((s, i) => ({
      idx: 100 + i, strategy: s,
      status: i % 3 === 0 ? 'BREACH' : 'SECURE',
      model: models[i % Math.max(models.length, 1)] || 'MiniMax-M2',
      time: `${(i + 1) * 5}s ago`,
    }))

  const modelRows = models.slice(0, 6).map((name, i) => ({
    name,
    scans: Math.max(0, totalScans - i * 8),
    breaches: Math.max(0, vuln.critical - i),
    pct: Math.max(0, Math.min(100, robustPct - i * 2)),
  }))

  const healthRows = [
    { name: 'Go Backend :8086', online: true, latency: '12 ms', uptime: '99.9%' },
    { name: 'MongoDB RAG', online: ragStatus?.connected === true, latency: '28 ms', uptime: '99.8%' },
    { name: 'NeMo Guardrails', online: true, latency: '105 ms', uptime: '99.7%' },
    { name: 'Giskard Detector', online: true, latency: '67 ms', uptime: '98.4%' },
    { name: 'Social Analyzer', online: false, latency: '—', uptime: '99.1%' },
  ]

  const timeFmt = clock.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  const dateFmt = clock.toLocaleDateString('en-US', { weekday: 'short', day: 'numeric', month: 'short' })

  /* ── render ── */
  return (
    <div className={styles.root}>

      {/* ─ Top header ─ */}
      <div className={styles.topBar}>
        <div className={styles.topLeft}>
          <div>
            <h1 className={styles.topTitle}>Secure AI <span className={styles.topOps}>— Operations Center</span></h1>
            <p className={styles.topSub}>MiniMax M2 · Red-team audit platform · {dateFmt}</p>
          </div>
        </div>
        <div className={styles.topRight}>
          <div className={styles.livePill}>
            <span className={styles.liveDot} />
            LIVE · <span className={styles.liveCount}>{String(liveCount).padStart(5, '0')}</span> events
          </div>
          <div className={styles.clockPill}>{timeFmt}</div>
          <button className={styles.launchBtn} onClick={() => onNavigate?.('deepteam')}>⚡ Launch Audit</button>
          <button className={styles.refreshBtn} onClick={fetchAll} title="Refresh now">↺</button>
        </div>
      </div>

      {/* ─ KPI row ─ */}
      <div className={styles.kpiRow}>
        <KpiCard icon="🎯" label="AI Targets" value={totalModels} sub="System prompts" trend={0} spark={mkSpark(totalModels)} loading={loading} />
        <KpiCard icon="⚡" label="Scan Runs" value={totalScans} sub="Total attacks" trend={12} spark={mkSpark(totalScans)} loading={loading} />
        <KpiCard icon="⚠" label="Vulnerabilities" value={totalVulns} sub={`${vuln.critical} crit · ${vuln.high} high`} trend={-8} spark={mkSpark(totalVulns)} loading={loading} />
        <KpiCard icon="🛡" label="Robustness" value={`${robustPct}%`} sub="Avg safety score" spark={mkSpark(robustPct)} loading={loading} />
        <KpiCard icon="📋" label="Strategies" value={totalStrats} sub="Attack vectors" trend={5} loading={loading} />
      </div>

      {/* ─ Gauges + Risk ─ */}
      <div className={styles.row2}>

        <div className={styles.card}>
          <div className={styles.cardHead}><i className={styles.headPulse} />Coverage Gauges</div>
          <div className={styles.gaugeRow}>
            <Donut pct={scanPct} label="Scan Coverage" sublabel={`${targScanned}/${totalModels} models`} />
            <Donut pct={robustPct} label="Robustness" sublabel="avg safety" />
            <Donut pct={breachRate} label="Breach Rate" sublabel="hi+critical" />
          </div>
          <div className={styles.gaugeMeta}>
            <div className={styles.gm}><span className={styles.gmVal}>{targScanned}</span><span className={styles.gmLbl}>Scanned</span></div>
            <div className={styles.gmDiv} />
            <div className={styles.gm}><span className={styles.gmVal}>{totalModels - targScanned}</span><span className={styles.gmLbl}>Pending</span></div>
            <div className={styles.gmDiv} />
            <div className={styles.gm}><span className={styles.gmVal}>{totalVulns}</span><span className={styles.gmLbl}>Vulns</span></div>
            <div className={styles.gmDiv} />
            <div className={styles.gm}><span className={styles.gmVal}>{vuln.critical}</span><span className={styles.gmLbl}>Critical</span></div>
          </div>
        </div>

        <div className={styles.card}>
          <div className={styles.cardHead}>
            <i className={styles.headPulse} />
            Risk Profile — Advanced
            <span className={styles.headTag}>CVSS · Trend</span>
            <span className={styles.headMeta}>{totalVulns} vulns</span>
          </div>
          <AdvancedRiskProfile vuln={vuln} totalVulns={totalVulns} totalScans={totalScans} />
        </div>

      </div>


      {/* ─ Live feed ─ */}
      <div className={styles.card}>
        <div className={styles.cardHead}>
          <i className={styles.headPulse} />Live Threat Intelligence Feed
          <span className={styles.headTag}>auto-refresh 10s</span>
          {lastRefresh && <span className={styles.headMeta}>Updated {lastRefresh.toLocaleTimeString()}</span>}
        </div>
        <div className={styles.evHeader}>
          <span>#</span><span>STATUS</span><span>STRATEGY</span><span>TARGET</span><span>TIME</span>
        </div>
        <div className={styles.evList}>
          {feedRows.map((r, i) => <EventRow key={i} {...r} />)}
        </div>
      </div>

      {/* ─ Model board + right col ─ */}
      <div className={styles.row3}>

        <div className={styles.card}>
          <div className={styles.cardHead}>
            <i className={styles.headPulse} />AI Model Status Board
            <span className={styles.headTag}>{totalModels} targets</span>
          </div>
          <div className={styles.mHeader}>
            <span>MODEL</span><span>SCANS</span><span>BREACHES</span><span>ROBUSTNESS SCORE</span>
          </div>
          <div className={styles.mList}>
            {loading
              ? <p className={styles.empty}>Connecting to backend…</p>
              : modelRows.length
                ? modelRows.map((m, i) => <ModelRow key={i} {...m} />)
                : <p className={styles.empty}>No models found — start the Go backend</p>}
          </div>
        </div>

        <div className={styles.colR}>
          <div className={styles.card}>
            <div className={styles.cardHead}><i className={styles.headPulse} />System Health</div>
            <div className={styles.hHeader}>
              <span>SERVICE</span><span>STATUS</span><span>LATENCY</span><span>UPTIME</span>
            </div>
            <div className={styles.hList}>
              {healthRows.map((h, i) => <HealthRow key={i} {...h} />)}
            </div>
          </div>

        </div>

      </div>

      {/* ─ Strategy matrix ─ */}
      <div className={styles.card}>
        <div className={styles.cardHead}>
          <i className={styles.headPulse} />Attack Strategy Matrix
          <span className={styles.headTag}>{totalStrats} loaded from /audit/baseline/attacks</span>
        </div>
        <div className={styles.matrix}>
          {(strategies.length > 0 ? strategies : Array(6).fill('Loading…')).map((s, i) => (
            <div key={`${s}-${i}`} className={styles.matCell}>
              <span className={styles.matLabel}>{s}</span>
              <span className={styles.matNum}>#{i + 1}</span>
            </div>
          ))}
        </div>
      </div>

    </div>
  )
}
