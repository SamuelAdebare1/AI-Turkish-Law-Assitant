export default function Sidebar({ dark, setDark, lang, setLang, topK, setTopK, maxTokens, setMaxTokens, docTypeFilter, setDocTypeFilter, docCount, apiStatus, T }) {
  const docTypeOpts = ['All sources', 'CONSTITUTION', 'LAW', 'REGULATION', 'PRESIDENTIAL_DECREES', 'ANAYASA_MAHKEMESI', 'YARGITAY', 'DANISTAY']
  const selectedIdx = docTypeOpts.indexOf(docTypeFilter ?? 'All sources')

  return (
    <aside className="sidebar">
      <div className="sb-brand">
        <div className="sb-brand-icon">⚖️</div>
        <div>
          <div className="sb-brand-name">AvukatBey</div>
          <div className="sb-brand-sub">{T.brand_sub}</div>
        </div>
      </div>

      {/* API Status */}
      <div className="status-row">
        <div className={`status-dot ${apiStatus === 'ok' ? 'dot-ok' : apiStatus === 'degraded' ? 'dot-warn' : 'dot-err'}`} />
        <span className="status-text">
          {apiStatus === 'ok' ? T.api_online : apiStatus === 'degraded' ? T.api_degraded : T.api_offline}
        </span>
        {apiStatus === 'ok' && <span className="status-count">{docCount.toLocaleString()} docs</span>}
      </div>
      {apiStatus === 'offline' && <p className="api-hint">{T.api_start}</p>}

      <hr className="sb-divider" />

      {/* Display toggles */}
      <p className="sb-section">{T.display}</p>
      <div className="toggle-row" onClick={() => setDark(!dark)}>
        <span className="toggle-label">{T.dark_label}</span>
        <div className={`toggle-switch ${dark ? 'on' : ''}`}>
          <div className="toggle-thumb" />
        </div>
      </div>
      <div className="toggle-row" onClick={() => setLang(lang === 'tr' ? 'en' : 'tr')}>
        <span className="toggle-label">{T.lang_label}</span>
        <div className={`toggle-switch ${lang === 'tr' ? 'on' : ''}`}>
          <div className="toggle-thumb" />
        </div>
      </div>

      <hr className="sb-divider" />

      {/* Retrieval */}
      <p className="sb-section">{T.retrieval}</p>
      <div className="sb-card">
        <p className="slider-label">{T.top_results}: <strong style={{ color: 'var(--sb-text)' }}>{topK}</strong></p>
        <div className="slider-row">
          <input
            type="range" min={1} max={10} value={topK}
            onChange={e => setTopK(Number(e.target.value))}
          />
          <span className="slider-val">{topK}</span>
        </div>
        <p className="slider-label" style={{ marginTop: '10px' }}>{T.max_tokens}: <strong style={{ color: 'var(--sb-text)' }}>{maxTokens}</strong></p>
        <div className="slider-row">
          <input
            type="range" min={32} max={512} step={32} value={maxTokens}
            onChange={e => setMaxTokens(Number(e.target.value))}
          />
          <span className="slider-val">{maxTokens}</span>
        </div>
      </div>

      {/* Source filter */}
      <p className="sb-section">{T.source_filter}</p>
      <div className="sb-card">
        <select
          className="sb-select"
          value={selectedIdx}
          onChange={e => {
            const idx = Number(e.target.value)
            setDocTypeFilter(idx === 0 ? null : docTypeOpts[idx])
          }}
        >
          {T.sources_opts.map((label, i) => (
            <option key={i} value={i}>{label}</option>
          ))}
        </select>
      </div>

      <hr className="sb-divider" />

      {/* Stats */}
      <p className="sb-section">{T.index}</p>
      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-val">{docCount.toLocaleString()}</div>
          <div className="stat-label">{T.chunks}</div>
        </div>
        <div className="stat-card">
          <div className="stat-val">8</div>
          <div className="stat-label">{T.sources_stat}</div>
        </div>
      </div>

      <hr className="sb-divider" />

      <p className="sb-section">{T.languages_section}</p>
      <p className="lang-info" dangerouslySetInnerHTML={{ __html: T.languages_info }} />
    </aside>
  )
}
