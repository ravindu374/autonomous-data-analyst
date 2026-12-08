"use client"

import { useState, useRef, useEffect } from "react"
import axios from "axios"

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
const STORAGE_KEY = "datamind_conversations_v1"

// ── SQL syntax highlighter ────────────────────────────────────────────────────
function highlightSQL(sql) {
  if (!sql) return ""
  const keywords = /\b(SELECT|FROM|WHERE|JOIN|LEFT|RIGHT|INNER|OUTER|ON|GROUP BY|ORDER BY|HAVING|LIMIT|OFFSET|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|TABLE|INDEX|DROP|ALTER|AS|AND|OR|NOT|IN|EXISTS|BETWEEN|LIKE|IS|NULL|DISTINCT|COUNT|SUM|AVG|MIN|MAX|CASE|WHEN|THEN|ELSE|END|WITH|UNION|ALL|BY)\b/gi
  const functions = /\b(COALESCE|ISNULL|NVL|CAST|CONVERT|DATE|NOW|ROUND|FLOOR|CEIL|LENGTH|SUBSTR|TRIM|UPPER|LOWER|CONCAT|REPLACE)\b/gi
  const strings = /'([^']*)'/g
  const numbers = /\b(\d+\.?\d*)\b/g
  const comments = /(--[^\n]*)|(\/\*[\s\S]*?\*\/)/g
  const operators = /([=<>!]+|[+\-*/%])/g

  return sql
    .replace(comments,   m => `<span class="sql-comment">${m}</span>`)
    .replace(keywords,   m => `<span class="sql-keyword">${m}</span>`)
    .replace(functions,  m => `<span class="sql-function">${m}</span>`)
    .replace(strings,    m => `<span class="sql-string">${m}</span>`)
    .replace(numbers,    m => `<span class="sql-number">${m}</span>`)
    .replace(operators,  m => `<span class="sql-operator">${m}</span>`)
}

// ── Result table ──────────────────────────────────────────────────────────────
function ResultTable({ rows, truncated }) {
  if (!rows || rows.length === 0) return null
  const cols = Object.keys(rows[0])
  const display = rows.slice(0, 10)

  return (
    <div style={{
      marginTop: 16,
      border: "1px solid var(--border2)",
      borderRadius: 10,
      overflow: "hidden",
      background: "var(--bg)",
    }}>
      {/* table header bar */}
      <div style={{
        padding: "8px 14px",
        borderBottom: "1px solid var(--border)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        background: "var(--bg3)",
      }}>
        <span style={{
          fontFamily: "'DM Mono', monospace",
          fontSize: 10,
          letterSpacing: "0.1em",
          textTransform: "uppercase",
          color: "var(--text3)",
        }}>Query Results</span>
        <span style={{
          fontFamily: "'DM Mono', monospace",
          fontSize: 10,
          color: "var(--teal)",
          background: "var(--teal2)",
          border: "1px solid rgba(78,205,196,.2)",
          padding: "2px 8px",
          borderRadius: 99,
        }}>
          {rows.length}{truncated ? "+" : ""} row{rows.length !== 1 ? "s" : ""}
          {rows.length > 10 ? " · showing 10" : ""}
        </span>
      </div>

      <div style={{ overflowX: "auto" }}>
        <table style={{
          width: "100%",
          borderCollapse: "collapse",
          fontFamily: "'DM Mono', monospace",
          fontSize: 12,
        }}>
          <thead>
            <tr style={{ borderBottom: "1px solid var(--border2)" }}>
              {cols.map(col => (
                <th key={col} style={{
                  padding: "10px 14px",
                  textAlign: "left",
                  color: "var(--gold)",
                  fontWeight: 500,
                  background: "var(--bg3)",
                  whiteSpace: "nowrap",
                  letterSpacing: "0.04em",
                  fontSize: 11,
                }}>{col}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {display.map((row, i) => (
              <tr key={i} style={{
                borderBottom: i < display.length - 1 ? "1px solid var(--border)" : "none",
                background: i % 2 === 0 ? "transparent" : "rgba(255,255,255,0.015)",
                transition: "background .15s",
              }}
                onMouseEnter={e => e.currentTarget.style.background = "rgba(232,201,109,0.04)"}
                onMouseLeave={e => e.currentTarget.style.background = i % 2 === 0 ? "transparent" : "rgba(255,255,255,0.015)"}
              >
                {cols.map(col => (
                  <td key={col} style={{
                    padding: "9px 14px",
                    color: "var(--text2)",
                    whiteSpace: "nowrap",
                    maxWidth: 240,
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}>
                    {row[col] === null
                      ? <span style={{ color: "var(--text3)", fontStyle: "italic" }}>null</span>
                      : String(row[col])
                    }
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ── SQL Code Block ────────────────────────────────────────────────────────────
function SQLBlock({ sql, copied, onCopy }) {
  return (
    <div style={{
      marginTop: 4,
      border: "1px solid var(--border2)",
      borderRadius: 10,
      overflow: "hidden",
      background: "var(--bg)",
    }}>
      {/* header bar */}
      <div style={{
        padding: "7px 14px",
        borderBottom: "1px solid var(--border)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        background: "var(--bg3)",
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <div style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--red)", opacity: .7 }} />
          <div style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--gold)", opacity: .7 }} />
          <div style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--green)", opacity: .7 }} />
          <span style={{
            fontFamily: "'DM Mono', monospace",
            fontSize: 10,
            letterSpacing: "0.1em",
            textTransform: "uppercase",
            color: "var(--text3)",
            marginLeft: 4,
          }}>SQL</span>
        </div>
        <button
          onClick={onCopy}
          style={{
            background: "none",
            border: "none",
            cursor: "pointer",
            fontFamily: "'DM Mono', monospace",
            fontSize: 10,
            color: copied ? "var(--teal)" : "var(--text3)",
            letterSpacing: "0.05em",
            transition: "color .2s",
          }}
        >
          {copied ? "✓ copied" : "copy"}
        </button>
      </div>

      <pre style={{
        padding: "16px 18px",
        fontFamily: "'DM Mono', monospace",
        fontSize: 12.5,
        lineHeight: 1.75,
        overflowX: "auto",
        color: "var(--text2)",
        whiteSpace: "pre-wrap",
        wordBreak: "break-word",
      }}
        dangerouslySetInnerHTML={{ __html: highlightSQL(sql) }}
      />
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
    <div style={{
      border: "1px solid var(--border2)",
      borderRadius: 10,
      overflow: "hidden",
      background: "var(--bg)",
    }}>
      <div style={{
        padding: "8px 14px",
        borderBottom: "1px solid var(--border)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        background: "var(--bg3)",
      }}>
        <span style={{
          fontFamily: "'DM Mono', monospace",
          fontSize: 10,
          letterSpacing: "0.1em",
          textTransform: "uppercase",
          color: "var(--text3)",
        }}>Dataset Summary</span>
        <span style={{
          fontFamily: "'DM Mono', monospace",
          fontSize: 10,
          color: "var(--gold)",
          background: "var(--gold3)",
          border: "1px solid rgba(232,201,109,.2)",
          padding: "2px 8px",
          borderRadius: 99,
        }}>{info.rows} rows · {info.columns} cols</span>
      </div>
      <div style={{ padding: "12px 14px", fontFamily: "'DM Mono', monospace", fontSize: 12, color: "var(--text2)" }}>
        <div style={{ marginBottom: missingEntries.length ? 8 : 0 }}>
          {info.column_names?.join(", ")}
        </div>
        {missingEntries.length > 0 && (
          <div style={{ color: "var(--text3)" }}>
            Missing values: {missingEntries.map(([k, v]) => `${k} (${v})`).join(", ")}
          </div>
        )}
      </div>
    </div>
  )
}

// ── Chart grid ────────────────────────────────────────────────────────────────
function ChartGrid({ charts }) {
  if (!charts || charts.length === 0) return null

  return (
    <div style={{
      marginTop: 12,
      display: "grid",
      gridTemplateColumns: charts.length > 1 ? "1fr 1fr" : "1fr",
      gap: 10,
    }}>
      {charts.map((c, i) => (
        <img
          key={i}
          src={`${API}/${c}`}
          alt="chart"
          style={{
            width: "100%",
            borderRadius: 10,
            border: "1px solid var(--border2)",
            background: "var(--bg)",
          }}
        />
      ))}
    </div>
  )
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

  return (
    <div className="fade-up" style={{ display: "flex", gap: 14, alignItems: "flex-start" }}>

      {/* Avatar */}
      <div style={{
        width: 32, height: 32, borderRadius: 10, flexShrink: 0,
        background: "var(--gold3)",
        border: "1px solid rgba(232,201,109,.25)",
        display: "flex", alignItems: "center", justifyContent: "center",
        fontFamily: "'DM Mono', monospace",
        fontSize: 11, color: "var(--gold)", fontWeight: 500,
        marginTop: 2,
      }}>AI</div>

      <div style={{ flex: 1, minWidth: 0 }}>

        {/* Dataset summary */}
        {hasDatasetInfo && <DatasetSummary info={msg.datasetInfo} missing={msg.missingValues} />}

        {/* Charts */}
        {hasCharts && <ChartGrid charts={msg.charts} />}

        {/* Report */}
        {hasReport && (
          <div style={{
            marginTop: hasDatasetInfo || hasCharts ? 14 : 0,
            padding: "14px 18px",
            background: "var(--bg3)",
            border: "1px solid var(--border)",
            borderLeft: "2px solid var(--teal)",
            borderRadius: "0 10px 10px 0",
            fontSize: 13.5,
            lineHeight: 1.75,
            color: "var(--text2)",
            whiteSpace: "pre-wrap",
          }}>
            {msg.report}
          </div>
        )}

        {/* SQL block */}
        {hasSQL && (
          <SQLBlock
            sql={msg.sql}
            copied={copiedId === msg.id}
            onCopy={() => onCopy(msg.id, msg.sql)}
          />
        )}

        {/* Result table */}
        {hasRows && <ResultTable rows={msg.rows} truncated={msg.truncated} />}

        {/* Error */}
        {hasError && (
          <div style={{
            marginTop: hasSQL ? 12 : 0,
            padding: "12px 16px",
            background: "var(--red2)",
            border: "1px solid rgba(255,107,107,.2)",
            borderRadius: 10,
            fontFamily: "'DM Mono', monospace",
            fontSize: 12,
            color: "var(--red)",
          }}>
            ✗ {msg.error}
          </div>
        )}

        {/* Explanation */}
        {hasExplain && (
          <div style={{
            marginTop: (hasSQL || hasRows || hasError) ? 14 : 0,
            padding: "14px 18px",
            background: "var(--bg3)",
            border: "1px solid var(--border)",
            borderLeft: "2px solid var(--gold)",
            borderRadius: "0 10px 10px 0",
            fontSize: 13.5,
            lineHeight: 1.75,
            color: "var(--text2)",
          }}>
            {msg.explanation}
          </div>
        )}

        {/* Plain text fallback */}
        {!hasSQL && !hasRows && !hasError && !hasExplain && !hasDatasetInfo && !hasCharts && !hasReport && msg.content && (
          <div style={{
            padding: "12px 16px",
            background: "var(--bg3)",
            border: "1px solid var(--border)",
            borderLeft: "2px solid var(--gold)",
            borderRadius: "0 10px 10px 0",
            fontSize: 13.5,
            lineHeight: 1.75,
            color: "var(--text2)",
          }}>
            {msg.content}
          </div>
        )}
      </div>
    </div>
  )
}

// ── User Message ──────────────────────────────────────────────────────────────
function UserMessage({ content }) {
  return (
    <div className="fade-up" style={{ display: "flex", justifyContent: "flex-end" }}>
      <div style={{
        maxWidth: "65%",
        padding: "11px 16px",
        background: "var(--bg4)",
        border: "1px solid var(--border2)",
        borderRadius: "14px 14px 4px 14px",
        fontSize: 14,
        lineHeight: 1.65,
        color: "var(--text)",
      }}>
        {content}
      </div>
    </div>
  )
}

// ── Thinking indicator ────────────────────────────────────────────────────────
function Thinking({ label = "Querying database…" }) {
  return (
    <div className="fade-up" style={{ display: "flex", gap: 14, alignItems: "flex-start" }}>
      <div style={{
        width: 32, height: 32, borderRadius: 10, flexShrink: 0,
        background: "var(--gold3)",
        border: "1px solid rgba(232,201,109,.25)",
        display: "flex", alignItems: "center", justifyContent: "center",
        fontFamily: "'DM Mono', monospace",
        fontSize: 11, color: "var(--gold)", fontWeight: 500,
      }}>AI</div>
      <div style={{
        padding: "14px 18px",
        background: "var(--bg3)",
        border: "1px solid var(--border)",
        borderRadius: 10,
        display: "flex", alignItems: "center", gap: 6,
      }}>
        {[0, 1, 2].map(i => (
          <div key={i} style={{
            width: 6, height: 6, borderRadius: "50%",
            background: "var(--gold)",
            animation: `dotPulse 1.4s ease ${i * 0.2}s infinite`,
          }} />
        ))}
        <span style={{
          marginLeft: 6,
          fontFamily: "'DM Mono', monospace",
          fontSize: 12,
          color: "var(--text3)",
          letterSpacing: "0.04em",
        }}>{label}</span>
      </div>
    </div>
  )
}

// ── Icons ─────────────────────────────────────────────────────────────────────
function LogoMark({ size = 30, iconSize = 14 }) {
  return (
    <div style={{
      width: size, height: size, borderRadius: 8, flexShrink: 0,
      background: "var(--gold3)",
      border: "1px solid rgba(232,201,109,.3)",
      display: "flex", alignItems: "center", justifyContent: "center",
    }}>
      <svg width={iconSize} height={iconSize} viewBox="0 0 14 14" fill="none">
        <rect x="1" y="1" width="5" height="5" rx="1" fill="var(--gold)" opacity=".8"/>
        <rect x="8" y="1" width="5" height="5" rx="1" fill="var(--gold)" opacity=".5"/>
        <rect x="1" y="8" width="5" height="5" rx="1" fill="var(--gold)" opacity=".5"/>
        <rect x="8" y="8" width="5" height="5" rx="1" fill="var(--gold)" opacity=".3"/>
      </svg>
    </div>
  )
}

function MenuIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--text2)" strokeWidth="2" strokeLinecap="round">
      <path d="M3 6h18M3 12h18M3 18h18" />
    </svg>
  )
}

function PlusIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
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

function ChatIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 11.5a8.38 8.38 0 01-.9 3.8 8.5 8.5 0 01-7.6 4.7 8.38 8.38 0 01-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 01-.9-3.8 8.5 8.5 0 014.7-7.6 8.38 8.38 0 013.8-.9h.5a8.48 8.48 0 018 8v.5z" />
    </svg>
  )
}

// ── Sidebar ───────────────────────────────────────────────────────────────────
function Sidebar({ open, conversations, activeId, onSelect, onNew, onDelete }) {
  return (
    <div style={{
      width: open ? 268 : 0,
      flexShrink: 0,
      overflow: "hidden",
      transition: "width .22s cubic-bezier(.22,.68,0,1)",
      position: "relative",
      zIndex: 3,
    }}>
      <div style={{
        width: 268,
        height: "100%",
        display: "flex",
        flexDirection: "column",
        background: "var(--bg2)",
        borderRight: "1px solid var(--border)",
      }}>
        {/* Brand */}
        <div style={{ padding: "18px 16px 14px", display: "flex", alignItems: "center", gap: 10 }}>
          <LogoMark />
          <div>
            <div style={{
              fontFamily: "'Syne', sans-serif",
              fontWeight: 800, fontSize: 15,
              letterSpacing: "-0.02em",
              color: "var(--text)",
            }}>DataMind</div>
            <div style={{
              fontFamily: "'DM Mono', monospace",
              fontSize: 9.5, color: "var(--text3)",
              letterSpacing: "0.06em",
              marginTop: 1,
            }}>AUTONOMOUS SQL ANALYST</div>
          </div>
        </div>

        {/* New chat */}
        <div style={{ padding: "4px 12px 14px" }}>
          <button
            onClick={onNew}
            style={{
              width: "100%",
              display: "flex", alignItems: "center", gap: 8,
              padding: "10px 12px",
              background: "var(--gold3)",
              border: "1px solid rgba(232,201,109,.25)",
              borderRadius: 10,
              color: "var(--gold)",
              fontFamily: "'DM Sans', sans-serif",
              fontSize: 13, fontWeight: 500,
              cursor: "pointer",
              transition: "background .15s",
            }}
            onMouseEnter={e => e.currentTarget.style.background = "rgba(232,201,109,.16)"}
            onMouseLeave={e => e.currentTarget.style.background = "var(--gold3)"}
          >
            <PlusIcon /> New chat
          </button>
        </div>

        {/* Conversation list */}
        <div style={{ flex: 1, overflowY: "auto", padding: "0 8px 12px" }}>
          <div style={{
            fontFamily: "'DM Mono', monospace",
            fontSize: 9.5, color: "var(--text3)",
            letterSpacing: "0.1em", textTransform: "uppercase",
            padding: "8px 8px 6px",
          }}>Recent</div>

          {conversations.length === 0 && (
            <div style={{
              padding: "10px 8px",
              fontFamily: "'DM Sans', sans-serif",
              fontSize: 12.5, color: "var(--text3)",
            }}>No conversations yet</div>
          )}

          {conversations.map(c => {
            const active = c.id === activeId
            return (
              <div
                key={c.id}
                onClick={() => onSelect(c.id)}
                className="conv-item"
                style={{
                  display: "flex", alignItems: "center", gap: 8,
                  padding: "9px 10px",
                  borderRadius: 8,
                  cursor: "pointer",
                  background: active ? "var(--bg4)" : "transparent",
                  color: active ? "var(--text)" : "var(--text2)",
                  marginBottom: 2,
                  transition: "background .12s",
                }}
                onMouseEnter={e => { if (!active) e.currentTarget.style.background = "var(--bg3)" }}
                onMouseLeave={e => { if (!active) e.currentTarget.style.background = "transparent" }}
              >
                <span style={{ color: active ? "var(--gold)" : "var(--text3)", flexShrink: 0, display: "flex" }}>
                  <ChatIcon />
                </span>
                <span style={{
                  flex: 1, minWidth: 0,
                  overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
                  fontFamily: "'DM Sans', sans-serif",
                  fontSize: 13,
                }}>{c.title}</span>
                <button
                  onClick={(e) => { e.stopPropagation(); onDelete(c.id) }}
                  title="Delete conversation"
                  style={{
                    flexShrink: 0,
                    width: 22, height: 22,
                    display: "flex", alignItems: "center", justifyContent: "center",
                    background: "transparent",
                    border: "none",
                    borderRadius: 6,
                    color: "var(--text3)",
                    cursor: "pointer",
                  }}
                  onMouseEnter={e => { e.currentTarget.style.color = "var(--red)"; e.currentTarget.style.background = "var(--red2)" }}
                  onMouseLeave={e => { e.currentTarget.style.color = "var(--text3)"; e.currentTarget.style.background = "transparent" }}
                >
                  <TrashIcon />
                </button>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}

// ── Suggestions ───────────────────────────────────────────────────────────────
const SUGGESTIONS = [
  "Show me the top 10 customers by revenue",
  "How many orders were placed last month?",
  "What are the most popular products?",
  "Show total sales grouped by region",
]

function createConversation() {
  return {
    id: (typeof crypto !== "undefined" && crypto.randomUUID) ? crypto.randomUUID() : String(Date.now() + Math.random()),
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
  let msgIdCounter = useRef(0)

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
      chatRef.current.scrollTop = chatRef.current.scrollHeight
    }
  }, [messages, loading])

  const nextId = () => ++msgIdCounter.current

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

  return (
    <>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Syne:wght@700;800&family=DM+Sans:wght@300;400;500&family=DM+Mono:wght@300;400;500&display=swap');
        textarea:focus { outline: none; border-color: var(--gold) !important; }
        textarea::placeholder { color: var(--text3); }
        textarea { field-sizing: content; }
      `}</style>

      <div style={{
        height: "100vh",
        display: "flex",
        background: "var(--bg)",
        position: "relative",
        overflow: "hidden",
      }}>

        {/* ── Sidebar ── */}
        <Sidebar
          open={sidebarOpen}
          conversations={conversations}
          activeId={activeId}
          onSelect={handleSelectConversation}
          onNew={handleNewChat}
          onDelete={handleDeleteConversation}
        />

        {/* ── Main column ── */}
        <div style={{
          flex: 1, minWidth: 0,
          display: "flex", flexDirection: "column",
          position: "relative",
        }}>

          {/* ── Background grid ── */}
          <div style={{
            position: "absolute", inset: 0, zIndex: 0, pointerEvents: "none",
            backgroundImage: `
              linear-gradient(rgba(255,255,255,0.018) 1px, transparent 1px),
              linear-gradient(90deg, rgba(255,255,255,0.018) 1px, transparent 1px)
            `,
            backgroundSize: "40px 40px",
            maskImage: "radial-gradient(ellipse 80% 80% at 50% 40%, black 40%, transparent 100%)",
          }} />

          {/* ── Gold glow orb ── */}
          <div style={{
            position: "absolute", width: 600, height: 300,
            top: -80, left: "50%", transform: "translateX(-50%)",
            background: "radial-gradient(ellipse, rgba(232,201,109,0.06) 0%, transparent 70%)",
            pointerEvents: "none", zIndex: 0,
          }} />

          {/* ── Header ── */}
          <header style={{
            position: "relative", zIndex: 2, flexShrink: 0,
            borderBottom: "1px solid var(--border)",
            padding: "14px 24px",
            display: "flex", alignItems: "center", justifyContent: "space-between",
            background: "rgba(12,12,14,0.85)",
            backdropFilter: "blur(12px)",
          }}>
            <div style={{ display: "flex", alignItems: "center", gap: 14, minWidth: 0 }}>
              <button
                onClick={() => setSidebarOpen(o => !o)}
                title={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
                style={{
                  width: 32, height: 32, flexShrink: 0,
                  display: "flex", alignItems: "center", justifyContent: "center",
                  background: "var(--bg3)",
                  border: "1px solid var(--border2)",
                  borderRadius: 8,
                  cursor: "pointer",
                }}
              >
                <MenuIcon />
              </button>
              <div style={{
                fontFamily: "'DM Sans', sans-serif",
                fontSize: 14, fontWeight: 500,
                color: "var(--text)",
                overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
              }}>
                {activeConversation?.title || "New chat"}
              </div>
            </div>

            {/* Status pill */}
            <div style={{
              display: "flex", alignItems: "center", gap: 7, flexShrink: 0,
              padding: "5px 12px",
              background: "var(--bg3)",
              border: "1px solid var(--border2)",
              borderRadius: 99,
            }}>
              <div style={{
                width: 6, height: 6, borderRadius: "50%",
                background: "var(--teal)",
                boxShadow: "0 0 6px var(--teal)",
                animation: "glow 2s ease infinite",
              }} />
              <span style={{
                fontFamily: "'DM Mono', monospace",
                fontSize: 10, color: "var(--text2)",
                letterSpacing: "0.06em",
              }}>PostgreSQL · Connected</span>
            </div>
          </header>

          {/* ── Chat area ── */}
          <div
            ref={chatRef}
            style={{
              flex: 1, overflowY: "auto", position: "relative", zIndex: 1,
              padding: "32px 0",
              display: "flex", flexDirection: "column",
              scrollBehavior: "smooth",
            }}
          >
            <div style={{ width: "100%", maxWidth: 760, margin: "0 auto", padding: "0 20px" }}>

              {/* Empty state */}
              {isEmpty && (
                <div className="fade-up" style={{
                  paddingTop: 60,
                  display: "flex", flexDirection: "column",
                  alignItems: "center", gap: 32,
                }}>
                  {/* Hero */}
                  <div style={{ textAlign: "center" }}>
                    <div style={{
                      fontFamily: "'Syne', sans-serif",
                      fontWeight: 800, fontSize: 38,
                      letterSpacing: "-0.03em",
                      lineHeight: 1.1,
                      marginBottom: 14,
                      background: "linear-gradient(135deg, var(--text) 0%, var(--text2) 100%)",
                      WebkitBackgroundClip: "text",
                      WebkitTextFillColor: "transparent",
                      backgroundClip: "text",
                    }}>
                      Ask your database<br />
                      <span style={{
                        background: "linear-gradient(90deg, var(--gold), var(--gold2))",
                        WebkitBackgroundClip: "text",
                        WebkitTextFillColor: "transparent",
                        backgroundClip: "text",
                      }}>anything.</span>
                    </div>
                    <div style={{
                      fontFamily: "'DM Sans', sans-serif",
                      fontSize: 14, color: "var(--text3)",
                      lineHeight: 1.7, maxWidth: 420,
                    }}>
                      Plain English in. SQL out. Results explained.<br/>
                      Or upload a CSV for an instant chart-and-report breakdown.
                    </div>
                  </div>

                  {/* Pipeline visual */}
                  <div style={{
                    display: "flex", alignItems: "center", gap: 0,
                    padding: "14px 20px",
                    background: "var(--bg2)",
                    border: "1px solid var(--border)",
                    borderRadius: 14,
                    overflowX: "auto",
                  }}>
                    {[
                      { icon: "✦", label: "Question", color: "var(--text2)" },
                      { icon: "→", label: "", color: "var(--text3)", arrow: true },
                      { icon: "⬡", label: "Vector DB", color: "var(--teal)" },
                      { icon: "→", label: "", color: "var(--text3)", arrow: true },
                      { icon: "◈", label: "LLM → SQL", color: "var(--purple)" },
                      { icon: "→", label: "", color: "var(--text3)", arrow: true },
                      { icon: "▤", label: "PostgreSQL", color: "var(--gold)" },
                      { icon: "→", label: "", color: "var(--text3)", arrow: true },
                      { icon: "✎", label: "Explanation", color: "var(--green)" },
                    ].map((step, i) => (
                      step.arrow
                        ? <div key={i} style={{ color: "var(--text3)", fontSize: 12, padding: "0 8px" }}>→</div>
                        : <div key={i} style={{
                            display: "flex", flexDirection: "column",
                            alignItems: "center", gap: 5, padding: "0 4px",
                          }}>
                            <div style={{
                              width: 32, height: 32, borderRadius: 8,
                              background: "var(--bg4)",
                              border: "1px solid var(--border2)",
                              display: "flex", alignItems: "center", justifyContent: "center",
                              fontSize: 14, color: step.color,
                            }}>{step.icon}</div>
                            <div style={{
                              fontFamily: "'DM Mono', monospace",
                              fontSize: 9, color: "var(--text3)",
                              whiteSpace: "nowrap",
                              letterSpacing: "0.05em",
                            }}>{step.label}</div>
                          </div>
                    ))}
                  </div>

                  {/* Suggestions */}
                  <div style={{ width: "100%" }}>
                    <div style={{
                      fontFamily: "'DM Mono', monospace",
                      fontSize: 10, color: "var(--text3)",
                      letterSpacing: "0.1em", textTransform: "uppercase",
                      marginBottom: 12, textAlign: "center",
                    }}>Try asking</div>
                    <div style={{
                      display: "grid",
                      gridTemplateColumns: "1fr 1fr",
                      gap: 10,
                    }}>
                      {SUGGESTIONS.map((s, i) => (
                        <button key={i} onClick={() => sendMessage(s)}
                          style={{
                            padding: "13px 16px",
                            background: "var(--bg2)",
                            border: "1px solid var(--border)",
                            borderRadius: 10,
                            color: "var(--text2)",
                            fontFamily: "'DM Sans', sans-serif",
                            fontSize: 13,
                            textAlign: "left",
                            cursor: "pointer",
                            lineHeight: 1.5,
                            transition: "all .18s",
                          }}
                          onMouseEnter={e => {
                            e.currentTarget.style.borderColor = "rgba(232,201,109,.3)"
                            e.currentTarget.style.background = "var(--bg3)"
                            e.currentTarget.style.color = "var(--text)"
                          }}
                          onMouseLeave={e => {
                            e.currentTarget.style.borderColor = "var(--border)"
                            e.currentTarget.style.background = "var(--bg2)"
                            e.currentTarget.style.color = "var(--text2)"
                          }}
                        >
                          <span style={{ color: "var(--gold)", marginRight: 6, fontSize: 11 }}>↗</span>
                          {s}
                        </button>
                      ))}
                    </div>
                    <div style={{
                      marginTop: 10,
                      textAlign: "center",
                      fontFamily: "'DM Mono', monospace",
                      fontSize: 10.5, color: "var(--text3)",
                    }}>
                      or click the <span style={{ color: "var(--gold)" }}>📎 upload</span> icon below to analyze a CSV
                    </div>
                  </div>
                </div>
              )}

              {/* Messages */}
              {!isEmpty && (
                <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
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

          {/* ── Input bar ── */}
          <div style={{
            position: "relative", zIndex: 2, flexShrink: 0,
            borderTop: "1px solid var(--border)",
            background: "rgba(12,12,14,0.92)",
            backdropFilter: "blur(16px)",
            padding: "14px 20px 18px",
          }}>
            <div style={{
              maxWidth: 760,
              margin: "0 auto",
              display: "flex",
              gap: 10,
              alignItems: "flex-end",
            }}>

              {/* Hidden file input */}
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv"
                style={{ display: "none" }}
                onChange={handleFileSelect}
              />

              {/* Upload button */}
              <button
                onClick={() => fileInputRef.current?.click()}
                disabled={loading}
                title="Upload CSV dataset"
                style={{
                  width: 46, height: 46, flexShrink: 0,
                  borderRadius: 12,
                  border: "1px solid var(--border2)",
                  background: "var(--bg3)",
                  cursor: loading ? "not-allowed" : "pointer",
                  display: "flex", alignItems: "center", justifyContent: "center",
                  opacity: loading ? 0.5 : 1,
                  transition: "all .2s",
                }}
                onMouseEnter={e => { if (!loading) e.currentTarget.style.borderColor = "rgba(232,201,109,.3)" }}
                onMouseLeave={e => { e.currentTarget.style.borderColor = "var(--border2)" }}
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--gold)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21.44 11.05l-9.19 9.19a6 6 0 01-8.49-8.49l9.19-9.19a4 4 0 015.66 5.66l-9.2 9.19a2 2 0 01-2.83-2.83l8.49-8.48" />
                </svg>
              </button>

              {/* Textarea wrapper */}
              <div style={{
                flex: 1,
                background: "var(--bg3)",
                border: "1px solid var(--border2)",
                borderRadius: 14,
                transition: "border-color .2s",
                overflow: "hidden",
                display: "flex",
                alignItems: "flex-end",
              }}>
                <textarea
                  ref={inputRef}
                  value={question}
                  onChange={handleInput}
                  onKeyDown={handleKeyDown}
                  placeholder="Ask a question about your database…"
                  disabled={loading}
                  rows={inputRows}
                  style={{
                    flex: 1,
                    padding: "12px 16px",
                    background: "transparent",
                    border: "none",
                    color: "var(--text)",
                    fontFamily: "'DM Sans', sans-serif",
                    fontSize: 14,
                    lineHeight: 1.6,
                    resize: "none",
                    minHeight: 46,
                    maxHeight: 140,
                    overflowY: "auto",
                    opacity: loading ? 0.5 : 1,
                  }}
                />
              </div>

              {/* Send button */}
              <button
                onClick={() => sendMessage()}
                disabled={loading || !question.trim()}
                style={{
                  width: 46, height: 46, flexShrink: 0,
                  borderRadius: 12,
                  border: "1px solid rgba(232,201,109,.3)",
                  background: loading || !question.trim()
                    ? "var(--bg4)"
                    : "linear-gradient(135deg, rgba(232,201,109,.2), rgba(232,201,109,.1))",
                  cursor: loading || !question.trim() ? "not-allowed" : "pointer",
                  display: "flex", alignItems: "center", justifyContent: "center",
                  transition: "all .2s",
                  opacity: !question.trim() ? 0.4 : 1,
                }}
                onMouseEnter={e => {
                  if (!loading && question.trim()) {
                    e.currentTarget.style.background = "rgba(232,201,109,.25)"
                    e.currentTarget.style.transform = "translateY(-1px)"
                  }
                }}
                onMouseLeave={e => {
                  e.currentTarget.style.background = loading || !question.trim()
                    ? "var(--bg4)"
                    : "linear-gradient(135deg, rgba(232,201,109,.2), rgba(232,201,109,.1))"
                  e.currentTarget.style.transform = "translateY(0)"
                }}
              >
                {loading
                  ? <div style={{
                      width: 16, height: 16,
                      border: "1.5px solid var(--border2)",
                      borderTopColor: "var(--gold)",
                      borderRadius: "50%",
                      animation: "spin .7s linear infinite",
                    }} />
                  : <svg width="16" height="16" viewBox="0 0 24 24" fill="var(--gold)">
                      <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/>
                    </svg>
                }
              </button>

            </div>

            {/* Hint line */}
            <div style={{
              maxWidth: 760, margin: "8px auto 0",
              display: "flex", justifyContent: "space-between", alignItems: "center",
            }}>
              <span style={{
                fontFamily: "'DM Mono', monospace",
                fontSize: 10, color: "var(--text3)",
                letterSpacing: "0.04em",
              }}>
                Enter ↵ to send · Shift+Enter for new line
              </span>
              <span style={{
                fontFamily: "'DM Mono', monospace",
                fontSize: 10, color: "var(--text3)",
              }}>
                {messages.filter(m => m.role === "user").length} queries
              </span>
            </div>
          </div>

        </div>
      </div>
    </>
  )
}
