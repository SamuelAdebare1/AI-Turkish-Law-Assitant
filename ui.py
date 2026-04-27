"""
AvukatBey — Streamlit UI
Run with:  streamlit run ui.py
Requires:  uvicorn main:app --reload
"""

import requests
import streamlit as st

API_BASE = "http://127.0.0.1:8000"

# ─────────────────────────────────────────────
# Translations
# ─────────────────────────────────────────────
TRANSLATIONS = {
    "en": {
        "brand_sub": "Turkish Legal AI",
        "api_online": "API Online",
        "api_degraded": "API Degraded",
        "api_offline": "API Offline",
        "api_start": "Start: `uvicorn main:app --reload`",
        "dark_label": "🌙  Dark mode",
        "lang_label": "🇹🇷  Türkçe",
        "display": "Display",
        "retrieval": "Retrieval",
        "top_results": "Top results",
        "source_filter": "Source Filter",
        "sources_opts": ["All sources", "Constitution", "Laws", "Regulations", "Presidential Decrees"],
        "index": "Index",
        "chunks": "Chunks",
        "sources_stat": "Sources",
        "languages_section": "Language",
        "languages_info": (
            'Ask in <strong style="color:{SB_TEXT}">Turkish</strong> or '
            '<strong style="color:{SB_TEXT}">English</strong> — '
            "language is auto-detected from your query."
        ),
        "tab_ask": "  💬  Ask  ",
        "tab_search": "  🔍  Search  ",
        "tab_article": "  📄  Article Lookup  ",
        "hero_title": "Ask anything about Turkish law",
        "hero_sub": (
            "Grounded answers from the Turkish Constitution, statutes, "
            "regulations, and presidential decrees.<br>"
            "Ask in <strong>Turkish</strong> or <strong>English</strong>."
        ),
        "suggestions": [
            "What are the fundamental rights in Turkey?",
            "When can a state of emergency be declared?",
            "What is freedom of expression?",
            "What are the President's powers?",
            "What are the conditions for detention?",
            "How is the constitution amended?",
        ],
        "chat_placeholder": "Ask a legal question in Turkish or English…",
        "spinner_ask": "Retrieving relevant articles…",
        "no_answer": "No answer returned.",
        "err_timeout": "Request timed out. The model may still be loading — try again in a moment.",
        "err_conn": "Cannot reach the API. Make sure `uvicorn main:app --reload` is running.",
        "err_generic": "Unexpected error: {exc}",
        "clear_chat": "↺  Clear conversation",
        "search_title": "Semantic Article Search",
        "search_sub": (
            "No LLM — pure vector similarity. Finds the most relevant "
            "articles across all {doc_count:,} indexed chunks."
        ),
        "search_placeholder": "e.g. freedom of expression · ifade özgürlüğü · state of emergency",
        "search_btn": "Search →",
        "filtering_by": "🔍 Filtering by:",
        "no_results_title": "No results found",
        "no_results_sub": "Try a different query or remove the source filter.",
        "spinner_search": "Searching…",
        "results_label": '{n} result{s} for <strong style="color:{TEXT}">"{query}"</strong>',
        "preamble": "Preamble",
        "article_label": "Article {n}",
        "lookup_title": "Article Lookup",
        "lookup_sub": "Fetch a specific constitutional article by number. Enter <strong>0</strong> for the preamble.",
        "article_placeholder": "Article number, e.g. 26",
        "fetch_btn": "Fetch Article",
        "spinner_fetch": "Fetching…",
        "art_not_found_title": "Article {n} not found",
        "art_not_found_sub": "Check the article number and try again.",
        "turkish_const": "Turkish Constitution",
        "err_conn2": "Cannot reach API. Start with: `uvicorn main:app --reload`",
        "empty_search_title": "Enter a query to search",
        "empty_search_sub": "Works in Turkish and English via multilingual embeddings.",
        "empty_article_title": "Enter an article number",
        "empty_article_sub": (
            "The Turkish Constitution has articles 1–177, plus provisional articles.<br>"
            "Use <strong>0</strong> for the preamble."
        ),
        "badge_labels": {
            "CONSTITUTION": "Constitution",
            "LAW": "Law",
            "REGULATION": "Regulation",
            "PRESIDENTIAL_DECREES": "Presidential Decrees",
        },
    },
    "tr": {
        "brand_sub": "Türk Hukuk Yapay Zekası",
        "api_online": "API Çevrimiçi",
        "api_degraded": "API Sorunlu",
        "api_offline": "API Çevrimdışı",
        "api_start": "Başlatın: `uvicorn main:app --reload`",
        "dark_label": "🌙  Karanlık mod",
        "lang_label": "🇬🇧  English",
        "display": "Görünüm",
        "retrieval": "Arama",
        "top_results": "En iyi sonuçlar",
        "source_filter": "Kaynak Filtresi",
        "sources_opts": [
            "Tüm kaynaklar",
            "Anayasa",
            "Kanunlar",
            "Yönetmelikler",
            "Cumhurbaşkanlığı Kararnameleri",
        ],
        "index": "Dizin",
        "chunks": "Parça",
        "sources_stat": "Kaynak",
        "languages_section": "Dil",
        "languages_info": (
            '<strong style="color:{SB_TEXT}">Türkçe</strong> veya '
            '<strong style="color:{SB_TEXT}">İngilizce</strong> olarak sorun — '
            "dil, sorgunuzdan otomatik algılanır."
        ),
        "tab_ask": "  💬  Sor  ",
        "tab_search": "  🔍  Ara  ",
        "tab_article": "  📄  Madde Sorgula  ",
        "hero_title": "Türk hukuku hakkında her şeyi sorun",
        "hero_sub": (
            "Türk Anayasası, kanunlar, yönetmelikler ve cumhurbaşkanlığı "
            "kararnamelerinden desteklenmiş yanıtlar.<br>"
            "<strong>Türkçe</strong> veya <strong>İngilizce</strong> sorabilirsiniz."
        ),
        "suggestions": [
            "Türkiye'deki temel haklar nelerdir?",
            "Olağanüstü hal ne zaman ilan edilebilir?",
            "İfade özgürlüğü nedir?",
            "Cumhurbaşkanının yetkileri nelerdir?",
            "Gözaltı koşulları nelerdir?",
            "Anayasa nasıl değiştirilir?",
        ],
        "chat_placeholder": "Türkçe veya İngilizce hukuki bir soru sorun…",
        "spinner_ask": "İlgili maddeler aranıyor…",
        "no_answer": "Yanıt döndürülmedi.",
        "err_timeout": (
            "İstek zaman aşımına uğradı. "
            "Model yüklenmeye devam ediyor olabilir — bir an sonra tekrar deneyin."
        ),
        "err_conn": "API'ye ulaşılamıyor. `uvicorn main:app --reload` komutunun çalıştığından emin olun.",
        "err_generic": "Beklenmeyen hata: {exc}",
        "clear_chat": "↺  Konuşmayı temizle",
        "search_title": "Anlamsal Madde Arama",
        "search_sub": (
            "{doc_count:,} dizinlenmiş parça arasında en ilgili maddeleri bulur "
            "— LLM yok, saf vektör benzerliği."
        ),
        "search_placeholder": "örn. ifade özgürlüğü · freedom of expression · olağanüstü hal",
        "search_btn": "Ara →",
        "filtering_by": "🔍 Filtreleniyor:",
        "no_results_title": "Sonuç bulunamadı",
        "no_results_sub": "Farklı bir sorgu deneyin veya kaynak filtresini kaldırın.",
        "spinner_search": "Aranıyor…",
        "results_label": '<strong style="color:{TEXT}">"{query}"</strong> için {n} sonuç{s}',
        "preamble": "Önsöz",
        "article_label": "{n}. Madde",
        "lookup_title": "Madde Sorgulama",
        "lookup_sub": "Bir anayasa maddesini numarasıyla getirin. Önsöz için <strong>0</strong> girin.",
        "article_placeholder": "Madde numarası, örn. 26",
        "fetch_btn": "Maddeyi Getir",
        "spinner_fetch": "Getiriliyor…",
        "art_not_found_title": "{n}. Madde bulunamadı",
        "art_not_found_sub": "Madde numarasını kontrol edip tekrar deneyin.",
        "turkish_const": "Türk Anayasası",
        "err_conn2": "API'ye ulaşılamıyor. Başlatın: `uvicorn main:app --reload`",
        "empty_search_title": "Arama yapmak için sorgu girin",
        "empty_search_sub": "Çok dilli gömme vektörleri sayesinde Türkçe ve İngilizce çalışır.",
        "empty_article_title": "Madde numarası girin",
        "empty_article_sub": (
            "Türk Anayasası'nda 1–177 arası maddeler ve geçici maddeler bulunmaktadır.<br>"
            "Önsöz için <strong>0</strong> kullanın."
        ),
        "badge_labels": {
            "CONSTITUTION": "Anayasa",
            "LAW": "Kanun",
            "REGULATION": "Yönetmelik",
            "PRESIDENTIAL_DECREES": "Cumhurbaşkanlığı Kararnamesi",
        },
    },
}

st.set_page_config(
    page_title="AvukatBey · Turkish Legal AI",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
# Session state defaults
# ─────────────────────────────────────────────
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = True
if "lang" not in st.session_state:
    st.session_state.lang = "en"
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_question" not in st.session_state:
    st.session_state.pending_question = None
if "search_results" not in st.session_state:
    st.session_state.search_results = None
if "search_query_last" not in st.session_state:
    st.session_state.search_query_last = ""
if "article_result" not in st.session_state:
    st.session_state.article_result = None

dark = st.session_state.dark_mode
lang = st.session_state.lang
T    = TRANSLATIONS[lang]

# ─────────────────────────────────────────────
# Design tokens  (Glassmorphism palette)
# ─────────────────────────────────────────────
if dark:
    BG              = "#0B1120"
    BG_ORBS         = ("radial-gradient(ellipse 80% 60% at 15% 10%, rgba(30,27,75,0.60) 0%, transparent 55%), "
                       "radial-gradient(ellipse 60% 50% at 82% 85%, rgba(99,102,241,0.07) 0%, transparent 55%)")
    SURFACE         = "rgba(30, 41, 59, 0.40)"
    SURFACE2        = "rgba(15, 23, 42, 0.60)"
    BORDER          = "rgba(255, 255, 255, 0.08)"
    BORDER2         = "rgba(255, 255, 255, 0.10)"
    TEXT            = "#F8FAFC"
    TEXT2           = "#94A3B8"
    TEXT3           = "#64748B"
    ACCENT          = "#6366F1"
    ACCENT_HV       = "#4F46E5"
    ACCENT_BG       = "rgba(99,102,241,0.12)"
    CARD_SHD        = "0 2px 8px rgba(0,0,0,0.35)"
    CARD_SHD2       = "0 8px 32px rgba(0,0,0,0.50)"
    INPUT_BG        = "rgba(11, 17, 32, 0.70)"
    INPUT_BDR       = "rgba(255, 255, 255, 0.10)"
    MUTED_BG        = "rgba(15, 23, 42, 0.50)"
    BLUR            = "blur(12px)"
    TAG_BG          = "rgba(30,41,59,0.60)"
    TAG_TEXT        = "#64748B"
    CARD_BG         = "rgba(30, 41, 59, 0.40)"
    HERO_TITLE_GRAD = "linear-gradient(135deg, #F8FAFC 0%, #A5B4FC 100%)"
else:
    BG              = "#F8FAFC"
    BG_ORBS         = ("radial-gradient(ellipse 70% 55% at 5% 5%, rgba(224,231,255,0.75) 0%, transparent 55%), "
                       "radial-gradient(ellipse 55% 45% at 95% 95%, rgba(199,210,254,0.50) 0%, transparent 50%)")
    SURFACE         = "rgba(255, 255, 255, 0.65)"
    SURFACE2        = "rgba(241, 245, 249, 0.75)"
    BORDER          = "rgba(255, 255, 255, 0.90)"
    BORDER2         = "rgba(0, 0, 0, 0.06)"
    TEXT            = "#0F172A"
    TEXT2           = "#64748B"
    TEXT3           = "#94A3B8"
    ACCENT          = "#4F46E5"
    ACCENT_HV       = "#4338CA"
    ACCENT_BG       = "rgba(79,70,229,0.08)"
    CARD_SHD        = "0 4px 30px rgba(0,0,0,0.05)"
    CARD_SHD2       = "0 8px 32px rgba(0,0,0,0.10)"
    INPUT_BG        = "rgba(255, 255, 255, 0.75)"
    INPUT_BDR       = "rgba(0, 0, 0, 0.08)"
    MUTED_BG        = "rgba(241, 245, 249, 0.65)"
    BLUR            = "blur(16px)"
    TAG_BG          = "rgba(241,245,249,0.80)"
    TAG_TEXT        = "#64748b"
    CARD_BG         = "rgba(255, 255, 255, 0.65)"
    HERO_TITLE_GRAD = "linear-gradient(135deg, #0F172A 0%, #4F46E5 100%)"

# Sidebar tokens — responds to theme
if dark:
    SB_BG    = "rgba(11, 17, 32, 0.75)"
    SB_BDR   = "rgba(255, 255, 255, 0.08)"
    SB_BLUR  = "blur(12px)"
    SB_TEXT  = "#F8FAFC"
    SB_TEXT2 = "#94A3B8"
    SB_MUTED = "#64748B"
    SB_CARD  = "rgba(15, 23, 42, 0.55)"
    SB_STAT  = "rgba(15, 23, 42, 0.60)"
else:
    SB_BG    = "rgba(255, 255, 255, 0.65)"
    SB_BDR   = "rgba(255, 255, 255, 0.90)"
    SB_BLUR  = "blur(16px)"
    SB_TEXT  = "#0F172A"
    SB_TEXT2 = "#64748B"
    SB_MUTED = "#94A3B8"
    SB_CARD  = "rgba(255, 255, 255, 0.55)"
    SB_STAT  = "rgba(255, 255, 255, 0.60)"

# ─────────────────────────────────────────────
# Global CSS  — Glassmorphism
# ─────────────────────────────────────────────
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:ital,opsz,wght@0,14..32,300;0,14..32,400;0,14..32,500;0,14..32,600;0,14..32,700;0,14..32,800;1,14..32,400&display=swap');

/* ── Reset & base ─────────────────────────────── */
*, *::before, *::after {{ box-sizing: border-box; }}

html, body, [class*="css"] {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    letter-spacing: -0.01em;
}}

/* ── Background with ambient mesh gradient orbs ─ */
.stApp {{
    background-color: {BG} !important;
    background-image: {BG_ORBS} !important;
    background-attachment: fixed !important;
    min-height: 100vh !important;
}}
[data-testid="stAppViewContainer"] {{ background: transparent !important; }}
[data-testid="stMain"] {{ background: transparent !important; }}
[data-testid="stHeader"] {{ background: transparent !important; box-shadow: none !important; }}

/* ── Sidebar collapse button (expanded state) ─── */
[data-testid="stSidebarCollapseButton"] button {{
    background: {ACCENT} !important;
    border: 1px solid {ACCENT} !important;
    border-radius: 8px !important;
    color: #ffffff !important;
    box-shadow: 0 2px 8px {ACCENT_BG} !important;
}}
[data-testid="stSidebarCollapseButton"] button:hover {{
    background: {ACCENT_HV} !important;
    border-color: {ACCENT_HV} !important;
    box-shadow: 0 4px 16px rgba(99,102,241,0.45) !important;
}}
[data-testid="stSidebarCollapseButton"] svg {{
    fill: #ffffff !important;
    color: #ffffff !important;
}}

/* ── Sidebar  (glass) ─────────────────────────── */
[data-testid="stSidebar"] {{
    background: {SB_BG} !important;
    backdrop-filter: {SB_BLUR} !important;
    -webkit-backdrop-filter: {SB_BLUR} !important;
    border-right: 1px solid {SB_BDR} !important;
    box-shadow: 4px 0 24px rgba(0, 0, 0, 0.08) !important;
}}
[data-testid="stSidebar"] > div,
[data-testid="stSidebarContent"] {{
    padding: 0 20px 32px !important;
}}
/* All sidebar text */
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span {{ color: {SB_TEXT2} !important; font-size: 13px; }}
[data-testid="stSidebar"] [data-baseweb="typography"],
[data-testid="stSidebar"] [data-testid="stSliderThumbValue"],
[data-testid="stSidebar"] [data-testid="stSlider"] p,
[data-testid="stSidebar"] .stButton button {{ color: {SB_TEXT} !important; }}

/* Sidebar slider */
[data-testid="stSidebar"] .stSlider [data-baseweb="slider"] {{ margin-top: 4px; }}
[data-testid="stSidebar"] .stSlider [data-baseweb="slider"] [role="slider"] {{
    background: {ACCENT} !important;
    border-color: {ACCENT} !important;
}}
[data-testid="stSidebar"] .stSlider [data-baseweb="slider"] [data-testid="stTickBarMin"],
[data-testid="stSidebar"] .stSlider [data-baseweb="slider"] [data-testid="stTickBarMax"] {{
    color: {SB_MUTED} !important;
    font-size: 11px !important;
}}

/* Sidebar selectbox */
[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] > div {{
    background: {SB_CARD} !important;
    border: 1px solid {SB_BDR} !important;
    border-radius: 8px !important;
    color: {SB_TEXT} !important;
    font-size: 13px !important;
}}
[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] > div:focus-within {{
    border-color: {ACCENT} !important;
    box-shadow: 0 0 0 3px {ACCENT_BG} !important;
}}

/* ── Toggle switches (Enhanced Visibility) ──────────────────────────── */
[data-testid="stSidebar"] [data-testid="stToggle"] {{
    background: {SB_CARD} !important;
    border: 1px solid {SB_BDR} !important;
    border-radius: 10px !important;
    padding: 8px 12px !important;
    margin-bottom: 6px !important;
    backdrop-filter: blur(8px) !important;
    -webkit-backdrop-filter: blur(8px) !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    width: 100% !important;
}}
[data-testid="stSidebar"] [data-testid="stToggle"]:hover {{
    border-color: {ACCENT} !important;
    box-shadow: 0 0 0 2px {ACCENT_BG} !important;
}}
[data-testid="stSidebar"] [data-testid="stToggle"] label {{
    font-size: 13px !important;
    font-weight: 500 !important;
    color: {SB_TEXT} !important;
    cursor: pointer !important;
    width: 100% !important;
}}
/* Highly visible inactive track */
[data-testid="stSidebar"] label[data-baseweb="checkbox"] > div:first-child {{
    background-color: rgba(148, 163, 184, 0.4) !important;
}}
/* Vibrant active track */
[data-testid="stSidebar"] label[data-baseweb="checkbox"]:has(input:checked) > div:first-child {{
    background-color: {ACCENT} !important;
    box-shadow: 0 0 8px {ACCENT} !important;
}}
/* Bright white thumb (circle) for strong contrast */
[data-testid="stSidebar"] label[data-baseweb="checkbox"] > div:first-child > div {{
    background-color: #ffffff !important;
    box-shadow: 0 2px 5px rgba(0,0,0,0.5) !important;
}}

/* ── Tabs ─────────────────────────────────────── */
[data-testid="stTabs"] {{
    border-bottom: 1px solid {BORDER} !important;
    margin-bottom: 0;
    gap: 0 !important;
}}
[data-testid="stTabs"] button {{
    font-size: 13.5px !important;
    font-weight: 500 !important;
    color: {TEXT2} !important;
    padding: 11px 20px !important;
    border-radius: 0 !important;
    border: none !important;
    background: transparent !important;
    transition: color 0.2s ease !important;
    margin-bottom: -1px;
    letter-spacing: -0.01em !important;
}}
[data-testid="stTabs"] button:hover {{ color: {TEXT} !important; }}
[data-testid="stTabs"] button[aria-selected="true"] {{
    color: {ACCENT} !important;
    border-bottom: 2px solid {ACCENT} !important;
    font-weight: 600 !important;
}}
[data-testid="stTabsContent"] {{ padding-top: 32px !important; }}

/* ── Text inputs  (glass) ─────────────────────── */
[data-testid="stTextInput"] input {{
    background: {INPUT_BG} !important;
    backdrop-filter: {BLUR} !important;
    -webkit-backdrop-filter: {BLUR} !important;
    border: 1.5px solid {INPUT_BDR} !important;
    border-radius: 10px !important;
    color: {TEXT} !important;
    font-size: 14px !important;
    padding: 11px 15px !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    box-shadow: none !important;
}}
[data-testid="stTextInput"] input:focus {{
    border-color: {ACCENT} !important;
    box-shadow: 0 0 0 3px {ACCENT_BG}, 0 0 22px {ACCENT_BG} !important;
    outline: none !important;
}}
[data-testid="stTextInput"] input::placeholder {{ color: {TEXT3} !important; opacity: 1 !important; }}
[data-testid="stTextInput"] label {{
    color: {TEXT2} !important;
    font-size: 12px !important;
    font-weight: 500 !important;
    letter-spacing: 0.01em !important;
}}

/* ── Buttons  (glass) ─────────────────────────── */
.stButton button {{
    border-radius: 8px !important;
    font-size: 13.5px !important;
    font-weight: 500 !important;
    padding: 9px 18px !important;
    transition: all 0.2s ease !important;
    border: 1px solid {BORDER2} !important;
    background: {SURFACE} !important;
    backdrop-filter: {BLUR} !important;
    -webkit-backdrop-filter: {BLUR} !important;
    color: {TEXT} !important;
    box-shadow: {CARD_SHD} !important;
    letter-spacing: -0.01em !important;
    cursor: pointer !important;
}}
.stButton button:hover {{
    border-color: {ACCENT} !important;
    color: {ACCENT} !important;
    box-shadow: {CARD_SHD2} !important;
    transform: translateY(-1px) !important;
}}
.stButton button:active {{
    transform: translateY(0) !important;
    box-shadow: {CARD_SHD} !important;
}}

/* Primary button variant */
.primary-btn .stButton button {{
    background: {ACCENT} !important;
    border-color: {ACCENT} !important;
    color: #ffffff !important;
    font-weight: 600 !important;
    box-shadow: 0 2px 8px {ACCENT_BG}, 0 4px 20px {ACCENT_BG} !important;
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
}}
.primary-btn .stButton button:hover {{
    background: {ACCENT_HV} !important;
    border-color: {ACCENT_HV} !important;
    color: #ffffff !important;
    box-shadow: 0 4px 24px rgba(99,102,241,0.45) !important;
}}

/* ── Chat input  (glass, fixed to bottom) ─────── */
[data-testid="stBottom"] {{
    position: fixed !important;
    bottom: 0 !important;
    left: 0 !important;
    right: 0 !important;
    z-index: 999 !important;
    padding: 12px 24px 16px !important;
    background: linear-gradient(to top, {BG} 70%, transparent) !important;
    backdrop-filter: {BLUR} !important;
    -webkit-backdrop-filter: {BLUR} !important;
}}
[data-testid="stChatInput"] {{
    border-radius: 14px !important;
    border: 1.5px solid {BORDER2} !important;
    background: {INPUT_BG} !important;
    backdrop-filter: {BLUR} !important;
    -webkit-backdrop-filter: {BLUR} !important;
    box-shadow: {CARD_SHD2}, 0 0 0 1px {ACCENT_BG} !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}}
[data-testid="stChatInput"]:focus-within {{
    border-color: {ACCENT} !important;
    box-shadow: 0 0 0 3px {ACCENT_BG}, {CARD_SHD2}, 0 0 32px {ACCENT_BG} !important;
}}
[data-testid="stChatInput"] textarea {{
    color: {TEXT} !important;
    font-size: 14.5px !important;
    letter-spacing: -0.01em !important;
    background: transparent !important;
}}
[data-testid="stChatInput"] textarea::placeholder {{
    color: {TEXT3} !important;
    opacity: 1 !important;
}}

/* ── Chat message bubbles ─────────────────────── */

/* Clean chat area — extra bottom padding clears the fixed input bar */
[data-testid="stChatMessageContainer"] {{
    background: transparent !important;
    padding: 8px 0 100px !important;
}}

/* Base message row */
[data-testid="stChatMessage"] {{
    display: flex !important;
    flex-direction: row !important;
    align-items: flex-end !important;
    gap: 10px !important;
    background: transparent !important;
    padding: 3px 0 !important;
    border: none !important;
    box-shadow: none !important;
    width: 100% !important;
    max-width: 100% !important;
}}

/* Avatar circular wrapper */
[data-testid="stChatMessageAvatarContent"] {{
    width: 34px !important;
    height: 34px !important;
    min-width: 34px !important;
    border-radius: 50% !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    font-size: 15px !important;
    overflow: hidden !important;
    flex-shrink: 0 !important;
    border: none !important;
}}

/* Assistant avatar: indigo gradient */
[data-testid="stChatMessage"][data-message-author-role="assistant"] [data-testid="stChatMessageAvatarContent"] {{
    background: linear-gradient(135deg, #6366F1, #818CF8) !important;
    box-shadow: 0 2px 8px rgba(99,102,241,0.40) !important;
}}

/* User avatar: subtle surface */
[data-testid="stChatMessage"][data-message-author-role="user"] [data-testid="stChatMessageAvatarContent"] {{
    background: {SURFACE2} !important;
    border: 1px solid {BORDER2} !important;
}}

/* Bubble content — assistant (left-aligned, sharp bottom-left corner) */
[data-testid="stChatMessage"] > div:nth-child(2),
[data-testid="stChatMessage"] [data-testid="stChatMessageContent"] {{
    max-width: 75% !important;
    padding: 11px 16px !important;
    border-radius: 18px 18px 18px 4px !important;
    background: {SURFACE} !important;
    backdrop-filter: {BLUR} !important;
    -webkit-backdrop-filter: {BLUR} !important;
    border: 1px solid {BORDER} !important;
    box-shadow: {CARD_SHD} !important;
    color: {TEXT} !important;
    font-size: 14px !important;
    line-height: 1.65 !important;
    word-break: break-word !important;
}}

/* User message row: flex-direction row-reverse = avatar right, bubble right */
[data-testid="stChatMessage"][data-message-author-role="user"] {{
    flex-direction: row-reverse !important;
    justify-content: flex-start !important;
}}

/* User bubble: accent color, sharp bottom-right corner */
[data-testid="stChatMessage"][data-message-author-role="user"] > div:nth-child(2),
[data-testid="stChatMessage"][data-message-author-role="user"] [data-testid="stChatMessageContent"] {{
    border-radius: 18px 18px 4px 18px !important;
    background: {ACCENT} !important;
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
    border: none !important;
    box-shadow: 0 2px 10px rgba(99,102,241,0.35) !important;
    color: #ffffff !important;
    margin-left: auto !important;
}}

/* Force white text inside user bubble */
[data-testid="stChatMessage"][data-message-author-role="user"] > div:nth-child(2) p,
[data-testid="stChatMessage"][data-message-author-role="user"] > div:nth-child(2) li,
[data-testid="stChatMessage"][data-message-author-role="user"] > div:nth-child(2) span,
[data-testid="stChatMessage"][data-message-author-role="user"] > div:nth-child(2) a,
[data-testid="stChatMessage"][data-message-author-role="user"] [data-testid="stChatMessageContent"] p,
[data-testid="stChatMessage"][data-message-author-role="user"] [data-testid="stChatMessageContent"] li,
[data-testid="stChatMessage"][data-message-author-role="user"] [data-testid="stChatMessageContent"] span {{
    color: #ffffff !important;
}}

/* ── Scrollbar ────────────────────────────────── */
::-webkit-scrollbar {{ width: 5px; height: 5px; }}
::-webkit-scrollbar-track {{ background: transparent; }}
::-webkit-scrollbar-thumb {{ background: {BORDER2}; border-radius: 3px; }}
::-webkit-scrollbar-thumb:hover {{ background: {TEXT3}; }}

/* ── Sidebar collapse / expand toggle ────────── */
[data-testid="collapsedControl"] {{
    display: flex !important;
    visibility: visible !important;
    opacity: 1 !important;
    position: fixed !important;
    top: 50% !important;
    left: 0 !important;
    transform: translateY(-50%) !important;
    background: {SURFACE} !important;
    backdrop-filter: {BLUR} !important;
    -webkit-backdrop-filter: {BLUR} !important;
    border: 1px solid {BORDER2} !important;
    border-radius: 0 8px 8px 0 !important;
    box-shadow: {CARD_SHD} !important;
    color: {TEXT} !important;
    z-index: 99999 !important;
    padding: 12px 6px !important;
    min-width: 24px !important;
    min-height: 48px !important;
    cursor: pointer !important;
}}
[data-testid="collapsedControl"] svg {{
    fill: #ffffff !important;
    color: #ffffff !important;
}}
[data-testid="collapsedControl"]:hover {{
    background: {ACCENT_BG} !important;
    border-color: {ACCENT} !important;
    box-shadow: 0 4px 18px rgba(99,102,241,0.25) !important;
}}

/* ── Misc ─────────────────────────────────────── */
hr {{ border: none !important; border-top: 1px solid {BORDER} !important; margin: 16px 0 !important; }}
footer {{ visibility: hidden; }}
#MainMenu {{ visibility: hidden; }}
[data-testid="stDecoration"] {{ display: none; }}
[data-testid="stAppDeployButton"] {{ display: none; }}

/* ══════════════════════════════════════════════
   Custom components
══════════════════════════════════════════════ */

/* ── Sidebar brand ────────────────────────────── */
.sb-brand {{
    display: flex; align-items: center; gap: 10px;
    padding: 22px 0 18px;
    border-bottom: 1px solid {SB_BDR};
    margin-bottom: 6px;
}}
.sb-brand-icon {{
    width: 34px; height: 34px; border-radius: 9px; flex-shrink: 0;
    background: linear-gradient(135deg, #6366F1, #818CF8);
    display: flex; align-items: center; justify-content: center;
    font-size: 18px; line-height: 1;
    box-shadow: 0 4px 16px rgba(99,102,241,0.40), 0 0 0 1px rgba(129,140,248,0.20);
}}
.sb-brand-name  {{ font-size: 15px; font-weight: 700; color: {SB_TEXT} !important; letter-spacing: -0.4px; }}
.sb-brand-sub   {{ font-size: 11px; color: {SB_TEXT2} !important; margin-top: 2px; letter-spacing: 0.1px; }}

/* ── Sidebar section label ────────────────────── */
.sb-section {{
    font-size: 10.5px; font-weight: 600; letter-spacing: 1px;
    text-transform: uppercase; color: {SB_MUTED} !important;
    margin: 26px 0 10px; padding: 0 2px;
}}

/* ── Sidebar card group  (glass) ──────────────── */
.sb-card {{
    background: {SB_CARD};
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    border: 1px solid {SB_BDR};
    border-radius: 10px; padding: 14px 16px; margin-bottom: 8px;
}}

/* ── Status row  (glass) ──────────────────────── */
.status-row {{
    display: flex; align-items: center; gap: 8px;
    padding: 10px 13px; border-radius: 10px;
    background: {SB_CARD};
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    border: 1px solid {SB_BDR};
    margin-bottom: 4px;
}}
.status-dot {{ width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }}
.dot-ok   {{ background: #22C55E; box-shadow: 0 0 7px rgba(34,197,94,0.65); }}
.dot-err  {{ background: #EF4444; box-shadow: 0 0 7px rgba(239,68,68,0.65); }}
.dot-warn {{ background: #F59E0B; box-shadow: 0 0 7px rgba(245,158,11,0.65); }}
.status-text  {{ font-size: 12.5px !important; color: {SB_TEXT} !important; flex: 1; font-weight: 500; }}
.status-count {{ font-size: 11px !important; color: {SB_TEXT2} !important; }}

/* ── Hero section ─────────────────────────────── */
.hero {{
    text-align: center;
    padding: 64px 24px 44px;
    max-width: 640px;
    margin: 0 auto;
}}
.hero-icon {{
    width: 66px; height: 66px; border-radius: 18px;
    background: linear-gradient(135deg, #6366F1, #818CF8);
    display: flex; align-items: center; justify-content: center;
    font-size: 30px; margin: 0 auto 24px;
    box-shadow: 0 8px 32px rgba(99,102,241,0.45), 0 0 0 1px rgba(129,140,248,0.25);
}}
.hero-title {{
    font-size: 32px; font-weight: 800;
    background: {HERO_TITLE_GRAD};
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    letter-spacing: -1px; margin: 0 0 14px; line-height: 1.2;
}}
.hero-sub {{
    font-size: 15px; color: {TEXT2}; line-height: 1.7;
    max-width: 480px; margin: 0 auto;
    opacity: 0.85;
}}

/* ── Suggestion chips  (glass) ────────────────── */
.suggestions {{ display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-top: 32px; }}
.chip {{
    display: inline-block;
    background: {CARD_BG};
    backdrop-filter: {BLUR};
    -webkit-backdrop-filter: {BLUR};
    border: 1px solid {BORDER};
    border-radius: 22px; padding: 8px 16px;
    font-size: 13px; color: {TEXT2};
    cursor: pointer;
    transition: all 0.2s ease;
    box-shadow: {CARD_SHD};
    white-space: nowrap;
    letter-spacing: -0.01em;
}}
.chip:hover {{
    border-color: {ACCENT}; color: {ACCENT};
    background: {ACCENT_BG};
    box-shadow: 0 4px 18px rgba(99,102,241,0.20);
    transform: translateY(-1px);
}}

/* ── Page header ──────────────────────────────── */
.page-hdr {{
    padding: 0 0 22px; border-bottom: 1px solid {BORDER}; margin-bottom: 28px;
}}
.page-hdr-title {{
    font-size: 21px; font-weight: 700; color: {TEXT};
    letter-spacing: -0.5px; margin: 0 0 5px;
}}
.page-hdr-sub {{ font-size: 13.5px; color: {TEXT2}; margin: 0; line-height: 1.55; }}

/* ── Search hero ──────────────────────────────── */
.search-hero {{ max-width: 600px; margin: 0 auto 36px; text-align: center; padding-top: 16px; }}
.search-hero-title {{
    font-size: 23px; font-weight: 700; color: {TEXT}; letter-spacing: -0.55px; margin: 0 0 8px;
}}
.search-hero-sub {{ font-size: 14.5px; color: {TEXT2}; margin: 0 0 28px; line-height: 1.6; opacity: 0.85; }}

/* ── Result card  (glass) ─────────────────────── */
.rcard {{
    background: {CARD_BG};
    backdrop-filter: {BLUR};
    -webkit-backdrop-filter: {BLUR};
    border: 1px solid {BORDER};
    border-radius: 14px; padding: 18px 22px; margin-bottom: 12px;
    transition: box-shadow 0.2s ease, border-color 0.2s ease, transform 0.2s ease;
    box-shadow: {CARD_SHD};
}}
.rcard:hover {{
    border-color: {ACCENT};
    box-shadow: {CARD_SHD2}, 0 0 0 1px {ACCENT_BG};
    transform: translateY(-2px);
}}
.rcard-top {{
    display: flex; align-items: center; gap: 10px; margin-bottom: 10px;
}}
.rcard-num {{ font-size: 14px; font-weight: 600; color: {TEXT}; letter-spacing: -0.3px; }}
.rcard-body {{ font-size: 13.5px; color: {TEXT2}; line-height: 1.7; }}
.rcard-foot {{
    font-size: 11.5px; color: {TEXT3}; margin-top: 12px;
    padding-top: 11px; border-top: 1px solid {BORDER};
    display: flex; align-items: center; gap: 6px;
}}

/* ── Cited pill ───────────────────────────────── */
.cpill {{
    display: inline-flex; align-items: center; gap: 5px;
    background: {ACCENT_BG};
    border: 1px solid rgba(99,102,241,0.22);
    color: {ACCENT}; border-radius: 6px;
    padding: 3px 10px; font-size: 12px; font-weight: 500;
    margin: 3px 4px 3px 0;
    letter-spacing: -0.01em;
}}

/* ── Article view  (glass) ────────────────────── */
.art-header {{
    background: {SURFACE};
    backdrop-filter: {BLUR};
    -webkit-backdrop-filter: {BLUR};
    border: 1px solid {BORDER};
    border-radius: 14px 14px 0 0; padding: 20px 26px;
    display: flex; align-items: flex-start; justify-content: space-between;
    box-shadow: {CARD_SHD};
}}
.art-num   {{
    font-size: 10.5px; font-weight: 600; color: {TEXT3};
    text-transform: uppercase; letter-spacing: 0.7px; margin-bottom: 5px;
}}
.art-title {{ font-size: 18px; font-weight: 600; color: {TEXT}; margin: 0; letter-spacing: -0.4px; }}
.art-source{{ font-size: 12px; color: {TEXT3}; margin-top: 4px; }}
.art-body {{
    background: {MUTED_BG};
    backdrop-filter: {BLUR};
    -webkit-backdrop-filter: {BLUR};
    border: 1px solid {BORDER}; border-top: none;
    border-radius: 0 0 14px 14px; padding: 24px 28px;
    font-size: 14.5px; color: {TEXT2}; line-height: 1.85;
    white-space: pre-wrap; font-feature-settings: "kern";
}}

/* ── Badge ────────────────────────────────────── */
.badge {{
    display: inline-flex; align-items: center; gap: 4px;
    padding: 3px 9px; border-radius: 6px;
    font-size: 11px; font-weight: 600; letter-spacing: 0.15px;
}}
.badge-CONSTITUTION         {{ background: rgba(37,99,235,0.12);  color: #3b82f6; border: 1px solid rgba(37,99,235,0.22); }}
.badge-LAW                  {{ background: rgba(16,185,129,0.12); color: #10b981; border: 1px solid rgba(16,185,129,0.22); }}
.badge-REGULATION           {{ background: rgba(245,158,11,0.12); color: #f59e0b; border: 1px solid rgba(245,158,11,0.22); }}
.badge-PRESIDENTIAL_DECREES {{ background: rgba(139,92,246,0.12); color: #8b5cf6; border: 1px solid rgba(139,92,246,0.22); }}
.badge-default              {{ background: {TAG_BG}; color: {TAG_TEXT}; border: 1px solid {BORDER}; }}

/* ── Stat grid  (glass) ───────────────────────── */
.stat-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px; }}
.stat-card {{
    background: {SB_STAT};
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    border: 1px solid {SB_BDR};
    border-radius: 10px; padding: 13px 14px;
}}
.stat-val   {{ font-size: 17px; font-weight: 700; color: {SB_TEXT} !important; line-height: 1; letter-spacing: -0.5px; }}
.stat-label {{ font-size: 10px; color: {SB_MUTED} !important; margin-top: 4px; text-transform: uppercase; letter-spacing: 0.6px; }}

/* ── Info row  (glass) ────────────────────────── */
.info-row {{
    display: flex; align-items: center; gap: 6px;
    font-size: 12.5px; color: {TEXT3};
    background: {MUTED_BG};
    backdrop-filter: {BLUR};
    -webkit-backdrop-filter: {BLUR};
    border: 1px solid {BORDER};
    border-radius: 10px; padding: 9px 14px; margin-bottom: 18px;
}}

/* ── Suggestion chip buttons ─────────────────── */
[data-testid="stVerticalBlock"]:has(.chip-trigger) > [data-testid="stHorizontalBlock"] .stButton button {{
    border-radius: 22px !important;
    padding: 8px 16px !important;
    font-size: 13px !important;
    font-weight: 400 !important;
    background: {CARD_BG} !important;
    backdrop-filter: {BLUR} !important;
    -webkit-backdrop-filter: {BLUR} !important;
    border: 1px solid {BORDER} !important;
    color: {TEXT2} !important;
    white-space: normal !important;
    height: auto !important;
    min-height: 36px !important;
    line-height: 1.4 !important;
    letter-spacing: -0.01em !important;
    box-shadow: {CARD_SHD} !important;
    transform: none !important;
}}
[data-testid="stVerticalBlock"]:has(.chip-trigger) > [data-testid="stHorizontalBlock"] .stButton button:hover {{
    border-color: {ACCENT} !important;
    color: {ACCENT} !important;
    background: {ACCENT_BG} !important;
    box-shadow: 0 4px 18px rgba(99,102,241,0.20) !important;
    transform: translateY(-1px) !important;
}}

/* ── Empty state ──────────────────────────────── */
.empty-state {{
    text-align: center; padding: 52px 24px;
    color: {TEXT3}; font-size: 14px;
}}
.empty-icon  {{ font-size: 38px; margin-bottom: 14px; }}
.empty-title {{ font-size: 16px; font-weight: 600; color: {TEXT2}; margin-bottom: 7px; letter-spacing: -0.3px; }}
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def badge(doc_type: str) -> str:
    valid  = ("CONSTITUTION", "LAW", "REGULATION", "PRESIDENTIAL_DECREES")
    cls    = f"badge-{doc_type}" if doc_type in valid else "badge-default"
    icons  = {"CONSTITUTION": "📜", "LAW": "⚖️", "REGULATION": "📋", "PRESIDENTIAL_DECREES": "🏛️"}
    icon   = icons.get(doc_type, "📄")
    label  = T["badge_labels"].get(doc_type, doc_type.replace("_", " ").title())
    return f'<span class="badge {cls}">{icon} {label}</span>'


def cited_pills(items: list[str]) -> str:
    return "".join(f'<span class="cpill">📌 {c}</span>' for c in items)


# ─────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────

with st.sidebar:

    # Brand
    st.markdown(f"""
    <div class="sb-brand">
        <div class="sb-brand-icon">⚖️</div>
        <div>
            <div class="sb-brand-name">AvukatBey</div>
            <div class="sb-brand-sub">{T["brand_sub"]}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # API status
    doc_count = 0
    try:
        health = requests.get(f"{API_BASE}/health", timeout=3).json()
        if health.get("status") == "ok":
            doc_count = health.get("document_count", 0)
            st.markdown(f"""
            <div class="status-row">
                <div class="status-dot dot-ok"></div>
                <span class="status-text">{T["api_online"]}</span>
                <span class="status-count">{doc_count:,} docs</span>
            </div>""", unsafe_allow_html=True)
        else:
            st.markdown(f"""<div class="status-row">
                <div class="status-dot dot-warn"></div>
                <span class="status-text">{T["api_degraded"]}</span>
            </div>""", unsafe_allow_html=True)
    except Exception:
        st.markdown(f"""<div class="status-row">
            <div class="status-dot dot-err"></div>
            <span class="status-text">{T["api_offline"]}</span>
        </div>""", unsafe_allow_html=True)
        st.caption(T["api_start"])

    st.markdown("---")

    # ── Display toggles ───────────────────────
    st.markdown(f'<p class="sb-section">{T["display"]}</p>', unsafe_allow_html=True)

    new_dark = st.toggle(T["dark_label"], value=dark, key="dark_mode_toggle")
    new_tr   = st.toggle(T["lang_label"], value=(lang == "tr"), key="lang_mode_toggle")

    needs_rerun = False
    if new_dark != dark:
        st.session_state.dark_mode = new_dark
        needs_rerun = True
    if new_tr != (lang == "tr"):
        st.session_state.lang = "tr" if new_tr else "en"
        needs_rerun = True
    if needs_rerun:
        st.rerun()

    st.markdown("---")

    # Retrieval settings card
    st.markdown(f'<p class="sb-section">{T["retrieval"]}</p>', unsafe_allow_html=True)
    st.markdown('<div class="sb-card">', unsafe_allow_html=True)
    top_k = st.slider(T["top_results"], min_value=1, max_value=10, value=3, key="top_k_slider")
    st.markdown('</div>', unsafe_allow_html=True)

    # Source filter card
    st.markdown(f'<p class="sb-section">{T["source_filter"]}</p>', unsafe_allow_html=True)
    st.markdown('<div class="sb-card">', unsafe_allow_html=True)
    doc_type_opts = ["All sources", "CONSTITUTION", "LAW", "REGULATION", "PRESIDENTIAL_DECREES"]
    selected_idx  = st.selectbox(
        "Source",
        range(len(doc_type_opts)),
        format_func=lambda i: T["sources_opts"][i],
        label_visibility="collapsed",
    )
    doc_type_filter = None if selected_idx == 0 else doc_type_opts[selected_idx]
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown("---")

    # Stats
    st.markdown(f'<p class="sb-section">{T["index"]}</p>', unsafe_allow_html=True)
    st.markdown(f"""
    <div class="stat-grid">
        <div class="stat-card">
            <div class="stat-val">{doc_count:,}</div>
            <div class="stat-label">{T["chunks"]}</div>
        </div>
        <div class="stat-card">
            <div class="stat-val">5</div>
            <div class="stat-label">{T["sources_stat"]}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown(f'<p class="sb-section">{T["languages_section"]}</p>', unsafe_allow_html=True)
    st.markdown(
        f'<p style="font-size:12px;color:{SB_TEXT2};line-height:1.65">'
        + T["languages_info"].format(SB_TEXT=SB_TEXT)
        + "</p>",
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────
# Tabs
# ─────────────────────────────────────────────

tab_ask, tab_search, tab_article = st.tabs([T["tab_ask"], T["tab_search"], T["tab_article"]])


# ── Tab 1 · Ask ───────────────────────────────

with tab_ask:

    # Hero — only shown when chat is empty
    if not st.session_state.messages:
        st.markdown(f"""
        <div class="hero">
            <div class="hero-icon">⚖️</div>
            <h1 class="hero-title">{T["hero_title"]}</h1>
            <p class="hero-sub">{T["hero_sub"]}</p>
        </div>
        <div class="chip-trigger"></div>
        """, unsafe_allow_html=True)

        suggestions = T["suggestions"]
        for row_start in range(0, len(suggestions), 3):
            row = suggestions[row_start:row_start + 3]
            cols = st.columns(len(row))
            for col, s in zip(cols, row):
                with col:
                    if st.button(s, key=f"chip_{s[:20]}", use_container_width=True):
                        st.session_state.pending_question = s

    # Chat history
    _AVATARS = {"user": "👤", "assistant": "⚖️"}
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"], avatar=_AVATARS.get(msg["role"])):
            st.markdown(msg["content"])
            if msg.get("cited"):
                st.markdown(
                    f'<div style="margin-top:10px">{cited_pills(msg["cited"])}</div>',
                    unsafe_allow_html=True,
                )

    # Input
    question = st.chat_input(T["chat_placeholder"])

    # Chip suggestion click — treat it like a typed question
    if not question and st.session_state.pending_question:
        question = st.session_state.pending_question
        st.session_state.pending_question = None

    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user", avatar="👤"):
            st.markdown(question)

        with st.chat_message("assistant", avatar="⚖️"):
            with st.spinner(T["spinner_ask"]):
                try:
                    resp = requests.post(
                        f"{API_BASE}/ask",
                        json={"question": question, "top_k": top_k},
                        timeout=180,
                    )
                    resp.raise_for_status()
                    data   = resp.json()
                    answer = data.get("answer", T["no_answer"])
                    cited  = data.get("cited_articles", [])

                    st.markdown(answer)
                    if cited:
                        st.markdown(
                            f'<div style="margin-top:10px">{cited_pills(cited)}</div>',
                            unsafe_allow_html=True,
                        )
                    st.session_state.messages.append({
                        "role": "assistant", "content": answer, "cited": cited,
                    })

                except requests.exceptions.Timeout:
                    st.error(T["err_timeout"])
                except requests.exceptions.ConnectionError:
                    st.error(T["err_conn"])
                except Exception as exc:
                    st.error(T["err_generic"].format(exc=exc))

    if st.session_state.messages:
        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        if st.button(T["clear_chat"], key="clear_chat"):
            st.session_state.messages = []
            st.rerun()


# ── Tab 2 · Search ────────────────────────────

with tab_search:

    st.markdown(f"""
    <div class="search-hero">
        <h2 class="search-hero-title">{T["search_title"]}</h2>
        <p class="search-hero-sub">{T["search_sub"].format(doc_count=doc_count)}</p>
    </div>
    """, unsafe_allow_html=True)

    col_q, col_btn = st.columns([6, 1])
    with col_q:
        query = st.text_input(
            "search_query",
            placeholder=T["search_placeholder"],
            label_visibility="collapsed",
        )
    with col_btn:
        st.markdown("<div class='primary-btn'>", unsafe_allow_html=True)
        search_clicked = st.button(T["search_btn"], use_container_width=True, key="search_btn")
        st.markdown("</div>", unsafe_allow_html=True)

    if doc_type_filter:
        st.markdown(
            f'<div class="info-row">{T["filtering_by"]} {badge(doc_type_filter)}</div>',
            unsafe_allow_html=True,
        )

    if search_clicked and query:
        with st.spinner(T["spinner_search"]):
            try:
                payload = {"query": query, "top_k": top_k}
                if doc_type_filter:
                    payload["doc_type"] = doc_type_filter

                resp = requests.post(f"{API_BASE}/search", json=payload, timeout=30)
                resp.raise_for_status()
                st.session_state.search_results = resp.json()
                st.session_state.search_query_last = query

            except requests.exceptions.ConnectionError:
                st.error(T["err_conn2"])
                st.session_state.search_results = None
            except Exception as exc:
                st.error(T["err_generic"].format(exc=exc))
                st.session_state.search_results = None

    if st.session_state.search_results is not None:
        results = st.session_state.search_results
        last_query = st.session_state.search_query_last
        if not results:
            st.markdown(f"""
            <div class="empty-state">
                <div class="empty-icon">🔎</div>
                <div class="empty-title">{T["no_results_title"]}</div>
                <p>{T["no_results_sub"]}</p>
            </div>
            """, unsafe_allow_html=True)
        else:
            n        = len(results)
            plural_s = "s" if (n != 1 and lang == "en") else ""
            st.markdown(
                f'<p style="font-size:13px;color:{TEXT3};margin-bottom:18px">'
                + T["results_label"].format(n=n, s=plural_s, query=last_query, TEXT=TEXT)
                + "</p>",
                unsafe_allow_html=True,
            )
            for i, art in enumerate(results, 1):
                number   = art.get("article_number", "?")
                art_type = art.get("article_type", "main")
                doc_type = art.get("doc_type", "")
                title    = art.get("title", "")
                text     = art.get("text", "")
                label    = T["preamble"] if art_type == "preamble" else T["article_label"].format(n=number)
                preview  = text[:500] + ("…" if len(text) > 500 else "")

                st.markdown(f"""
                <div class="rcard">
                    <div class="rcard-top">
                        <span class="rcard-num">{i}. {label}</span>
                        {badge(doc_type)}
                    </div>
                    <div class="rcard-body">{preview}</div>
                    {"<div class='rcard-foot'>📁 " + title + "</div>" if title else ""}
                </div>
                """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div class="empty-state">
            <div class="empty-icon">🔍</div>
            <div class="empty-title">{T["empty_search_title"]}</div>
            <p>{T["empty_search_sub"]}</p>
        </div>
        """, unsafe_allow_html=True)


# ── Tab 3 · Article Lookup ────────────────────

with tab_article:

    st.markdown(f"""
    <div class="page-hdr">
        <p class="page-hdr-title">{T["lookup_title"]}</p>
        <p class="page-hdr-sub">{T["lookup_sub"]}</p>
    </div>
    """, unsafe_allow_html=True)

    col_n, col_f = st.columns([3, 1])
    with col_n:
        article_number = st.text_input(
            "article_num",
            value="26",
            placeholder=T["article_placeholder"],
            label_visibility="collapsed",
        )
    with col_f:
        st.markdown("<div class='primary-btn'>", unsafe_allow_html=True)
        fetch_clicked = st.button(T["fetch_btn"], use_container_width=True, key="fetch_btn")
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

    if fetch_clicked:
        with st.spinner(T["spinner_fetch"]):
            try:
                resp = requests.get(f"{API_BASE}/article/{article_number}", timeout=10)
                if resp.status_code == 404:
                    st.session_state.article_result = {"not_found": True, "number": article_number}
                else:
                    resp.raise_for_status()
                    st.session_state.article_result = resp.json()

            except requests.exceptions.ConnectionError:
                st.error(T["err_conn2"])
                st.session_state.article_result = None
            except Exception as exc:
                st.error(T["err_generic"].format(exc=exc))
                st.session_state.article_result = None

    if st.session_state.article_result is not None:
        data = st.session_state.article_result
        if data.get("not_found"):
            st.markdown(f"""
            <div class="empty-state">
                <div class="empty-icon">📭</div>
                <div class="empty-title">{T["art_not_found_title"].format(n=data["number"])}</div>
                <p>{T["art_not_found_sub"]}</p>
            </div>
            """, unsafe_allow_html=True)
        else:
            art_type = data.get("article_type", "main")
            number   = data.get("article_number", article_number)
            title    = data.get("title", "")
            content  = data.get("content", "")
            label    = T["preamble"] if art_type == "preamble" else T["article_label"].format(n=number)

            st.markdown(f"""
            <div class="art-header">
                <div>
                    <div class="art-num">{T["turkish_const"]} · {art_type.title()}</div>
                    <div class="art-title">{label}</div>
                    {"<div class='art-source'>📁 " + title + "</div>" if title else ""}
                </div>
                {badge("CONSTITUTION")}
            </div>
            <div class="art-body">{content}</div>
            """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div class="empty-state">
            <div class="empty-icon">📄</div>
            <div class="empty-title">{T["empty_article_title"]}</div>
            <p>{T["empty_article_sub"]}</p>
        </div>
        """, unsafe_allow_html=True)
