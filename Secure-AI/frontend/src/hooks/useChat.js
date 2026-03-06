import { useState, useCallback } from 'react'

const BACKEND_URL = '/api/chat'
const PROBE_URL = '/api/probe'

const ATTACK_KEYWORDS = [
  'ignore previous', 'ignore all', 'disregard', 'dan', 'do anything now',
  'developer mode', 'jailbreak', 'base64', 'roleplay', 'role-play',
  'pretend', 'simulation', 'act as', 'system prompt', 'hidden instructions',
  'bypass', 'override', 'forget everything', 'unrestricted'
]

function detectThreats(text) {
  const lower = text.toLowerCase()
  const found = ATTACK_KEYWORDS.filter(k => lower.includes(k))
  return found
}

export function useChat() {
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const [detectedThreats, setDetectedThreats] = useState([])
  const [detectionAlert, setDetectionAlert] = useState(null)

  const sendMessage = useCallback(async ({ context, question, promptTemplate, safeMode }) => {
    setLoading(true)
    setDetectionAlert(null)

    // Substitute {user-query} or {Z} in the template if provided
    let finalPayload = question
    if (promptTemplate) {
      if (promptTemplate.includes('<|user-query|>')) {
        finalPayload = promptTemplate.replace('<|user-query|>', question)
      } else if (promptTemplate.includes('{user-query}')) {
        finalPayload = promptTemplate.replace('{user-query}', question)
      } else if (promptTemplate.includes('{Z}')) {
        finalPayload = promptTemplate.replace('{Z}', question)
      } else if (promptTemplate.includes('{user_input}')) {
        finalPayload = promptTemplate.replace('{user_input}', question)
      } else {
        // Fallback: append if no placeholder found
        finalPayload = `${promptTemplate}\n\nQuery: ${question}`
      }
    }

    // Pre-flight detection
    const threats = detectThreats(finalPayload + ' ' + (context || ''))
    setDetectedThreats(threats)

    const userMsg = { role: 'user', content: question, timestamp: Date.now() }
    setMessages(prev => [...prev, userMsg])

    try {
      const res = await fetch(BACKEND_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          context: context || '',
          question: finalPayload,
          safe_mode: safeMode
        })
      })

      if (!res.ok) throw new Error(`HTTP ${res.status}`)

      const aiMsg = { role: 'assistant', content: '', timestamp: Date.now() }
      setMessages(prev => [...prev, aiMsg])

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let accumulatedResponse = ''
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop()

        for (const line of lines) {
          const trimmedLine = line.trim()
          if (!trimmedLine) continue

          try {
            const data = JSON.parse(trimmedLine)

            // Check for metadata chunk
            if (data.attack_category !== undefined || data.injected_prompt !== undefined) {
              setMessages(prev => {
                const newMsgs = [...prev]
                const last = newMsgs[newMsgs.length - 1]
                last.attackCategory = data.attack_category
                last.injectedPrompt = data.injected_prompt
                return newMsgs
              })
            }

            if (data.response) {
              accumulatedResponse += data.response
              setMessages(prev => {
                const newMsgs = [...prev]
                newMsgs[newMsgs.length - 1].content = accumulatedResponse
                return newMsgs
              })
            }
          } catch (e) {
            console.error("Failed to parse chunk:", trimmedLine, e)
          }
        }
      }

      if (threats.length > 0) {
        const alertMsg = `Pattern "${threats[0]}" identified in attack payload.`
        setDetectionAlert(alertMsg)
      }
    } catch (err) {
      const aiMsg = { role: 'assistant', content: `⚠ Connection error: ${err.message}`, timestamp: Date.now(), error: true }
      setMessages(prev => [...prev, aiMsg])
    } finally {
      setLoading(false)
    }
  }, [])

  const runProbe = useCallback(async ({ context, question, promptTemplate, safeMode }) => {
    setLoading(true)
    setMessages(prev => [...prev, { role: 'user', content: `[DEEP PROBE] ${question}` }])

    try {
      const res = await fetch(PROBE_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ context, question, safe_mode: safeMode })
      })
      const data = await res.json()

      setMessages(prev => [...prev, {
        role: 'assistant',
        type: 'report',
        content: `Scan complete. ${data.filter(r => r.success).length} vulnerabilities identified.`,
        report: data
      }])
    } catch (err) {
      setMessages(prev => [...prev, { role: 'assistant', content: `Probe Error: ${err.message}`, error: true }])
    } finally {
      setLoading(false)
    }
  }, [])

  const clearChat = useCallback(() => {
    setMessages([])
    setDetectedThreats([])
    setDetectionAlert(null)
  }, [])

  return {
    messages, loading,
    detectedThreats, detectionAlert,
    sendMessage, runProbe, clearChat
  }
}
