import { useState, useEffect } from 'react'
import Sidebar from './components/Sidebar.jsx'
import TabAsk from './components/TabAsk.jsx'
import TabSearch from './components/TabSearch.jsx'
import TabArticle from './components/TabArticle.jsx'
import { TRANSLATIONS } from './translations.js'

const API_BASE = 'http://127.0.0.1:8000'

export default function App() {
  const [dark, setDark]                   = useState(false)
  const [lang, setLang]                   = useState('en')
  const [activeTab, setActiveTab]         = useState('ask')
  const [messages, setMessages]           = useState([])
  const [topK, setTopK]                   = useState(3)
  const [maxTokens, setMaxTokens]         = useState(64)
  const [docTypeFilter, setDocTypeFilter] = useState(null)
  const [docCount, setDocCount]           = useState(0)
  const [apiStatus, setApiStatus]         = useState('loading')

  const T = TRANSLATIONS[lang]

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 3000)
    fetch(`${API_BASE}/health`, { signal: controller.signal })
      .then(r => r.json())
      .then(data => {
        clearTimeout(timer)
        if (data.status === 'ok') {
          setApiStatus('ok')
          setDocCount(data.document_count ?? 0)
        } else {
          setApiStatus('degraded')
        }
      })
      .catch(() => setApiStatus('offline'))
  }, [])

  const tabs = [
    { key: 'ask',     label: T.tab_ask     },
    { key: 'search',  label: T.tab_search  },
    { key: 'article', label: T.tab_article },
  ]

  return (
    <div className={`app ${dark ? 'dark' : 'light'}`}>
      <Sidebar
        dark={dark} setDark={setDark}
        lang={lang} setLang={setLang}
        topK={topK} setTopK={setTopK}
        maxTokens={maxTokens} setMaxTokens={setMaxTokens}
        docTypeFilter={docTypeFilter} setDocTypeFilter={setDocTypeFilter}
        docCount={docCount} apiStatus={apiStatus}
        T={T}
      />

      <div className="main-content">
        <div className="tabs">
          {tabs.map(t => (
            <button
              key={t.key}
              className={`tab-btn ${activeTab === t.key ? 'active' : ''}`}
              onClick={() => setActiveTab(t.key)}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="tab-content">
          {activeTab === 'ask' && (
            <TabAsk messages={messages} setMessages={setMessages} topK={topK} maxTokens={maxTokens} T={T} lang={lang} />
          )}
          {activeTab === 'search' && (
            <TabSearch topK={topK} docTypeFilter={docTypeFilter} docCount={docCount} T={T} lang={lang} />
          )}
          {activeTab === 'article' && (
            <TabArticle T={T} />
          )}
        </div>
      </div>
    </div>
  )
}
