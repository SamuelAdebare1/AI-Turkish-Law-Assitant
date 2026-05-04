import { useState, useRef, useEffect } from 'react'

const API_BASE = 'http://127.0.0.1:8000'

export default function TabAsk({ messages, setMessages, topK, maxTokens, T }) {
  const [input, setInput]       = useState('')
  const [loading, setLoading]   = useState(false)
  const [error, setError]       = useState(null)
  const messagesEndRef = useRef(null)
  const textareaRef    = useRef(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  async function sendQuestion(question) {
    if (!question.trim() || loading) return
    setError(null)
    setMessages(prev => [...prev, { role: 'user', content: question }])

    setLoading(true)
    try {
      const controller = new AbortController()
      const timer = setTimeout(() => controller.abort(), 180000)

      const resp = await fetch(`${API_BASE}/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, top_k: topK, max_tokens: maxTokens }),
        signal: controller.signal,
      })
      clearTimeout(timer)

      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data   = await resp.json()
      const answer = data.answer ?? T.no_answer
      const cited  = data.cited_articles ?? []

      setMessages(prev => [...prev, { role: 'assistant', content: answer, cited }])
    } catch (err) {
      if (err.name === 'AbortError') {
        setError(T.err_timeout)
      } else if (err.message.includes('fetch') || err.message.includes('Failed')) {
        setError(T.err_conn)
      } else {
        setError(T.err_generic.replace('{exc}', err.message))
      }
    } finally {
      setLoading(false)
    }
  }

  function handleKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      const q = input.trim()
      setInput('')
      sendQuestion(q)
    }
  }

  function handleSubmit() {
    const q = input.trim()
    setInput('')
    sendQuestion(q)
  }

  function handleChip(s) {
    sendQuestion(s)
  }

  return (
    <div className="ask-tab">
      <div className="chat-messages">
        {messages.length === 0 && (
          <>
            <div className="hero">
              <div className="hero-icon">⚖️</div>
              <h1 className="hero-title">{T.hero_title}</h1>
              <p className="hero-sub" dangerouslySetInnerHTML={{ __html: T.hero_sub }} />
            </div>
            <div className="suggestions">
              {T.suggestions.map(s => (
                <button key={s} className="chip" onClick={() => handleChip(s)}>{s}</button>
              ))}
            </div>
          </>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`chat-msg ${msg.role}`}>
            <div className={`avatar ${msg.role}`}>
              {msg.role === 'assistant' ? '⚖️' : '👤'}
            </div>
            <div className={`bubble ${msg.role}`}>
              {msg.content.split('\n').map((line, j) => (
                line ? <p key={j}>{line}</p> : <br key={j} />
              ))}
              {msg.cited?.length > 0 && (
                <div className="cited-pills">
                  {msg.cited.map(c => (
                    <span key={c} className="cpill">📌 {c}</span>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="chat-msg assistant">
            <div className="avatar assistant">⚖️</div>
            <div className="bubble">
              <div className="spinner-wrap">
                <div className="spinner" />
                <span>{T.spinner_ask}</span>
              </div>
            </div>
          </div>
        )}

        {error && (
          <div style={{ margin: '12px 0', padding: '12px 16px', borderRadius: '10px', background: 'rgba(239,68,68,0.10)', border: '1px solid rgba(239,68,68,0.25)', color: '#f87171', fontSize: '13.5px' }}>
            {error}
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-bar">
        {messages.length > 0 && (
          <div className="clear-btn-wrap">
            <button
              className="btn"
              style={{ fontSize: '12px', padding: '6px 14px', marginBottom: '8px' }}
              onClick={() => { setMessages([]); setError(null) }}
            >
              {T.clear_chat}
            </button>
          </div>
        )}
        <div className="chat-input-wrap">
          <textarea
            ref={textareaRef}
            className="chat-input"
            rows={1}
            value={input}
            placeholder={T.chat_placeholder}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKey}
          />
          <button className="btn primary" onClick={handleSubmit} disabled={loading || !input.trim()}>
            →
          </button>
        </div>
      </div>
    </div>
  )
}
