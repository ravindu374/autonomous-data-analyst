"use client"

import { useState, useRef, useEffect, useCallback } from "react"
import axios from "axios"
import Sidebar from "./components/Sidebar"
import EmptyState from "./components/EmptyState"
import Exchange from "./components/Exchange"
import Composer from "./components/Composer"
import Icon from "./components/icons"
import { cx, PIPELINE_LABEL, splitUpload } from "./lib/format"
import s from "./components/ui.module.css"

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
const STORAGE_KEY = "datamind_conversations_v1"
const NARROW = "(max-width: 900px)"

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

// Pair each question with the answer that follows it.
function toExchanges(messages) {
  const exchanges = []
  for (const msg of messages) {
    if (msg.role === "user") exchanges.push({ key: msg.id, question: msg, answer: null })
    else {
      const last = exchanges[exchanges.length - 1]
      if (last && !last.answer) last.answer = msg
      else exchanges.push({ key: msg.id, question: null, answer: msg })
    }
  }
  return exchanges
}

const STATUS_TEXT = {
  checking:  "Connecting…",
  connected: "PostgreSQL · connected",
  error:     "Database error",
  offline:   "API offline",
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

  // Tables, row counts and query limits from GET /schema-overview.
  const [schema, setSchema] = useState({ status: "checking", tables: [], limits: null })
  // Which pipeline answers (Step 14): the API's default (PIPELINE in backend/.env)
  // until the reader picks one in the composer.
  const [pipeline, setPipeline] = useState(null)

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
    // On a narrow screen the sidebar covers the page, so start with it closed.
    if (window.matchMedia(NARROW).matches) setSidebarOpen(false)
  }, [])

  // Persist to localStorage whenever conversations change
  useEffect(() => {
    if (!hydrated) return
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations))
    } catch {}
  }, [conversations, hydrated])

  const loadSchema = useCallback(async () => {
    setSchema(prev => ({ ...prev, status: "checking" }))
    try {
      const { data } = await axios.get(`${API}/schema-overview`)
      const choice = { pipeline: data.pipeline || null, pipelines: data.pipelines || [] }
      setSchema(data.error
        ? { status: "error", tables: [], limits: null, error: data.error, ...choice }
        : { status: "connected", tables: data.tables || [], limits: data.limits || null, ...choice })
    } catch {
      setSchema({ status: "offline", tables: [], limits: null })
    }
  }, [])

  useEffect(() => { loadSchema() }, [loadSchema])

  const activeConversation = conversations.find(c => c.id === activeId) || null
  const messages = activeConversation?.messages || []
  const activePipeline = pipeline || schema.pipeline || "chess"

  useEffect(() => {
    if (chatRef.current) {
      // Follow the newest message; an empty chat shows the start page from the top.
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

  const closeSidebarIfNarrow = () => {
    if (window.matchMedia(NARROW).matches) setSidebarOpen(false)
  }

  const handleNewChat = () => {
    const conv = createConversation()
    setConversations(prev => [conv, ...prev])
    setActiveId(conv.id)
    setQuestion("")
    setInputRows(1)
    closeSidebarIfNarrow()
  }

  const handleSelectConversation = (id) => {
    setActiveId(id)
    closeSidebarIfNarrow()
  }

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

  // Clicking "Ask about <table>" in the schema list drafts a question to edit or send.
  const handleAskAbout = (table) => {
    setQuestion(`Show 10 sample rows from the ${table} table`)
    setInputRows(1)
    closeSidebarIfNarrow()
    inputRef.current?.focus()
  }

  const sendMessage = async (text) => {
    const q = (text || question).trim()
    if (!q || loading) return

    const started = Date.now()
    setQuestion("")
    setInputRows(1)
    setLoadingLabel(`Querying database with ${PIPELINE_LABEL[activePipeline]}…`)
    setLoading(true)

    updateMessages(prev => [...prev, { id: nextId(), role: "user", content: q, at: started }])

    try {
      const res = await axios.post(`${API}/ask-database`, { question: q, pipeline: activePipeline })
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
        pipeline:    d.pipeline      || activePipeline,
        trace:       d.trace         || null,
        elapsedMs:   Date.now() - started,
      }])
    } catch {
      updateMessages(prev => [...prev, {
        id:      nextId(),
        role:    "assistant",
        content: "Could not reach the backend. Make sure it is running on port 8000.",
        elapsedMs: Date.now() - started,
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
    const started = Date.now()
    setLoadingLabel("Analyzing dataset…")
    setLoading(true)

    updateMessages(prev => [...prev, { id: nextId(), role: "user", content: `📄 Uploaded ${file.name}`, at: started }])

    const formData = new FormData()
    formData.append("file", file)

    try {
      const res = await axios.post(`${API}/upload-dataset`, formData)
      const d   = res.data

      if (d.error) {
        updateMessages(prev => [...prev, { id: nextId(), role: "assistant", error: d.error, elapsedMs: Date.now() - started }])
      } else {
        updateMessages(prev => [...prev, {
          id:            nextId(),
          role:          "assistant",
          datasetInfo:   d.dataset_info    || null,
          missingValues: d.missing_values  || null,
          charts:        d.charts          || [],
          report:        d.report          || null,
          elapsedMs:     Date.now() - started,
        }])
      }
    } catch {
      updateMessages(prev => [...prev, {
        id:      nextId(),
        role:    "assistant",
        content: "Could not upload dataset. Make sure the backend is running.",
        elapsedMs: Date.now() - started,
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
  // Stored titles are cut at 42 characters; the bar has room for the whole first question.
  const topTitle = messages.find(m => m.role === "user")?.content || activeConversation?.title || "New chat"
  const exchanges = toExchanges(messages)
  const lastExchange = exchanges[exchanges.length - 1]

  return (
    <div className={s.app}>

      <Sidebar
        open={sidebarOpen}
        conversations={conversations}
        activeId={activeId}
        schema={schema}
        onSelect={handleSelectConversation}
        onNew={handleNewChat}
        onDelete={handleDeleteConversation}
        onAskAbout={handleAskAbout}
        onRetrySchema={loadSchema}
        onClose={() => setSidebarOpen(false)}
      />

      <main className={s.main}>
        <header className={s.topbar}>
          <button
            type="button"
            className={s.iconButton}
            onClick={() => setSidebarOpen(o => !o)}
            title={sidebarOpen ? "Hide sidebar" : "Show sidebar"}
            aria-label={sidebarOpen ? "Hide sidebar" : "Show sidebar"}
            aria-expanded={sidebarOpen}
          >
            <Icon name="panel" size={18} />
          </button>
          <span className={s.topTitle}>{splitUpload(topTitle).text}</span>
          <button
            type="button"
            className={s.statusChip}
            onClick={loadSchema}
            title={schema.error || "Check the connection again"}
          >
            <span
              className={cx(
                s.statusDot,
                schema.status === "connected" && s.dotOk,
                (schema.status === "offline" || schema.status === "error") && s.dotBad,
              )}
              aria-hidden="true"
            />
            {STATUS_TEXT[schema.status]}
          </button>
        </header>

        <div ref={chatRef} className={s.scroll}>
          <div className={s.column}>
            {isEmpty ? (
              <EmptyState
                schema={schema}
                onAsk={sendMessage}
                onUpload={() => fileInputRef.current?.click()}
                onRetry={loadSchema}
                disabled={loading}
              />
            ) : (
              <div className={s.thread}>
                {exchanges.map(ex => (
                  <Exchange
                    key={ex.key}
                    question={ex.question}
                    answer={ex.answer}
                    pending={loading && ex === lastExchange && !ex.answer}
                    pendingLabel={loadingLabel}
                    api={API}
                    limits={schema.limits}
                    copiedId={copiedId}
                    onCopy={handleCopy}
                  />
                ))}
              </div>
            )}
          </div>
        </div>

        <Composer
          inputRef={inputRef}
          fileInputRef={fileInputRef}
          question={question}
          rows={inputRows}
          loading={loading}
          limits={schema.limits}
          pipeline={activePipeline}
          pipelines={schema.pipelines || []}
          onPipeline={setPipeline}
          onInput={handleInput}
          onKeyDown={handleKeyDown}
          onSend={() => sendMessage()}
          onFileSelect={handleFileSelect}
        />
      </main>
    </div>
  )
}
