import { useState } from 'react'
import Badge from './Badge.jsx'

const API_BASE = 'http://127.0.0.1:8000'

export default function TabArticle({ T }) {
  const [articleNum, setArticleNum] = useState('26')
  const [loading, setLoading]       = useState(false)
  const [result, setResult]         = useState(null)
  const [error, setError]           = useState(null)

  async function fetchArticle() {
    if (!articleNum.trim()) return
    setError(null)
    setLoading(true)
    try {
      const resp = await fetch(`${API_BASE}/article/${articleNum.trim()}`)
      if (resp.status === 404) {
        setResult({ not_found: true, number: articleNum })
        return
      }
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data = await resp.json()
      setResult(data)
    } catch (err) {
      if (err.message.includes('fetch') || err.message.includes('Failed')) {
        setError(T.err_conn2)
      } else {
        setError(T.err_generic.replace('{exc}', err.message))
      }
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  function getLabel(art) {
    if (art.article_type === 'preamble') return T.preamble
    return T.article_label.replace('{n}', art.article_number ?? articleNum)
  }

  return (
    <div className="article-tab">
      <div className="page-hdr">
        <p className="page-hdr-title">{T.lookup_title}</p>
        <p className="page-hdr-sub" dangerouslySetInnerHTML={{ __html: T.lookup_sub }} />
      </div>

      <div className="article-row">
        <input
          className="text-input"
          value={articleNum}
          placeholder={T.article_placeholder}
          onChange={e => setArticleNum(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && fetchArticle()}
          style={{ maxWidth: 220 }}
        />
        <button className="btn primary" onClick={fetchArticle} disabled={loading || !articleNum.trim()}>
          {T.fetch_btn}
        </button>
      </div>

      {loading && (
        <div className="spinner-wrap">
          <div className="spinner" />
          <span>{T.spinner_fetch}</span>
        </div>
      )}

      {error && (
        <div style={{ padding: '12px 16px', borderRadius: '10px', background: 'rgba(239,68,68,0.10)', border: '1px solid rgba(239,68,68,0.25)', color: '#f87171', fontSize: '13.5px', marginBottom: '18px' }}>
          {error}
        </div>
      )}

      {!loading && result !== null && (
        result.not_found ? (
          <div className="empty-state">
            <div className="empty-icon">📭</div>
            <div className="empty-title">{T.art_not_found_title.replace('{n}', result.number)}</div>
            <p>{T.art_not_found_sub}</p>
          </div>
        ) : (
          <div>
            <div className="art-header">
              <div>
                <div className="art-num">{T.turkish_const} · {(result.article_type ?? 'main').charAt(0).toUpperCase() + (result.article_type ?? 'main').slice(1)}</div>
                <div className="art-title">{getLabel(result)}</div>
                {result.title && <div className="art-source">📁 {result.title}</div>}
              </div>
              <Badge docType="CONSTITUTION" T={T} />
            </div>
            <div className="art-body">{result.content}</div>
          </div>
        )
      )}

      {!loading && result === null && !error && (
        <div className="empty-state">
          <div className="empty-icon">📄</div>
          <div className="empty-title">{T.empty_article_title}</div>
          <p dangerouslySetInnerHTML={{ __html: T.empty_article_sub }} />
        </div>
      )}
    </div>
  )
}
