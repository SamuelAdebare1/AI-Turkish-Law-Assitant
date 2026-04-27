import { useState } from 'react'
import Badge from './Badge.jsx'

const API_BASE = 'http://127.0.0.1:8000'

export default function TabSearch({ topK, docTypeFilter, docCount, T, lang }) {
  const [query, setQuery]               = useState('')
  const [loading, setLoading]           = useState(false)
  const [results, setResults]           = useState(null)
  const [lastQuery, setLastQuery]       = useState('')
  const [error, setError]               = useState(null)

  async function handleSearch() {
    if (!query.trim()) return
    setError(null)
    setLoading(true)
    try {
      const payload = { query, top_k: topK }
      if (docTypeFilter) payload.doc_type = docTypeFilter

      const resp = await fetch(`${API_BASE}/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data = await resp.json()
      setResults(data)
      setLastQuery(query)
    } catch (err) {
      if (err.message.includes('fetch') || err.message.includes('Failed')) {
        setError(T.err_conn2)
      } else {
        setError(T.err_generic.replace('{exc}', err.message))
      }
      setResults(null)
    } finally {
      setLoading(false)
    }
  }

  function getLabel(art) {
    if (art.article_type === 'preamble') return T.preamble
    return T.article_label.replace('{n}', art.article_number ?? '?')
  }

  return (
    <div className="search-tab">
      <div className="search-hero">
        <h2 className="search-hero-title">{T.search_title}</h2>
        <p className="search-hero-sub">
          {T.search_sub.replace('{doc_count}', docCount.toLocaleString())}
        </p>
      </div>

      <div className="search-row">
        <input
          className="text-input"
          value={query}
          placeholder={T.search_placeholder}
          onChange={e => setQuery(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && handleSearch()}
        />
        <button className="btn primary" onClick={handleSearch} disabled={loading || !query.trim()}>
          {T.search_btn}
        </button>
      </div>

      {docTypeFilter && (
        <div className="info-row">
          <span>{T.filtering_by}</span>
          <Badge docType={docTypeFilter} T={T} />
        </div>
      )}

      {loading && (
        <div className="spinner-wrap">
          <div className="spinner" />
          <span>{T.spinner_search}</span>
        </div>
      )}

      {error && (
        <div style={{ padding: '12px 16px', borderRadius: '10px', background: 'rgba(239,68,68,0.10)', border: '1px solid rgba(239,68,68,0.25)', color: '#f87171', fontSize: '13.5px', marginBottom: '18px' }}>
          {error}
        </div>
      )}

      {!loading && results !== null && (
        results.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">🔎</div>
            <div className="empty-title">{T.no_results_title}</div>
            <p>{T.no_results_sub}</p>
          </div>
        ) : (
          <>
            <p className="results-label">
              <strong>{results.length}</strong>
              {lang === 'en' ? ` result${results.length !== 1 ? 's' : ''}` : ' sonuç'} for{' '}
              <strong>"{lastQuery}"</strong>
            </p>
            {results.map((art, i) => {
              const preview = (art.text ?? '').slice(0, 500) + ((art.text?.length ?? 0) > 500 ? '…' : '')
              return (
                <div key={i} className="rcard">
                  <div className="rcard-top">
                    <span className="rcard-num">{i + 1}. {getLabel(art)}</span>
                    <Badge docType={art.doc_type ?? ''} T={T} />
                  </div>
                  <div className="rcard-body">{preview}</div>
                  {art.title && (
                    <div className="rcard-foot">📁 {art.title}</div>
                  )}
                </div>
              )
            })}
          </>
        )
      )}

      {!loading && results === null && !error && (
        <div className="empty-state">
          <div className="empty-icon">🔍</div>
          <div className="empty-title">{T.empty_search_title}</div>
          <p>{T.empty_search_sub}</p>
        </div>
      )}
    </div>
  )
}
