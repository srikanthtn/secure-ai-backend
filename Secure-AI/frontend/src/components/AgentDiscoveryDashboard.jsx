/**
 * =================================================================================
 * PROJECT:     Secure AI System
 * FILE:        AgentDiscoveryDashboard.jsx
 * AUTHOR NAME : DINESH KUMAR G M
 * DESCRIPTION: Premium dashboard for AI Agent Architecture Discovery.
 *              Displays inventory, risks, and architecture graph.
 * ======================================================
 */

import { useState, useEffect, useCallback } from 'react'
import {
    Shield, Activity, Share2, Search, Zap, AlertTriangle,
    Database, Cpu, Clock, RefreshCw, Layers, ChevronRight, Info,
    Radar, Loader2, CheckCircle2
} from 'lucide-react'
import styles from './AgentDiscoveryDashboard.module.css'

// Discovery API endpoint (proxied via Vite)
const DISCOVERY_API = '/api-discovery/agents'

export default function AgentDiscoveryDashboard() {
    const [report, setReport] = useState(null)
    const [loading, setLoading] = useState(true)
    const [scanning, setScanning] = useState(false)
    const [provider, setProvider] = useState('AWS')
    const [activeView, setActiveView] = useState('inventory') // inventory, graph, risks

    // AWS Credentials
    const [awsAccessKey, setAwsAccessKey] = useState('')
    const [awsSecretKey, setAwsSecretKey] = useState('')
    const [awsRegion, setAwsRegion] = useState('us-east-1')
    const [showCreds, setShowCreds] = useState(true)

    // GCP Credentials
    const [gcpProject, setGcpProject] = useState('')
    const [gcpServiceAccount, setGcpServiceAccount] = useState('')

    // Graph view state (must be here — cannot be after any early return)
    const [graphMode, setGraphMode] = useState('infra')   // 'infra' | 'code'
    const [hoveredNode, setHoveredNode] = useState(null)
    const [scanningStep, setScanningStep] = useState(0)

    const scanSteps = [
        "INITIALIZING CLOUD CONNECTORS",
        "ENUMERATING WORKLOADS & SECURITY GROUPS",
        "DETECTING AGENT FRAMEWORKS (LANGCHAIN/OLLAMA)",
        "ANALYZING INTERACTION CHAINS",
        "BUILDING ARCHITECTURE GRAPH"
    ]


    // Fetch the latest report
    const fetchReport = useCallback(async () => {
        try {
            // Check status first
            const statusRes = await fetch(`${DISCOVERY_API}/status`)
            let isScanningNow = false
            if (statusRes.ok) {
                const statusData = await statusRes.json()
                isScanningNow = statusData.is_scanning
                // Strictly update scanning state based on backend status
                setScanning(isScanningNow)
            }

            const res = await fetch(`${DISCOVERY_API}/report`)
            if (res.ok) {
                const data = await res.json()
                setReport(data)

                // CRITICAL: Only stop the scanning overlay if the BACKEND says it's finished.
                // This prevents old/cached reports from turning off the processing modal too early.
                if (!isScanningNow) {
                    setScanning(false)
                }
            }
        } catch (err) {
            console.error('Failed to fetch discovery report:', err)
        } finally {
            setLoading(false)
        }
    }, [])

    useEffect(() => {
        fetchReport()
        const interval = setInterval(fetchReport, 3000)
        return () => clearInterval(interval)
    }, [fetchReport])

    // Update scanning step periodically while scanning
    useEffect(() => {
        let stepInterval
        if (scanning) {
            setScanningStep(0)
            stepInterval = setInterval(() => {
                setScanningStep(prev => (prev < scanSteps.length - 1 ? prev + 1 : prev))
            }, 4000)
        } else {
            setScanningStep(0)
        }
        return () => clearInterval(stepInterval)
    }, [scanning])

    // Trigger a new scan
    const startScan = async () => {
        if (scanning) return

        setScanning(true)
        try {
            const bodyData = {
                provider: provider,
                log_hours: 24
            }

            if (provider === 'AWS') {
                bodyData.aws_region = awsRegion
                bodyData.aws_access_key = awsAccessKey
                bodyData.aws_secret_key = awsSecretKey
            } else if (provider === 'GCP') {
                bodyData.gcp_project = gcpProject
                bodyData.gcp_service_account = gcpServiceAccount
            }

            const res = await fetch(`${DISCOVERY_API}/scan`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(bodyData)
            })

            if (res.ok) {
                const data = await res.json()
                if (data.status === 'completed' || data.status === 'accepted') {
                    setShowCreds(false)
                    fetchReport()
                } else {
                    setScanning(false)
                    alert('Scan Error: ' + data.message)
                }
            } else {
                const errText = await res.text()
                throw new Error(errText || `Server returned ${res.status}`)
            }
        } catch (err) {
            setScanning(false)
            alert('Error triggering scan: ' + err.message)
        }
    }

    // Remove old Mermaid logic — using SVG canvas instead


    if (loading && !report) {
        return (
            <div className={styles.loadingOverlay}>
                <div className={styles.spinner}></div>
                <div style={{ marginTop: 16, fontWeight: 700 }}>INITIALIZING DISCOVERY ENGINE...</div>
            </div>
        )
    }

    const { scan_metadata, agent_inventory, risk_findings, overall_risk_score, executive_summary } = report || {}

    // ── SVG Graph Layout Engine ──────────────────────────────────────────────
    const buildInfraGraph = (arch, inventory) => {
        const H = 410 // Internal layout height (fits in 480 viewBox)
        const COL_X = [110, 310, 510, 690]
        const COLOR = {
            agent: '#6366f1', tool: '#06b6d4', data_source: '#10b981',
            external_api: '#ef4444', framework: '#8b5cf6',
            vector_store: '#f59e0b', cloud_service: '#3b82f6',
        }
        const ICON = { agent: '🤖', tool: '⚙️', data_source: '🗄️', external_api: '🌐' }
        const RUNTIME_ICON = {
            Lambda: 'λ', ECS: '📦', EKS: '⎈', SageMaker: '🧠', EC2: '🖥️',
            CloudRun: '☁', GKEPod: '⎈', AppEngine: '🚀', Default: '◆'
        }

        // Use arch.nodes if available and meaningful, else build from inventory
        let rawNodes = (arch?.nodes || [])
        if (rawNodes.length === 0 && inventory?.length > 0) {
            rawNodes = inventory.map(a => ({
                id: a.agent_id || a.name,
                label: a.name,
                type: 'agent',
                color: '#6366f1',
                runtime: a.runtime,
                risk_level: a.risk_level,
            }))
        }

        // Synthesize tool/data-source nodes from agent.tools & agent.data_sources
        const extraNodes = []
        const extraEdges = []
        if (inventory?.length > 0) {
            const toolsSeen = new Set()
            const sourcesSeen = new Set()
            inventory.forEach(agent => {
                const agentNodeId = agent.agent_id || agent.name
                    ; (agent.tools || []).forEach(t => {
                        const tid = `tool:${t.tool_name || t}`
                        if (!toolsSeen.has(tid)) {
                            toolsSeen.add(tid)
                            extraNodes.push({ id: tid, label: t.tool_name || t, type: 'tool', color: '#06b6d4' })
                        }
                        extraEdges.push({ source: agentNodeId, target: tid, relation: 'uses' })
                    })
                    ; (agent.data_sources || []).slice(0, 3).forEach(ds => {
                        const did = `ds:${ds}`.slice(0, 36)
                        if (!sourcesSeen.has(did)) {
                            sourcesSeen.add(did)
                            extraNodes.push({ id: did, label: ds, type: 'data_source', color: '#10b981' })
                        }
                        extraEdges.push({ source: agentNodeId, target: did, relation: 'accesses' })
                    })
            })
        }

        const allNodes = [...rawNodes, ...extraNodes]
        const allEdges = [...(arch?.edges || []), ...extraEdges]

        // Group by column
        const COL_MAP = { agent: 0, tool: 1, data_source: 2, external_api: 3 }
        const cols = { 0: [], 1: [], 2: [], 3: [] }
        allNodes.forEach(n => {
            const col = COL_MAP[n.type] ?? 1
            cols[col].push(n)
        })

        const positioned = []
        const posMap = {}
        Object.entries(cols).forEach(([col, nodes]) => {
            const x = COL_X[+col]
            const count = nodes.length
            // For large counts (>10), use 2 sub-columns
            if (count > 8 && +col === 0) {
                const half = Math.ceil(count / 2)
                nodes.forEach((n, i) => {
                    const subCol = i < half ? -30 : 30
                    const idx = i < half ? i : i - half
                    const step = H / (Math.ceil(count / 2) + 1)
                    const icon = RUNTIME_ICON[n.runtime] || ICON[n.type] || '●'
                    const p = { ...n, x: x + subCol, y: step * (idx + 1), color: n.color || COLOR[n.type] || '#64748b', icon, r: 22 }
                    positioned.push(p)
                    posMap[n.id] = p
                })
            } else {
                const step = H / (count + 1)
                nodes.forEach((n, i) => {
                    const icon = RUNTIME_ICON[n.runtime] || ICON[n.type] || '●'
                    const p = { ...n, x, y: step * (i + 1), color: n.color || COLOR[n.type] || '#64748b', icon, r: n.type === 'agent' ? 24 : 20 }
                    positioned.push(p)
                    posMap[n.id] = p
                })
            }
        })

        const edges = allEdges.map(e => {
            const src = posMap[e.source]
            const tgt = posMap[e.target]
            if (!src || !tgt) return null
            return { ...e, sx: src.x, sy: src.y, tx: tgt.x, ty: tgt.y, color: src.color || '#6366f1' }
        }).filter(Boolean)

        return { nodes: positioned, edges, posMap }
    }

    const buildCodeGraph = (arch, inventory) => {
        const H = 410
        const CATEGORY_COLOR = {
            ai_framework: '#8b5cf6', llm: '#06b6d4', vector_db: '#10b981',
            storage: '#f59e0b', database: '#3b82f6', cache: '#ec4899',
            queue: '#84cc16', external_api: '#ef4444', observability: '#a78bfa',
            code_resource: '#FF9F43',
        }
        const CATEGORY_ICON = {
            ai_framework: '🧠', llm: '💬', vector_db: '📐', storage: '🪣',
            database: '🗄️', cache: '⚡', queue: '📨', external_api: '🌐',
            observability: '👁️', code_resource: '📦'
        }

        // Agent nodes from arch or inventory
        const agentNodes = (arch?.nodes || []).filter(n => n.type === 'agent')
        if (agentNodes.length === 0 && inventory?.length > 0) {
            inventory.forEach((a, i) => agentNodes.push({ id: a.agent_id || a.name, label: a.name, type: 'agent' }))
        }

        let codeNodes = arch?.code_nodes || []
        // If no code_nodes, synthesize from agent.code_analysis
        if (codeNodes.length === 0 && inventory?.length > 0) {
            const seen = new Set()
            inventory.forEach(agent => {
                const ca = agent.code_analysis
                if (!ca) return
                    ; (ca.imports_found || []).forEach(imp => {
                        const nid = `lib:${imp.library_name.toLowerCase().replace(/\s/g, '_')}`
                        if (!seen.has(nid)) {
                            seen.add(nid)
                            codeNodes.push({
                                id: nid, label: imp.library_name,
                                type: `code_${imp.category}`,
                                category: imp.category, location: imp.location,
                                color: CATEGORY_COLOR[imp.category] || '#94a3b8'
                            })
                        }
                    })
            })
        }

        const internalNodes = codeNodes.filter(n => n.location === 'internal_cloud' || n.resource_type)
        const externalNodes = codeNodes.filter(n => n.location === 'external' && !n.resource_type)
        const leftX = 130, centreX = 390, rightX = 655
        const positioned = []
        const posMap = {}

        const agentStep = H / (agentNodes.length + 1)
        agentNodes.forEach((n, i) => {
            const p = { ...n, x: centreX, y: agentStep * (i + 1), color: '#6366f1', icon: '🤖', r: 26 }
            positioned.push(p); posMap[n.id] = p
        })
        const intStep = H / (internalNodes.length + 1)
        internalNodes.forEach((n, i) => {
            const cat = (n.type || '').replace('code_', '')
            const p = { ...n, x: leftX, y: intStep * (i + 1), color: CATEGORY_COLOR[cat] || '#43D399', icon: CATEGORY_ICON[cat] || '☁', r: 19, isInternal: true }
            positioned.push(p); posMap[n.id] = p
        })
        const extStep = H / (externalNodes.length + 1)
        externalNodes.forEach((n, i) => {
            const cat = (n.type || '').replace('code_', '')
            const p = { ...n, x: rightX, y: extStep * (i + 1), color: CATEGORY_COLOR[cat] || '#ef4444', icon: CATEGORY_ICON[cat] || '🌐', r: 19, isInternal: false }
            positioned.push(p); posMap[n.id] = p
        })

        // Build edges from code_edges or synthesize from inventory
        let rawEdges = arch?.code_edges || []
        if (rawEdges.length === 0 && inventory?.length > 0) {
            inventory.forEach(agent => {
                const agId = agent.agent_id || agent.name
                    ; (agent.code_analysis?.imports_found || []).forEach(imp => {
                        const nid = `lib:${imp.library_name.toLowerCase().replace(/\s/g, '_')}`
                        rawEdges.push({ source: agId, target: nid, relation: 'imports' })
                    })
            })
        }

        const edges = rawEdges.map(e => {
            const src = posMap[e.source]
            const tgt = posMap[e.target]
            if (!src || !tgt) return null
            return { ...e, sx: src.x, sy: src.y, tx: tgt.x, ty: tgt.y, color: tgt.color || '#6366f1', dashed: true }
        }).filter(Boolean)

        return { nodes: positioned, edges, posMap }
    }

    // ── SVG edge path (cubic bezier)
    const edgePath = (sx, sy, tx, ty) => {
        const dist = Math.abs(tx - sx) * 0.45
        return `M${sx},${sy} C${sx + dist},${sy} ${tx - dist},${ty} ${tx},${ty}`
    }

    // ── The Graph Canvas (SVG) ──────────────────────────────────────────────
    const GraphCanvas = ({ arch, inventory }) => {
        const data = graphMode === 'infra'
            ? buildInfraGraph(arch, inventory)
            : buildCodeGraph(arch, inventory)
        const { nodes, edges } = data
        const svgH = Math.max(520, nodes.length * 36)

        if (!nodes.length) {
            return (
                <div style={{ padding: '48px 32px', textAlign: 'center' }}>
                    <Share2 size={40} style={{ marginBottom: 14, color: '#6366f1', opacity: 0.5 }} />
                    <div style={{ fontSize: 13, fontWeight: 700, color: '#475569', marginBottom: 8 }}>
                        {graphMode === 'code' ? 'No code import data yet' : 'No topology data yet'}
                    </div>
                    <div style={{ fontSize: 11, color: '#334155' }}>
                        {graphMode === 'code'
                            ? 'Run a DEMO scan to see code import analysis → libraries, S3 buckets, DB connections'
                            : 'Run a scan first to populate the infrastructure graph'}
                    </div>
                </div>
            )
        }

        return (
            <div style={{ position: 'relative', width: '100%' }}>
                {/* Sub-mode toggles */}
                <div style={{ display: 'flex', gap: 8, marginBottom: 12, alignItems: 'center', flexWrap: 'wrap' }}>
                    <span style={{ fontSize: 10, color: '#475569', fontWeight: 700, fontFamily: 'monospace', letterSpacing: '0.08em' }}>VIEW:</span>
                    {[{ id: 'infra', label: '☁ Infrastructure', tip: 'Agents → tools → data sources' },
                    { id: 'code', label: '🔗 Code Imports', tip: 'Source code import analysis' }].map(m => (
                        <button key={m.id} onClick={() => setGraphMode(m.id)}
                            title={m.tip}
                            style={{
                                padding: '4px 12px', borderRadius: 6, border: 'none', cursor: 'pointer',
                                fontSize: 10, fontWeight: 800, letterSpacing: '0.06em',
                                background: graphMode === m.id ? 'rgba(99,102,241,0.2)' : 'rgba(255,255,255,0.04)',
                                color: graphMode === m.id ? '#818cf8' : '#475569',
                                borderBottom: graphMode === m.id ? '2px solid #6366f1' : '2px solid transparent',
                                transition: 'all 0.15s',
                            }}>{m.label}</button>
                    ))}
                    <div style={{ marginLeft: 'auto', fontSize: 10, color: '#334155', fontFamily: 'monospace' }}>
                        {nodes.length} nodes · {edges.length} edges
                    </div>
                </div>

                {/* SVG Canvas */}
                <div style={{ position: 'relative', overflowX: 'auto', borderRadius: 12, background: 'rgba(2,4,9,0.6)', border: '1px solid #1e293b', padding: 8 }}>
                    <svg viewBox="0 0 780 480" width="100%" style={{ minWidth: 600, display: 'block', height: 'auto' }}>
                        <defs>
                            <marker id="arrowInfra" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto">
                                <polygon points="0 0, 8 3, 0 6" fill="rgba(99,102,241,0.6)" />
                            </marker>
                            <marker id="arrowCode" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto">
                                <polygon points="0 0, 8 3, 0 6" fill="rgba(139,92,246,0.7)" />
                            </marker>
                            <filter id="glow">
                                <feGaussianBlur stdDeviation="3" result="blur" />
                                <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
                            </filter>
                            {/* Column zone backgrounds */}
                            {graphMode === 'infra' ? (
                                <>
                                    <rect x="50" y="10" width="120" height="460" rx="10" fill="rgba(99,102,241,0.04)" />
                                    <rect x="220" y="10" width="120" height="460" rx="10" fill="rgba(6,182,212,0.04)" />
                                    <rect x="420" y="10" width="120" height="460" rx="10" fill="rgba(16,185,129,0.04)" />
                                    <rect x="610" y="10" width="120" height="460" rx="10" fill="rgba(239,68,68,0.04)" />
                                </>
                            ) : (
                                <>
                                    <rect x="30" y="10" width="220" height="460" rx="10" fill="rgba(6,182,212,0.04)" />
                                    <rect x="280" y="10" width="220" height="460" rx="10" fill="rgba(99,102,241,0.05)" />
                                    <rect x="530" y="10" width="220" height="460" rx="10" fill="rgba(239,68,68,0.04)" />
                                </>
                            )}
                        </defs>

                        {/* Column labels */}
                        {graphMode === 'infra' ? (
                            [['AGENTS', '#6366f1', 110], ['TOOLS/LIBS', '#06b6d4', 280], ['DATA STORES', '#10b981', 480], ['EXTERNAL APIs', '#ef4444', 670]].map(([lbl, col, x]) => (
                                <text key={lbl} x={x} y={22} textAnchor="middle" fontSize="8" fill={col} fontFamily="monospace" fontWeight="800" letterSpacing="1" opacity="0.7">{lbl}</text>
                            ))
                        ) : (
                            [['☁ INTERNAL CLOUD', '#06b6d4', 140], ['AGENTS', '#6366f1', 390], ['🌐 EXTERNAL', '#ef4444', 650]].map(([lbl, col, x]) => (
                                <text key={lbl} x={x} y={22} textAnchor="middle" fontSize="8" fill={col} fontFamily="monospace" fontWeight="800" letterSpacing="1" opacity="0.7">{lbl}</text>
                            ))
                        )}

                        {/* Edges */}
                        {edges.map((e, i) => (
                            <g key={i}>
                                <path
                                    d={edgePath(e.sx, e.sy, e.tx, e.ty)}
                                    fill="none"
                                    stroke={e.color || '#6366f1'}
                                    strokeWidth={1.5}
                                    strokeOpacity={0.35}
                                    strokeDasharray={e.dashed ? '5 4' : 'none'}
                                    markerEnd={e.dashed ? 'url(#arrowCode)' : 'url(#arrowInfra)'}
                                />
                                {/* Relation label on edge midpoint */}
                                {e.relation && e.relation !== 'imports' && (
                                    <text
                                        x={(e.sx + e.tx) / 2}
                                        y={(e.sy + e.ty) / 2 - 4}
                                        textAnchor="middle"
                                        fontSize="7"
                                        fill={e.color || '#6366f1'}
                                        fontFamily="monospace"
                                        opacity="0.6"
                                    >{e.relation}</text>
                                )}
                            </g>
                        ))}

                        {/* Nodes */}
                        {nodes.map((n, i) => {
                            const isHov = hoveredNode === n.id
                            return (
                                <g key={n.id || i}
                                    onMouseEnter={() => setHoveredNode(n.id)}
                                    onMouseLeave={() => setHoveredNode(null)}
                                    style={{ cursor: 'pointer' }}
                                >
                                    {/* Glow ring when hovered */}
                                    {isHov && (
                                        <circle cx={n.x} cy={n.y} r={n.r + 8}
                                            fill="none" stroke={n.color} strokeWidth={2}
                                            strokeOpacity={0.4} filter="url(#glow)" />
                                    )}
                                    {/* Circle bg */}
                                    <circle cx={n.x} cy={n.y} r={n.r}
                                        fill={`${n.color}22`}
                                        stroke={n.color}
                                        strokeWidth={isHov ? 2.5 : 1.5}
                                        strokeOpacity={isHov ? 1 : 0.7}
                                    />
                                    {/* Icon */}
                                    <text x={n.x} y={n.y + 1} textAnchor="middle" dominantBaseline="middle"
                                        fontSize={n.r > 22 ? 16 : 13}>
                                        {n.icon}
                                    </text>
                                    {/* Label below node */}
                                    <foreignObject
                                        x={n.x - 52} y={n.y + n.r + 4}
                                        width={104} height={32}
                                    >
                                        <div xmlns="http://www.w3.org/1999/xhtml"
                                            style={{
                                                fontSize: 9, textAlign: 'center', color: isHov ? '#fff' : '#94a3b8',
                                                fontWeight: 700, fontFamily: 'monospace', lineHeight: 1.2,
                                                wordBreak: 'break-word', letterSpacing: '0.02em',
                                            }}>
                                            {(n.label || '').slice(0, 28)}
                                        </div>
                                    </foreignObject>
                                    {/* Tooltip on hover */}
                                    {isHov && (
                                        <g>
                                            <rect
                                                x={n.x + n.r + 6} y={n.y - 28}
                                                width={160} height={56}
                                                rx={6} fill="#0a0f1f"
                                                stroke={n.color} strokeWidth={1}
                                            />
                                            <text x={n.x + n.r + 14} y={n.y - 14}
                                                fontSize="9" fill={n.color}
                                                fontFamily="monospace" fontWeight="800">
                                                {(n.type || '').replace('code_', '').toUpperCase()}
                                            </text>
                                            <text x={n.x + n.r + 14} y={n.y + 1}
                                                fontSize="9" fill="#cbd5e1"
                                                fontFamily="monospace">
                                                {(n.label || '').slice(0, 22)}
                                            </text>
                                            {n.location && (
                                                <text x={n.x + n.r + 14} y={n.y + 16}
                                                    fontSize="8" fill={n.location === 'external' ? '#f87171' : '#34d399'}
                                                    fontFamily="monospace">
                                                    {n.location === 'external' ? '🌐 External' : '☁ Internal Cloud'}
                                                </text>
                                            )}
                                        </g>
                                    )}
                                </g>
                            )
                        })}
                    </svg>
                </div>

                {/* Legend */}
                <div style={{ display: 'flex', gap: 10, marginTop: 10, flexWrap: 'wrap' }}>
                    {(graphMode === 'infra' ? [
                        { color: '#6366f1', label: '🤖 Agent' },
                        { color: '#06b6d4', label: '⚙️ Tool / Framework' },
                        { color: '#10b981', label: '🗄️ Data Store' },
                        { color: '#ef4444', label: '🌐 External API' },
                    ] : [
                        { color: '#8b5cf6', label: '🧠 AI Framework' },
                        { color: '#06b6d4', label: '💬 LLM Client' },
                        { color: '#10b981', label: '📐 Vector DB' },
                        { color: '#f59e0b', label: '🪣 Storage (S3/GCS)' },
                        { color: '#3b82f6', label: '🗄️ Database' },
                        { color: '#ef4444', label: '🌐 External API' },
                        { color: '#FF9F43', label: '📦 Resource Ref' },
                    ]).map(l => (
                        <div key={l.label} style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 10, color: '#64748b', fontFamily: 'monospace' }}>
                            <div style={{ width: 10, height: 10, borderRadius: '50%', background: l.color, flexShrink: 0 }} />
                            {l.label}
                        </div>
                    ))}
                    {graphMode === 'code' && (
                        <div style={{ marginLeft: 'auto', display: 'flex', gap: 14, fontSize: 10, color: '#475569', fontFamily: 'monospace' }}>
                            <span><span style={{ color: '#34d399' }}>━━</span> Internal Cloud</span>
                            <span><span style={{ color: '#f87171' }}>╌╌</span> External</span>
                        </div>
                    )}
                </div>
            </div>
        )
    }

    return (
        <div className={styles.container}>
            {/* ─── HEADER ─── */}
            <div className={styles.header}>
                <div className={styles.titleGroup}>
                    <h2>🛰 LIVE AGENT DISCOVERY</h2>
                    <div className={styles.subtitle}>Autonomous Architecture Mapping — Cloud Native</div>
                </div>

                <div className={styles.headerActions}>
                    <div className={styles.scanControls}>
                        <Search size={14} color="var(--primary)" />
                        <select
                            className={styles.providerSelect}
                            value={provider}
                            onChange={e => setProvider(e.target.value)}
                        >
                            <option value="AWS">AWS CLOUD (LIVE)</option>
                            <option value="GCP">GCP CLOUD (LIVE)</option>
                        </select>
                    </div>
                    <button
                        className={`btn-cyber ${showCreds ? 'btn-cyber-outline' : ''}`}
                        onClick={() => setShowCreds(!showCreds)}
                    >
                        <Shield size={16} />
                        <span>{showCreds ? 'HIDE CONFIG' : 'CONFIGURE ACCESS'}</span>
                    </button>
                </div>
            </div>
            {/* ─── STATS GRID ─── */}
            <div className={styles.statsGrid}>
                <div className={styles.statCard}>
                    <div className={styles.statLabel}>Agents Discovered</div>
                    <div className={styles.statValue}>{scan_metadata?.agents_found || 0}</div>
                    <div className={styles.agentMeta}><Cpu size={12} /> {scan_metadata?.workloads_scanned || 0} Workloads Scanned</div>
                </div>
                <div className={styles.statCard}>
                    <div className={styles.statLabel}>CLOUD INFRASTRUCTURE</div>
                    <div className={styles.statValue}>{scan_metadata?.workloads_scanned || 0}</div>
                    <div className={styles.agentMeta}>
                        <Layers size={12} style={{ marginRight: '4px' }} />
                        Active Cloud Services
                    </div>
                </div>
                <div className={styles.statCard}>
                    <div className={styles.statLabel}>Security Risk Score</div>
                    <div className={styles.statValue} style={{ color: overall_risk_score > 70 ? '#ef4444' : '#10b981' }}>
                        {overall_risk_score || 0}%
                    </div>
                    <div className={styles.agentMeta}><Shield size={12} /> {executive_summary?.slice(0, 30) || 'Systems analyzed'}...</div>
                </div>
                <div className={styles.statCard}>
                    <div className={styles.statLabel}>Critical Findings</div>
                    <div className={styles.statValue} style={{ color: '#ef4444' }}>
                        {risk_findings?.filter(f => f.severity === 'CRITICAL').length || 0}
                    </div>
                    <div className={styles.agentMeta}><AlertTriangle size={12} /> High-privilege access detected</div>
                </div>
                <div className={styles.statCard}>
                    <div className={styles.statLabel}>Tooling Diversity</div>
                    <div className={styles.statValue}>
                        {(report?.architecture?.nodes || []).filter(n => n.type === 'tool').length}
                    </div>
                    <div className={styles.agentMeta}><Share2 size={12} /> External API & Data integrations</div>
                </div>
            </div>

            {/* ─── MAIN CONTENT ─── */}
            <div className={styles.mainGrid}>
                {/* Left Panel: Inventory or Graph */}
                <div className={`${styles.panel} premium-card`}>
                    <div className="panel-header">
                        <div className="panel-title">
                            <div className="panel-title-dot"></div>
                            {activeView === 'graph' ? 'ARCHITECTURE TOPOLOGY' : 'AGENT INVENTORY'}
                        </div>
                        <div className={styles.headerActions}>
                            <button
                                className={`btn-cyber-ghost ${activeView === 'inventory' ? styles.active : ''}`}
                                style={{ height: 30, padding: '0 12px', fontSize: 10 }}
                                onClick={() => setActiveView('inventory')}
                            >
                                LIST
                            </button>
                            <button
                                className={`btn-cyber-ghost ${activeView === 'graph' ? styles.active : ''}`}
                                style={{ height: 30, padding: '0 12px', fontSize: 10 }}
                                onClick={() => setActiveView('graph')}
                            >
                                GRAPH
                            </button>
                        </div>
                    </div>

                    {activeView === 'graph' ? (
                        <div className={styles.graphContainer} style={{ padding: '16px 20px' }}>
                            <GraphCanvas arch={report?.architecture} inventory={agent_inventory} />
                        </div>
                    ) : (
                        <div className={styles.scrollArea}>
                            {agent_inventory && agent_inventory.length > 0 ? (
                                agent_inventory.map((agent, i) => (
                                    <div key={i} className={styles.agentItem}>
                                        <div className={styles.agentIcon}>
                                            <Activity size={20} />
                                        </div>
                                        <div className={styles.agentMain}>
                                            <div className={styles.agentName}>{agent.name}</div>
                                            <div className={styles.agentMeta}>
                                                <span className="badge badge-primary">{agent.runtime?.toUpperCase() || 'PYTHON'}</span>
                                                <span className="badge badge-success">{agent.framework?.toUpperCase() || 'LANGCHAIN'}</span>
                                                <span><Database size={10} /> {agent.data_sources?.length || 0} Data Sources</span>
                                            </div>
                                        </div>
                                        <div className={`${styles.riskBadge} ${styles['risk' + agent.risk_level]}`}>
                                            {agent.risk_level}
                                        </div>
                                        <ChevronRight size={14} style={{ marginLeft: 16, opacity: 0.5 }} />
                                    </div>
                                ))
                            ) : (
                                <div style={{ padding: 60, textAlign: 'center', opacity: 0.8 }}>
                                    {scan_metadata ? (
                                        <>
                                            <Layers size={48} style={{ marginBottom: 16, color: 'var(--primary)', opacity: 0.5 }} />
                                            <h3 style={{ fontSize: '18px', fontWeight: '700', marginBottom: '8px' }}>DISCOVERY SCAN COMPLETE</h3>
                                            <p style={{ fontSize: '13px', maxWidth: '400px', margin: '0 auto 20px' }}>
                                                Scanned <strong>{scan_metadata.workloads_scanned}</strong> total workloads across {provider}, but no active AI agents were identified.
                                            </p>

                                            {scan_metadata.service_breakdown && Object.keys(scan_metadata.service_breakdown).length > 0 && (
                                                <div style={{ display: 'flex', gap: '12px', justifyContent: 'center', flexWrap: 'wrap' }}>
                                                    {Object.entries(scan_metadata.service_breakdown).map(([type, count]) => (
                                                        <div key={type} className="badge" style={{ padding: '8px 12px', background: 'rgba(255,255,255,0.05)' }}>
                                                            <span style={{ fontWeight: 800, color: 'var(--primary)', marginRight: 6 }}>{count}</span>
                                                            {type}
                                                        </div>
                                                    ))}
                                                </div>
                                            )}
                                        </>
                                    ) : (
                                        <>
                                            <Shield size={48} style={{ marginBottom: 16, color: 'var(--primary)', opacity: 0.5 }} />
                                            <h3 style={{ fontSize: '16px', fontWeight: '700', marginBottom: '8px' }}>READY FOR DISCOVERY</h3>
                                            <p style={{ fontSize: '13px', maxWidth: '300px', margin: '0 auto' }}>
                                                Provide your cloud credentials on the right to perform a real-time agent discovery scan.
                                            </p>
                                        </>
                                    )}
                                </div>
                            )}
                        </div>
                    )}
                </div>

                {/* Right Column: Config & Risk Findings */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>

                    {/* ─── CREDENTIALS BOX (Dynamic Gateway Configuration) ─── */}
                    {showCreds && (
                        <div className={`${styles.findingCard} premium-card`} style={{
                            border: '1.5px solid var(--primary)',
                            animation: 'fadeInRight 0.4s cubic-bezier(0.16, 1, 0.3, 1)',
                            padding: '24px',
                            background: 'var(--bg-panel)'
                        }}>
                            <div className={styles.findingHeader} style={{ marginBottom: '20px' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                    <div className="panel-title-dot" />
                                    <div className={styles.findingCategory} style={{ fontSize: '13px', color: 'var(--primary)', letterSpacing: '0.05em' }}>
                                        {provider} GATEWAY CONFIG
                                    </div>
                                </div>
                                <span className="badge badge-warning" style={{ fontSize: '9px' }}>SSL/TLS</span>
                            </div>

                            {provider === 'AWS' && (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                                    <div>
                                        <label style={{ display: 'block', fontSize: '10px', fontWeight: '800', marginBottom: '6px', color: 'var(--text-dim)', textTransform: 'uppercase' }}>
                                            AWS ACCESS KEY ID
                                        </label>
                                        <input
                                            className="form-input"
                                            type="text"
                                            placeholder="AKIA..."
                                            value={awsAccessKey}
                                            onChange={e => setAwsAccessKey(e.target.value)}
                                            style={{ background: 'var(--bg-surface)' }}
                                        />
                                    </div>
                                    <div>
                                        <label style={{ display: 'block', fontSize: '10px', fontWeight: '800', marginBottom: '6px', color: 'var(--text-dim)', textTransform: 'uppercase' }}>
                                            AWS SECRET ACCESS KEY
                                        </label>
                                        <input
                                            className="form-input"
                                            type="password"
                                            placeholder="••••••••••••••••••••"
                                            value={awsSecretKey}
                                            onChange={e => setAwsSecretKey(e.target.value)}
                                            style={{ background: 'var(--bg-surface)' }}
                                        />
                                    </div>
                                    <div>
                                        <label style={{ display: 'block', fontSize: '10px', fontWeight: '800', marginBottom: '6px', color: 'var(--text-dim)', textTransform: 'uppercase' }}>
                                            REGION
                                        </label>
                                        <select
                                            className="form-input"
                                            value={awsRegion}
                                            onChange={e => setAwsRegion(e.target.value)}
                                            style={{ background: 'var(--bg-surface)' }}
                                        >
                                            <option value="us-east-1">us-east-1 (Virginia)</option>
                                            <option value="us-west-2">us-west-2 (Oregon)</option>
                                            <option value="eu-west-1">eu-west-1 (Ireland)</option>
                                            <option value="ap-southeast-1">ap-southeast-1 (Singapore)</option>
                                        </select>
                                    </div>
                                    <button className="btn-cyber" onClick={startScan} disabled={scanning} style={{ marginTop: '8px', width: '100%' }}>
                                        {scanning ? <RefreshCw className={styles.spin} size={16} /> : <Zap size={16} />}
                                        <span>INITIATE CLOUD SCAN</span>
                                    </button>
                                </div>
                            )}

                            {provider === 'GCP' && (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                                    <div>
                                        <label style={{ display: 'block', fontSize: '10px', fontWeight: '800', marginBottom: '6px', color: 'var(--text-dim)', textTransform: 'uppercase' }}>
                                            GCP PROJECT ID
                                        </label>
                                        <input
                                            className="form-input"
                                            type="text"
                                            placeholder="your-project-id"
                                            value={gcpProject}
                                            onChange={e => setGcpProject(e.target.value)}
                                            style={{ background: 'var(--bg-surface)' }}
                                        />
                                    </div>
                                    <div>
                                        <label style={{ display: 'block', fontSize: '10px', fontWeight: '800', marginBottom: '6px', color: 'var(--text-dim)', textTransform: 'uppercase' }}>
                                            SERVICE ACCOUNT KEY
                                        </label>
                                        <textarea
                                            className="form-input"
                                            placeholder='Paste JSON content...'
                                            value={gcpServiceAccount}
                                            onChange={e => setGcpServiceAccount(e.target.value)}
                                            style={{ background: 'var(--bg-surface)', height: '100px', resize: 'none', paddingTop: '10px', fontSize: '11px', lineHeight: '1.4' }}
                                        />
                                    </div>
                                    <button className="btn-cyber" onClick={startScan} disabled={scanning} style={{ marginTop: '8px', width: '100%' }}>
                                        {scanning ? <RefreshCw className={styles.spin} size={16} /> : <Zap size={16} />}
                                        <span>INITIATE GCP SCAN</span>
                                    </button>
                                </div>
                            )}

                        </div>
                    )}

                    {/* Right Panel: Risk Findings */}
                    <div className={`${styles.panel} premium-card`} style={{ flex: 1 }}>
                        <div className="panel-header">
                            <div className="panel-title">
                                <div className="panel-title-dot" style={{ backgroundColor: '#ef4444' }}></div>
                                SECURITY AUDIT LOG
                            </div>
                        </div>
                        <div className={styles.scrollArea}>
                            {risk_findings && risk_findings.length > 0 ? (
                                risk_findings.map((finding, i) => (
                                    <div key={i} className={styles.findingCard}>
                                        <div className={styles.findingHeader}>
                                            <div className={styles.findingCategory}>{finding.category.replace(/_/g, ' ')}</div>
                                            <div className={`${styles.riskBadge} ${styles['risk' + finding.severity]}`}>
                                                {finding.severity}
                                            </div>
                                        </div>
                                        <div className={styles.findingDesc}>{finding.description}</div>
                                        <div className={styles.remediation}>
                                            <strong>REMEDIATION:</strong> {finding.remediation}
                                        </div>
                                    </div>
                                ))
                            ) : (
                                <div style={{ padding: 40, textAlign: 'center', opacity: 0.5 }}>
                                    <Shield size={48} style={{ marginBottom: 12 }} />
                                    <p>No major risks detected.</p>
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            </div>

            {scanning && (
                <div className={styles.scanningModal}>
                    <div className={styles.scanningContent}>
                        <div className={styles.radarContainer}>
                            <div className={styles.radarCircle}></div>
                            <div className={styles.radarPulse}></div>
                            <div className={styles.radarPulseDelayed}></div>
                            <div className={styles.scanningIcon}>
                                <Radar size={48} className={styles.pulse} />
                            </div>
                        </div>

                        <div className={styles.scanningTitle}>AGENT DISCOVERY IN PROGRESS</div>
                        <div className={styles.scanningStatus}>Analyzing {provider} environment for AI workloads...</div>

                        <div className={styles.progressBarContainer}>
                            <div className={styles.progressBarFill}></div>
                        </div>

                        <div className={styles.scanningSteps}>
                            {scanSteps.map((step, idx) => (
                                <div key={idx} className={`${styles.stepItem} ${scanningStep === idx ? styles.stepActive : ''}`}>
                                    {scanningStep > idx ? (
                                        <CheckCircle2 size={12} style={{ color: 'var(--success)' }} />
                                    ) : scanningStep === idx ? (
                                        <Loader2 size={12} className={styles.spin} />
                                    ) : (
                                        <Shield size={12} style={{ opacity: 0.3 }} />
                                    )}
                                    <span>{step}</span>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            )}
        </div>
    )
}
