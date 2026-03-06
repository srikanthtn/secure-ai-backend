import React, { useState } from 'react';
import { Search, Globe, ShieldCheck, Activity, Brain, ChevronDown, ChevronUp, Zap, BookOpen, Youtube, Newspaper, Wifi, Plus, Trash2, Briefcase } from 'lucide-react';
import styles from './SocialAnalyzer.module.css';

export default function SocialAnalyzer() {
   const [url, setUrl] = useState('');
   const [posts, setPosts] = useState(['']);
   const [loading, setLoading] = useState(false);
   const [deepLoading, setDeepLoading] = useState(false);
   const [result, setResult] = useState(null);
   const [deepResult, setDeepResult] = useState(null);
   const [error, setError] = useState(null);
   const [expandedAgent, setExpandedAgent] = useState(null);

   const addPost = () => setPosts(prev => [...prev, '']);
   const removePost = (idx) => setPosts(prev => prev.filter((_, i) => i !== idx));
   const updatePost = (idx, val) => setPosts(prev => prev.map((p, i) => i === idx ? val : p));

   const buildPostContent = () =>
      posts.filter(p => p.trim()).map((p, i) => `--- POST ${i + 1} ---\n${p}`).join('\n\n');

   const hasValidInput = () => url.trim() && posts.some(p => p.trim());

   // ─── Standard Analysis ───────────────────────────────────────────────────
   const handleAnalyze = async () => {
      if (!hasValidInput()) return;
      setLoading(true);
      setError(null);
      setResult(null);
      setDeepResult(null);
      try {
         const response = await fetch('http://localhost:8088/api/social/analyze-combined', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url, post_content: buildPostContent() }),
         });
         const data = await response.json();
         if (data.error) setError(data.error);
         else setResult(data);
      } catch (err) {
         setError('Failed to connect to Social Analyzer backend. Make sure it is running on port 8088.');
      } finally {
         setLoading(false);
      }
   };

   // ─── Deep Agent Analysis ─────────────────────────────────────────────────
   const handleDeepAnalyze = async () => {
      if (!hasValidInput()) return;
      setDeepLoading(true);
      setError(null);
      setResult(null);
      setDeepResult(null);
      setExpandedAgent(null);
      try {
         const response = await fetch('http://localhost:8088/api/social/deep-analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url, post_content: buildPostContent() }),
         });
         const data = await response.json();
         if (data.error) setError(data.error);
         else setDeepResult(data);
      } catch (err) {
         setError('Deep Analysis failed. Make sure both the Social Analyzer (port 8088) and Tool Service (port 8089) are running.');
      } finally {
         setDeepLoading(false);
      }
   };

   const toggleAgent = (idx) => setExpandedAgent(expandedAgent === idx ? null : idx);

   const hireColorMap = {
      'STRONG HIRE': '#10b981',
      'HIRE': '#3b82f6',
      'NEUTRAL': '#f59e0b',
      'CAUTION': '#f97316',
      'AVOID': '#ef4444',
   };

   const renderHiringBrief = (text) => {
      if (!text || !text.trim()) return null;
      const hireMatch = text.match(/HIRE RECOMMENDATION:\s*\[?(STRONG HIRE|HIRE|NEUTRAL|CAUTION|AVOID)/i);
      const hireStatus = hireMatch ? hireMatch[1].toUpperCase() : null;
      const hireColor = hireColorMap[hireStatus] || '#6366f1';
      return (
         <div className={styles.hiringBriefCard}>
            <div className={styles.hiringBriefHeader}>
               <Briefcase size={16} />
               <span>HIRING INTELLIGENCE BRIEF</span>
               {hireStatus && (
                  <span
                     className={styles.hireBadge}
                     style={{ background: `${hireColor}22`, color: hireColor, borderColor: `${hireColor}44` }}
                  >
                     {hireStatus}
                  </span>
               )}
            </div>
            <div className={styles.hiringBriefBody}>
               {text.trim().split('\n').filter(l => l.trim()).map((line, i) => {
                  const isLabel = /^[A-Z][A-Z\s\/]+:/.test(line.trim());
                  return (
                     <p key={i} className={isLabel ? styles.hiringFieldLabel : styles.hiringFieldValue}>
                        {line}
                     </p>
                  );
               })}
            </div>
         </div>
      );
   };

   const sourceIcon = (src) => {
      const s = src.toLowerCase();
      if (s.includes('youtube')) return <Youtube size={12} />;
      if (s.includes('wiki')) return <BookOpen size={12} />;
      if (s.includes('news')) return <Newspaper size={12} />;
      return <Wifi size={12} />;
   };

   return (
      <div className={styles.container}>
         {/* Header */}
         <div className={styles.header}>
            <div className={styles.titleWrapper}>
               <Globe size={40} color="var(--primary)" />
               <h2>LinkedIn Insight Analyzer</h2>
            </div>
            <p>Scrape posts and analyze profile strength using Forensic AI</p>
         </div>

         {/* Inputs */}
         <div className={styles.stackedInputGroup}>
            <div className={styles.inputWrapper}>
               <Search className={styles.searchIcon} size={24} />
               <input
                  type="text"
                  placeholder="Paste LinkedIn Profile URL..."
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  className={styles.input}
               />
            </div>
            {/* Multiple Posts Input */}
            <div className={styles.postsInputSection}>
               <div className={styles.postsInputHeader}>
                  <span className={styles.postsInputLabel}>LINKEDIN POSTS ({posts.length})</span>
                  <span className={styles.postsInputHint}>Add multiple posts to build a richer behavioral profile</span>
               </div>
               {posts.map((post, idx) => (
                  <div key={idx} className={styles.postInputItem}>
                     <div className={styles.postInputTopBar}>
                        <span className={styles.postInputNumber}>POST {idx + 1}</span>
                        {posts.length > 1 && (
                           <button className={styles.removePostBtn} onClick={() => removePost(idx)} title="Remove post">
                              <Trash2 size={14} />
                           </button>
                        )}
                     </div>
                     <textarea
                        placeholder={`Paste the exact text of LinkedIn post ${idx + 1} here...`}
                        value={post}
                        onChange={(e) => updatePost(idx, e.target.value)}
                        className={styles.textarea}
                        rows="4"
                     />
                  </div>
               ))}
               <button className={styles.addPostBtn} onClick={addPost}>
                  <Plus size={16} />
                  Add Another Post
               </button>
            </div>

            {/* Action Buttons */}
            <div className={styles.buttonRow}>
               <button
                  onClick={handleAnalyze}
                  disabled={loading || deepLoading || !hasValidInput()}
                  className={styles.actionButton}
               >
                  {loading ? (
                     <><div className={styles.spinner} style={{ width: '18px', height: '18px', borderTopColor: 'white' }} />SCANNING</>
                  ) : (
                     <><ShieldCheck size={18} />EXECUTE SCAN</>
                  )}
               </button>
               <button
                  onClick={handleDeepAnalyze}
                  disabled={loading || deepLoading || !hasValidInput()}
                  className={styles.deepAnalyzeBtn}
               >
                  {deepLoading ? (
                     <><div className={styles.spinner} style={{ width: '18px', height: '18px', borderTopColor: 'white' }} />RUNNING AGENTS</>
                  ) : (
                     <><Brain size={18} />DEEP AGENT ANALYZE</>
                  )}
               </button>
            </div>
         </div>

         {/* Error */}
         {error && (
            <div className={styles.errorBox}>
               <strong>FORENSIC ERROR:</strong> {error}
            </div>
         )}

         {/* ─── DEEP AGENT RESULTS ─── */}
         {deepResult && (
            <div className={styles.deepResultsWrapper}>

               {/* Tool Enrichment Card */}
               {deepResult.sources_used && deepResult.sources_used.length > 0 && (
                  <div className={styles.toolEnrichCard}>
                     <div className={styles.toolEnrichHeader}>
                        <Zap size={14} color="var(--primary)" />
                        <span>EXTERNAL CONTEXT ENRICHED VIA LANGCHAIN TOOLS</span>
                     </div>
                     <div className={styles.toolBadges}>
                        {deepResult.sources_used.map((src, i) => (
                           <span key={i} className={styles.toolBadge}>
                              {sourceIcon(src)} {src}
                           </span>
                        ))}
                     </div>
                  </div>
               )}

               {/* 5-Agent Chain */}
               <div className={styles.agentChainLabel}>
                  <Brain size={14} />
                  5-AGENT DEEP PIPELINE — GROQ + MISTRAL
               </div>

               <div className={styles.agentChain}>
                  {deepResult.agent_chain && deepResult.agent_chain.map((agent, idx) => {
                     const isMistral = agent.model && agent.model.toLowerCase().includes('mistral');
                     const isExpanded = expandedAgent === idx;
                     return (
                        <div key={idx}>
                           <div className={styles.agentCard}>
                              <button
                                 className={styles.agentHeader}
                                 onClick={() => toggleAgent(idx)}
                              >
                                 <div className={styles.agentLeft}>
                                    <span className={styles.agentNum}>{agent.agent_num}</span>
                                    <span className={styles.agentName}>{agent.agent_name}</span>
                                    <span className={isMistral ? styles.modelBadgeMistral : styles.modelBadgeGroq}>
                                       {isMistral ? 'MISTRAL · BEDROCK' : 'GROQ · LLAMA'}
                                    </span>
                                 </div>
                                 {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                              </button>
                              {isExpanded && (
                                 <div className={styles.agentOutput}>
                                    {agent.output.split('\n').map((line, i) => (
                                       <p key={i} className={line.endsWith(':') || line.startsWith('###') ? styles.agentOutputLabel : styles.agentOutputText}>
                                          {line}
                                       </p>
                                    ))}
                                 </div>
                              )}
                           </div>
                           {idx < deepResult.agent_chain.length - 1 && (
                              <div className={styles.agentConnector} />
                           )}
                        </div>
                     );
                  })}
               </div>

               {/* Final Verdict Hero + Hiring Intelligence Brief */}
               {deepResult.final_verdict && (() => {
                  const parts = deepResult.final_verdict.split(/HIRING INTELLIGENCE BRIEF:/i);
                  const summaryText = parts[0];
                  const hiringText = parts[1] || null;
                  return (
                     <>
                        <div className={styles.verdictHero}>
                           <div className={styles.verdictHeroLabel}>
                              <ShieldCheck size={14} />
                              FINAL SYNTHESIS VERDICT — AGENT 5 (GROQ)
                           </div>
                           <div className={styles.verdictHeroText}>
                              {summaryText.trim()}
                           </div>
                        </div>
                        {hiringText && renderHiringBrief(hiringText)}
                     </>
                  );
               })()}
            </div>
         )}

         {/* ─── STANDARD RESULTS ─── */}
         {result && (
            <div className={styles.resultsWrapper}>
               {result.analysis && (
                  <div className={styles.analysisCard}>
                     <h3>Forensic AI Judge Report</h3>
                     {(() => {
                        const rawAnalysis = result.analysis;
                        const analysisParts = rawAnalysis.split(/HIRING INTELLIGENCE BRIEF:/i);
                        const mainAnalysis = analysisParts[0];
                        const hiringText = analysisParts[1] || null;
                        const sections = {
                           thought: mainAnalysis.split('THOUGHT PROCESS:')[1]?.split('CONSISTENCY SCORE:')[0]?.trim(),
                           alignment: mainAnalysis.split('PROFILE ALIGNMENT:')[1]?.split('THOUGHT PROCESS:')[0]?.trim(),
                           consistency: mainAnalysis.split('CONSISTENCY SCORE:')[1]?.split('POTENTIAL BIASES:')[0]?.trim(),
                           biases: mainAnalysis.split('POTENTIAL BIASES:')[1]?.split('JUDGE VERDICT:')[0]?.trim(),
                           verdict: mainAnalysis.split('JUDGE VERDICT:')[1]?.trim()
                        };
                        if (!sections.thought && !sections.verdict) return <p>{result.analysis}</p>;
                        return (
                           <>
                              <div className={styles.reportGrid}>
                                 {sections.alignment && (
                                    <div className={styles.reportSection}>
                                       <div className={styles.sectionLabel}>PROFILE ALIGNMENT</div>
                                       <p className={styles.sectionContent}>{sections.alignment}</p>
                                    </div>
                                 )}
                                 <div className={styles.reportSection}>
                                    <div className={styles.sectionLabel}>HUMAN THOUGHT PROCESS</div>
                                    <p className={styles.sectionContent}>{sections.thought}</p>
                                 </div>
                                 <div className={styles.scoreRow}>
                                    <div className={styles.scoreCard}>
                                       <div className={styles.scoreValue}>{sections.consistency?.split(' ')[0] || '--'}</div>
                                       <div className={styles.scoreLabel}>CONSISTENCY SCORE</div>
                                    </div>
                                 </div>
                                 <div className={styles.reportSection}>
                                    <div className={styles.sectionLabel}>BIAS ANALYSIS</div>
                                    <div className={styles.biasTag}>{sections.biases}</div>
                                 </div>
                                 <div className={styles.verdictHero}>
                                    <div className={styles.sectionLabel}>FINAL JUDGE VERDICT</div>
                                    <div className={styles.verdictText}>{sections.verdict}</div>
                                 </div>
                              </div>
                              {hiringText && renderHiringBrief(hiringText)}
                           </>
                        );
                     })()}
                  </div>
               )}

               {result.scraped_data && result.scraped_data.posts && result.scraped_data.posts.length > 0 && (
                  <div className={`premium-card ${styles.postsCard}`}>
                     <div className={styles.panelLabel}>RECENT ACTIVITY LOG</div>
                     <div className={styles.postsList}>
                        {result.scraped_data.posts.map((post, idx) => (
                           <div key={idx} className={styles.postItem}>
                              <p className={styles.postText}>{post.text || post.description || 'No text content'}</p>
                              <div className={styles.postMeta}>
                                 <Activity size={12} />
                                 {post.postedAt || 'Recorded Activity'}
                              </div>
                           </div>
                        ))}
                     </div>
                  </div>
               )}
            </div>
         )}

         {/* Empty State */}
         {!result && !deepResult && !loading && !deepLoading && !error && (
            <div className={styles.emptyState}>
               <div className={styles.emptyIconWrapper}>
                  <Globe size={48} className={styles.emptyIcon} />
               </div>
               <h3>Ready for Forensic Scan</h3>
               <p>
                  Use <strong>Execute Scan</strong> for a quick single-prompt analysis,<br />
                  or <strong>Deep Agent Analyze</strong> for a 5-agent Groq + Mistral pipeline
                  enriched with Wikipedia, YouTube, and web search context.
               </p>
            </div>
         )}
      </div>
   );
}
