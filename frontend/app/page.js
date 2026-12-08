"use client"

import { useState, useRef, useEffect } from "react"
import axios from "axios"
import s from "./page.module.css"

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
const STORAGE_KEY = "datamind_conversations_v1"

// ── SQL syntax highlighter ────────────────────────────────────────────────────
// One pass over the SQL: every token is wrapped exactly once and all text is
// HTML-escaped, because the result is rendered with dangerouslySetInnerHTML.
const SQL_TOKEN = /(--[^\n]*|\/\*[\s\S]*?\*\/)|('(?:[^']|'')*')|\b(GROUP\s+BY|ORDER\s+BY|SELECT|FROM|WHERE|JOIN|LEFT|RIGHT|INNER|OUTER|ON|HAVING|LIMIT|OFFSET|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|TABLE|INDEX|DROP|ALTER|AS|AND|OR|NOT|IN|EXISTS|BETWEEN|LIKE|IS|NULL|DISTINCT|COUNT|SUM|AVG|MIN|MAX|CASE|WHEN|THEN|ELSE|END|WITH|UNION|ALL|BY|ASC|DESC)\b|\b(COALESCE|ISNULL|NVL|CAST|CONVERT|DATE|NOW|ROUND|FLOOR|CEIL|LENGTH|SUBSTR|TRIM|UPPER|LOWER|CONCAT|REPLACE|EXTRACT|DATE_TRUNC)\b|\b(\d+(?:\.\d+)?)\b|([=<>!]+|[+\-*/%])/gi
const SQL_CLASS = ["comment", "string", "keyword", "function", "number", "operator"]

function escapeHtml(text) {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
}

function highlightSQL(sql) {
  if (!sql) return ""
  let html = ""
  let last = 0
  for (const m of sql.matchAll(SQL_TOKEN)) {
    const kind = SQL_CLASS[m.slice(1).findIndex(g => g !== undefined)]
    html += escapeHtml(sql.slice(last, m.index))
    html += `<span class="sql-${kind}">${escapeHtml(m[0])}</span>`
    last = m.index + m[0].length
  }
  return html + escapeHtml(sql.slice(last))
}

const pad2 = n => String(n).padStart(2, "0")

// A short serial for the query slip, taken from the message id.
function slipNumber(id) {
  return String(id ?? "").replace(/[^0-9a-z]/gi, "").slice(0, 4).toUpperCase() || "0000"
}

// ── Result ledger ─────────────────────────────────────────────────────────────
function ResultTable({ rows, columns, truncated }) {
  if (!rows || rows.length === 0) return null
  const first = rows[0]
  const arrayRows = Array.isArray(first)
  const cols = columns?.length
    ? columns
    : arrayRows ? first.map((_, i) => `column ${i + 1}`) : Object.keys(first)
  const cell = (row, i) => (arrayRows ? row[i] : row[cols[i]])
  const numeric = cols.map((_, i) => typeof cell(first, i) === "number")
  const display = rows.slice(0, 10)
  const total = `${rows.length}${truncated ? "+" : ""}`

  return (
    <div className={s.ledger}>
      <div className={s.ledgerHead}>
        <span className={s.ledgerTitle}>Query results</span>
        <span className={s.badge}>{total} row{rows.length !== 1 ? "s" : ""}</span>
      </div>
      <div className={s.tableWrap}>
        <table className={s.table}>
          <thead>
            <tr>
              <th className={s.rowNo}>#</th>
              {cols.map((col, i) => (
                <th key={i} className={numeric[i] ? s.num : undefined}>{col}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {display.map((row, r) => (
              <tr key={r} style={{ "--i": r }}>
                <td className={s.rowNo}>{r + 1}</td>
                {cols.map((_, i) => {
                  const value = cell(row, i)
                  return (
                    <td key={i} className={numeric[i] ? s.num : undefined}
                      title={value == null ? undefined : String(value)}>
                      {value == null ? <span className={s.null}>null</span> : String(value)}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > 10 && (
        <div className={s.ledgerFoot}>Showing the first 10 of {total} rows</div>
      )}
    </div>
  )
}

// ── Query slip (the generated SQL, printed like a receipt) ─────────────────────
function QuerySlip({ msg, copied, onCopy }) {
  const rowCount = msg.rows?.length || 0
  const blocked = typeof msg.error === "string" && msg.error.startsWith("BLOCKED")
  const outcome = msg.error
    ? (blocked ? "Rejected" : "Failed")
    : `${rowCount}${msg.truncated ? "+" : ""} row${rowCount === 1 ? "" : "s"}`

  return (
    <div className={s.receipt}>
      <div className={s.receiptHead}>
        <span>Query slip · No. {slipNumber(msg.id)}</span>
        <button type="button" onClick={onCopy} className={`${s.copy} ${copied ? s.copied : ""}`}>
          {copied ? "✓ Copied" : "Copy"}
        </button>
      </div>
      <pre className={s.sql} dangerouslySetInnerHTML={{ __html: highlightSQL(msg.sql) }} />
      <div className={s.receiptFoot}>
        <span>{blocked ? "Not executed" : "Read-only transaction"}</span>
        <span>{outcome}</span>
      </div>
    </div>
  )
}

// ── Dataset summary card ───────────────────────────────────────────────────────
function DatasetSummary({ info, missing }) {
  if (!info) return null
  const missingEntries = missing
    ? Object.entries(missing).filter(([, v]) => v > 0)
    : []

  return (
    <div className={s.ledger}>
      <div className={s.ledgerHead}>
        <span className={s.ledgerTitle}>Dataset summary</span>
        <span className={s.badge}>{info.rows} rows · {info.columns} cols</span>
      </div>
      <div className={s.summary}>
        <div className={s.chips}>
          {info.column_names?.map((name, i) => <span key={i} className={s.chip}>{name}</span>)}
        </div>
        {missingEntries.length > 0 && (
          <div className={s.missing}>
            Missing values: {missingEntries.map(([k, v]) => `${k} (${v})`).join(", ")}
          </div>
        )}
      </div>
    </div>
  )
}

// ── Charts, pinned into the ledger ─────────────────────────────────────────────
function ChartGrid({ charts }) {
  if (!charts || charts.length === 0) return null

  return (
    <div className={`${s.charts} ${charts.length > 1 ? s.chartsTwo : ""}`}>
      {charts.map((c, i) => (
        <img key={i} src={`${API}/${c}`} alt="Generated chart" className={s.chart} />
      ))}
    </div>
  )
}

// LLM text often marks emphasis as **bold**: show it bold instead of as asterisks.
function withBold(text) {
  return String(text).split(/\*\*(.+?)\*\*/g).map((part, i) =>
    i % 2 ? <strong key={i}>{part}</strong> : part
  )
}

function Note({ label, report = false, children }) {
  return (
    <div className={`${s.note} ${report ? s.noteReport : ""}`}>
      <span className={s.noteLabel}>{label}</span>
      {withBold(children)}
    </div>
  )
}

function ErrorNote({ error }) {
  const text = String(error)
  return (
    <div className={s.error}>
      <span className={s.errorStamp}>{text.startsWith("BLOCKED") ? "Rejected" : "Error"}</span>
      <span className={s.errorText}>{text}</span>
    </div>
  )
}

function Stamp() {
  return <div className={s.stamp} aria-hidden="true">Dm</div>
}

// ── AI Message ────────────────────────────────────────────────────────────────
function AIMessage({ msg, copiedId, onCopy }) {
  const hasSQL    = !!msg.sql
  const hasRows   = msg.rows && msg.rows.length > 0
  const hasError  = !!msg.error
  const hasExplain = !!msg.explanation
  const hasDatasetInfo = !!msg.datasetInfo
  const hasCharts = msg.charts && msg.charts.length > 0
  const hasReport = !!msg.report
  const plainOnly = !hasSQL && !hasRows && !hasError && !hasExplain &&
    !hasDatasetInfo && !hasCharts && !hasReport && msg.content

  return (
    <div className={s.aiRow}>
      <Stamp />
      <div className={s.aiBody}>
        {hasDatasetInfo && <DatasetSummary info={msg.datasetInfo} missing={msg.missingValues} />}
        {hasCharts && <ChartGrid charts={msg.charts} />}
        {hasReport && <Note label="Dataset report" report>{msg.report}</Note>}
        {hasSQL && (
          <QuerySlip msg={msg} copied={copiedId === msg.id} onCopy={() => onCopy(msg.id, msg.sql)} />
        )}
        {hasRows && <ResultTable rows={msg.rows} columns={msg.columns} truncated={msg.truncated} />}
        {hasError && <ErrorNote error={msg.error} />}
        {hasExplain && <Note label="Analyst’s note">{msg.explanation}</Note>}
        {plainOnly && <Note label="Notice">{msg.content}</Note>}
      </div>
    </div>
  )
}

// ── User Message ──────────────────────────────────────────────────────────────
function UserMessage({ content }) {
  return (
    <div className={s.userRow}>
      <div className={s.userCard}>
        {!String(content).startsWith("📄") && <span className={s.userLabel}>Q.</span>}
        {content}
      </div>
    </div>
  )
}

// ── Thinking indicator: tally marks drawing themselves ────────────────────────
function Thinking({ label = "Querying database…" }) {
  return (
    <div className={s.aiRow}>
      <Stamp />
      <div>
        <div className={s.thinkCard} role="status">
          <svg className={s.tally} viewBox="0 0 34 24" aria-hidden="true">
            <path className={s.tallyMarks} pathLength="100" d="M6 3v18M12 3v18M18 3v18M24 3v18" />
            <path className={s.tallyStrike} pathLength="100" d="M2 17L29 6" />
          </svg>
          <span className={s.thinkLabel}>{label}</span>
        </div>
      </div>
    </div>
  )
}

// ── Icons ─────────────────────────────────────────────────────────────────────
function PanelIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">
      <rect x="3" y="4" width="18" height="16" rx="1" />
      <path d="M9 4v16M5.5 8h1.5M5.5 11h1.5" />
    </svg>
  )
}

function PlusIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round">
      <path d="M12 5v14M5 12h14" />
    </svg>
  )
}

function TrashIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 6h18M8 6V4a2 2 0 012-2h4a2 2 0 012 2v2m3 0-1 14a2 2 0 01-2 2H7a2 2 0 01-2-2L4 6" />
    </svg>
  )
}

function ClipIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21.44 11.05l-9.19 9.19a6 6 0 01-8.49-8.49l9.19-9.19a4 4 0 015.66 5.66l-9.2 9.19a2 2 0 01-2.83-2.83l8.49-8.48" />
    </svg>
  )
}

function SendIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M5 12h14M13 6l6 6-6 6" />
    </svg>
  )
}

// ── Sidebar: the ledger's bookcloth binding ───────────────────────────────────
function Sidebar({ open, conversations, activeId, onSelect, onNew, onDelete }) {
  const total = conversations.length
  const focusable = open ? 0 : -1

  return (
    <aside className={`${s.sidebar} ${open ? "" : s.sidebarClosed}`}>
      <div className={s.sidebarInner}>
        <div className={s.brand}>
          <div className={s.brandKicker}>Autonomous SQL analyst</div>
          <div className={s.brandName}>Data<em>Mind</em></div>
        </div>
        <div className={s.giltRule} />

        <button type="button" className={s.newChat} onClick={onNew} tabIndex={focusable}>
          <PlusIcon /> New chat
        </button>

        <div className={s.listLabel}>
          <span>Folios</span>
          <span>{pad2(total)}</span>
        </div>

        <div className={s.list}>
          {total === 0 && <div className={s.empty}>No conversations yet</div>}

          {conversations.map((c, i) => {
            const active = c.id === activeId
            return (
              <div
                key={c.id}
                role="button"
                tabIndex={focusable}
                aria-current={active ? "true" : undefined}
                className={`${s.item} ${active ? s.itemActive : ""}`}
                onClick={() => onSelect(c.id)}
                onKeyDown={e => {
                  if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(c.id) }
                }}
              >
                <span className={s.itemFolio}>{pad2(total - i)}</span>
                <span className={s.itemTitle}>{c.title}</span>
                <button
                  type="button"
                  className={s.itemDelete}
                  title="Delete conversation"
                  aria-label="Delete conversation"
                  tabIndex={focusable}
                  onClick={(e) => { e.stopPropagation(); onDelete(c.id) }}
                  onKeyDown={(e) => e.stopPropagation()}
                >
                  <TrashIcon />
                </button>
              </div>
            )
          })}
        </div>

        <div className={s.sidebarFoot}>PostgreSQL · read-only access</div>
      </div>
    </aside>
  )
}

// ── Empty-state content ───────────────────────────────────────────────────────
// Questions that this database (orders, order_items, payments, products, customers) can answer.
const SUGGESTIONS = [
  "How many orders are there for each order status?",
  "What is the average payment value for each payment type?",
  "Top 5 product categories by total sales",
  "What is the average shipping charge per order item?",
]

const STEPS = [
  { label: "Your question, in plain English", by: "You" },
  { label: "Find the tables that matter", by: "ChromaDB" },
  { label: "Write the SQL", by: "Llama 3" },
  { label: "Run it, read-only", by: "PostgreSQL" },
  { label: "Explain the answer", by: "Llama 3" },
]

function newId() {
  return (typeof crypto !== "undefined" && crypto.randomUUID)
    ? crypto.randomUUID()
    : String(Date.now() + Math.random())
}

// Older versions numbered messages 1, 2, 3… again after every page load, so
// saved conversations can contain repeated ids. Give each repeat a fresh id.
function withUniqueIds(messages) {
  const seen = new Set()
  return messages.map(m => {
    const msg = (m.id == null || seen.has(m.id)) ? { ...m, id: newId() } : m
    seen.add(msg.id)
    return msg
  })
}

function createConversation() {
  return {
    id: newId(),
    title: "New chat",
    messages: [],
    createdAt: Date.now(),
  }
}

// ── Main Page ─────────────────────────────────────────────────────────────────
export default function Home() {
  const [conversations, setConversations] = useState([])
  const [activeId, setActiveId] = useState(null)
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [hydrated, setHydrated] = useState(false)

  const [question,  setQuestion]  = useState("")
  const [loading,   setLoading]   = useState(false)
  const [loadingLabel, setLoadingLabel] = useState("Querying database…")
  const [copiedId,  setCopiedId]  = useState(null)
  const [inputRows, setInputRows] = useState(1)

  const chatRef  = useRef(null)
  const inputRef = useRef(null)
  const fileInputRef = useRef(null)

  // Load conversations from localStorage on first mount
  useEffect(() => {
    let loaded = []
    try {
      const saved = localStorage.getItem(STORAGE_KEY)
      if (saved) loaded = JSON.parse(saved)
    } catch {}

    if (!Array.isArray(loaded) || loaded.length === 0) {
      const first = createConversation()
      loaded = [first]
    }
    loaded = loaded.map(c => ({ ...c, messages: withUniqueIds(c.messages || []) }))

    setConversations(loaded)
    setActiveId(loaded[0].id)
    setHydrated(true)
  }, [])

  // Persist to localStorage whenever conversations change
  useEffect(() => {
    if (!hydrated) return
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations))
    } catch {}
  }, [conversations, hydrated])

  const activeConversation = conversations.find(c => c.id === activeId) || null
  const messages = activeConversation?.messages || []

  useEffect(() => {
    if (chatRef.current) {
      // Follow the newest message; an empty chat shows the masthead from the top.
      chatRef.current.scrollTop = messages.length ? chatRef.current.scrollHeight : 0
    }
  }, [messages, loading])

  const nextId = newId

  const updateMessages = (updater) => {
    setConversations(prev => prev.map(c => {
      if (c.id !== activeId) return c
      const newMessages = typeof updater === "function" ? updater(c.messages) : updater
      let title = c.title
      if (title === "New chat") {
        const firstUser = newMessages.find(m => m.role === "user")
        if (firstUser?.content) title = firstUser.content.slice(0, 42)
      }
      return { ...c, messages: newMessages, title }
    }))
  }

  const handleNewChat = () => {
    const conv = createConversation()
    setConversations(prev => [conv, ...prev])
    setActiveId(conv.id)
    setQuestion("")
    setInputRows(1)
  }

  const handleSelectConversation = (id) => setActiveId(id)

  const handleDeleteConversation = (id) => {
    setConversations(prev => {
      const filtered = prev.filter(c => c.id !== id)
      return filtered.length === 0 ? [createConversation()] : filtered
    })
  }

  // Keep activeId pointing at a conversation that still exists (e.g. after a delete)
  useEffect(() => {
    if (!hydrated || conversations.length === 0) return
    if (!conversations.find(c => c.id === activeId)) {
      setActiveId(conversations[0].id)
    }
  }, [conversations, activeId, hydrated])

  const handleCopy = (id, sql) => {
    navigator.clipboard.writeText(sql).then(() => {
      setCopiedId(id)
      setTimeout(() => setCopiedId(null), 2000)
    })
  }

  const sendMessage = async (text) => {
    const q = (text || question).trim()
    if (!q || loading) return

    setQuestion("")
    setInputRows(1)
    setLoadingLabel("Querying database…")
    setLoading(true)

    updateMessages(prev => [...prev, { id: nextId(), role: "user", content: q }])

    try {
      const res = await axios.post(`${API}/ask-database`, { question: q })
      const d   = res.data

      updateMessages(prev => [...prev, {
        id:          nextId(),
        role:        "assistant",
        sql:         d.sql        || null,
        columns:     d.result?.columns || null,
        rows:        d.result?.rows  || [],
        truncated:   !!d.result?.truncated,
        error:       d.result?.error || null,
        explanation: d.explanation   || null,
      }])
    } catch {
      updateMessages(prev => [...prev, {
        id:      nextId(),
        role:    "assistant",
        content: "Could not reach the backend. Make sure it is running on port 8000.",
      }])
    } finally {
      setLoading(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage() }
  }

  const uploadDataset = async (file) => {
    if (!file || loading) return
    setLoadingLabel("Analyzing dataset…")
    setLoading(true)

    updateMessages(prev => [...prev, { id: nextId(), role: "user", content: `📄 Uploaded ${file.name}` }])

    const formData = new FormData()
    formData.append("file", file)

    try {
      const res = await axios.post(`${API}/upload-dataset`, formData)
      const d   = res.data

      if (d.error) {
        updateMessages(prev => [...prev, { id: nextId(), role: "assistant", error: d.error }])
      } else {
        updateMessages(prev => [...prev, {
          id:            nextId(),
          role:          "assistant",
          datasetInfo:   d.dataset_info    || null,
          missingValues: d.missing_values  || null,
          charts:        d.charts          || [],
          report:        d.report          || null,
        }])
      }
    } catch {
      updateMessages(prev => [...prev, {
        id:      nextId(),
        role:    "assistant",
        content: "Could not upload dataset. Make sure the backend is running.",
      }])
    } finally {
      setLoading(false)
    }
  }

  const handleFileSelect = (e) => {
    const file = e.target.files?.[0]
    e.target.value = ""
    if (file) uploadDataset(file)
  }

  const handleInput = (e) => {
    setQuestion(e.target.value)
    e.target.style.height = "auto"
    const lines = Math.min(5, Math.ceil(e.target.scrollHeight / 22))
    setInputRows(lines)
    e.target.style.height = ""
  }

  const isEmpty = messages.length === 0
  const activeIndex = conversations.findIndex(c => c.id === activeId)
  const folio = activeIndex >= 0 ? conversations.length - activeIndex : 1
  const queryCount = messages.filter(m => m.role === "user").length
  const today = hydrated
    ? new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" })
    : ""

  return (
    <div className={s.app}>

      <Sidebar
        open={sidebarOpen}
        conversations={conversations}
        activeId={activeId}
        onSelect={handleSelectConversation}
        onNew={handleNewChat}
        onDelete={handleDeleteConversation}
      />

      <main className={s.main}>

        {/* ── Header ── */}
        <header className={s.header}>
          <div className={s.headerLeft}>
            <button
              type="button"
              className={s.toggle}
              onClick={() => setSidebarOpen(o => !o)}
              title={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
              aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            >
              <PanelIcon />
            </button>
            <span className={s.headerFolio}>Folio {pad2(folio)}</span>
            <h2 className={s.headerTitle}>{activeConversation?.title || "New chat"}</h2>
          </div>
          <div className={s.status}>
            <span className={s.statusDot} />
            PostgreSQL · read-only
          </div>
        </header>

        {/* ── Chat area: ruled ledger paper ── */}
        <div ref={chatRef} className={s.chat}>
          <div className={s.column}>

            {/* Empty state: a masthead */}
            {isEmpty && (
              <section className={s.hero}>
                <div className={`${s.kicker} ${s.reveal}`} style={{ "--i": 0 }}>
                  <span>DataMind · Ledger of queries</span>
                  <span>{today}</span>
                </div>
                <div className={s.doubleRule} />

                <h1 className={`${s.headline} ${s.reveal}`} style={{ "--i": 1 }}>
                  Ask your database<br /><em>anything.</em>
                </h1>
                <p className={`${s.deck} ${s.reveal}`} style={{ "--i": 2 }}>
                  Plain English in, SQL out, and the answer explained. Or pin a CSV
                  to the page for an instant chart-and-report breakdown.
                </p>

                <div className={s.heroStamp} aria-hidden="true">
                  <span className={s.heroStampSmall}>PostgreSQL</span>
                  <span className={s.heroStampBig}>Read<br />only</span>
                  <span className={s.heroStampSmall}>verified</span>
                </div>

                <div className={s.steps}>
                  {STEPS.map((step, i) => (
                    <div key={i} className={`${s.step} ${s.reveal}`} style={{ "--i": 3 + i }}>
                      <div className={s.stepNo}>{pad2(i + 1)}</div>
                      <div className={s.stepLabel}>{step.label}</div>
                      <div className={s.stepBy}>{step.by}</div>
                    </div>
                  ))}
                </div>

                <div className={`${s.sectionLabel} ${s.reveal}`} style={{ "--i": 8 }}>Try one of these</div>
                <div className={s.cards}>
                  {SUGGESTIONS.map((q, i) => (
                    <button
                      key={i}
                      type="button"
                      className={`${s.card} ${s.reveal}`}
                      style={{ "--i": 9 + i }}
                      onClick={() => sendMessage(q)}
                    >
                      <span className={s.cardNo}>No. {i + 1}</span>
                      <span className={s.cardText}>{q}</span>
                    </button>
                  ))}
                </div>
                <p className={`${s.uploadHint} ${s.reveal}`} style={{ "--i": 13 }}>
                  …or pin a CSV with the <b>clip</b> below to analyse a dataset.
                </p>
              </section>
            )}

            {/* Messages */}
            {!isEmpty && (
              <div className={s.thread}>
                {messages.map(msg =>
                  msg.role === "user"
                    ? <UserMessage key={msg.id} content={msg.content} />
                    : <AIMessage   key={msg.id} msg={msg} copiedId={copiedId} onCopy={handleCopy} />
                )}
                {loading && <Thinking label={loadingLabel} />}
              </div>
            )}

          </div>
        </div>

        {/* ── Composer ── */}
        <div className={s.composer}>
          <div className={s.composerInner}>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv"
              style={{ display: "none" }}
              onChange={handleFileSelect}
            />

            <button
              type="button"
              className={s.clip}
              onClick={() => fileInputRef.current?.click()}
              disabled={loading}
              title="Upload a CSV dataset"
              aria-label="Upload a CSV dataset"
            >
              <ClipIcon />
            </button>

            <div className={s.field}>
              <textarea
                ref={inputRef}
                className={s.textarea}
                value={question}
                onChange={handleInput}
                onKeyDown={handleKeyDown}
                placeholder="Ask your database a question…"
                aria-label="Question"
                disabled={loading}
                rows={inputRows}
              />
            </div>

            <button
              type="button"
              className={s.send}
              onClick={() => sendMessage()}
              disabled={loading || !question.trim()}
              title="Send"
              aria-label="Send question"
            >
              {loading ? <div className={s.spinner} /> : <SendIcon />}
            </button>
          </div>

          <div className={s.hint}>
            <span><kbd>Enter</kbd> to send · <kbd>Shift</kbd>+<kbd>Enter</kbd> for a new line</span>
            <span>{queryCount} {queryCount === 1 ? "query" : "queries"} in this folio</span>
          </div>
        </div>

      </main>
    </div>
  )
}
