"use client"

import { useState } from "react"
import Icon from "./icons"
import { cx, formatNumber, splitUpload } from "../lib/format"
import s from "./ui.module.css"

function SchemaTable({ table, onAsk }) {
  const [open, setOpen] = useState(false)

  return (
    <li className={s.schemaItem}>
      <button
        type="button"
        className={s.schemaRow}
        aria-expanded={open}
        onClick={() => setOpen(o => !o)}
      >
        <Icon name="chevronRight" size={14} className={cx(s.chevron, open && s.chevronOpen)} />
        <span className={s.schemaName}>{table.name}</span>
        <span className={s.schemaCount}>{formatNumber(table.rows)}</span>
      </button>

      {open && (
        <div className={s.schemaDetail}>
          <ul className={s.columnList}>
            {table.columns.map(col => (
              <li key={col.name} title={`${col.name} · ${col.type.toLowerCase()}`}>
                <span className={s.columnName}>{col.name}</span>
                <span className={s.columnType}>{col.type.toLowerCase()}</span>
              </li>
            ))}
          </ul>
          <button type="button" className={s.schemaAsk} onClick={() => onAsk(table.name)}>
            Ask about {table.name}
            <Icon name="arrowRight" size={14} />
          </button>
        </div>
      )}
    </li>
  )
}

function SchemaSection({ schema, onAsk, onRetry }) {
  if (schema.status === "checking" && schema.tables.length === 0) {
    return <p className={s.sideNote}>Loading tables…</p>
  }
  if (schema.status === "offline" || schema.status === "error") {
    return (
      <div className={s.sideNote}>
        {schema.status === "offline" ? "The API is not reachable." : "Could not read the database."}
        <button type="button" className={s.sideLink} onClick={onRetry}>
          <Icon name="refresh" size={14} /> Retry
        </button>
      </div>
    )
  }
  return (
    <ul className={s.schemaList}>
      {schema.tables.map(t => <SchemaTable key={t.name} table={t} onAsk={onAsk} />)}
    </ul>
  )
}

export default function Sidebar({
  open, conversations, activeId, schema,
  onSelect, onNew, onDelete, onAskAbout, onRetrySchema, onClose,
}) {
  return (
    <>
      <aside className={cx(s.sidebar, !open && s.sidebarClosed)} inert={!open} aria-label="Sidebar">
        <div className={s.sidebarInner}>
          <div className={s.brand}>
            <span className={s.brandMark} aria-hidden="true"><Icon name="database" size={16} /></span>
            <span className={s.brandText}>
              <span className={s.wordmark}>DataMind</span>
              <span className={s.brandSub}>SQL analyst</span>
            </span>
          </div>

          <button type="button" className={s.newButton} onClick={onNew}>
            <Icon name="plus" size={16} /> New analysis
          </button>

          <div className={s.sideScroll}>
            <section className={s.sideSection}>
              <h2 className={s.sideLabel}>
                History <span className={s.sideLabelCount}>{conversations.length}</span>
              </h2>
              <ul className={s.historyList}>
                {conversations.map(c => {
                  const active = c.id === activeId
                  const title = splitUpload(c.title)
                  return (
                    <li key={c.id} className={cx(s.historyItem, active && s.historyActive)}>
                      <button
                        type="button"
                        className={s.historyButton}
                        aria-current={active ? "page" : undefined}
                        onClick={() => onSelect(c.id)}
                        title={title.text}
                      >
                        {title.isUpload && <Icon name="fileSheet" size={14} />}
                        {title.text}
                      </button>
                      <button
                        type="button"
                        className={s.historyDelete}
                        aria-label={`Delete “${title.text}”`}
                        title="Delete"
                        onClick={() => onDelete(c.id)}
                      >
                        <Icon name="trash" size={14} />
                      </button>
                    </li>
                  )
                })}
              </ul>
            </section>

            <section className={s.sideSection}>
              <h2 className={s.sideLabel}>
                Schema <span className={s.sideLabelCount}>{schema.tables.length || ""}</span>
              </h2>
              <SchemaSection schema={schema} onAsk={onAskAbout} onRetry={onRetrySchema} />
            </section>
          </div>

          <div className={s.sideFoot}>
            <span>PostgreSQL · read-only user</span>
            {schema.limits && (
              <span>
                {schema.limits.timeout_ms / 1000} s timeout · {formatNumber(schema.limits.max_rows)} row cap
              </span>
            )}
          </div>
        </div>
      </aside>

      {/* Below 900px the sidebar floats over the page; this closes it. */}
      {open && <button type="button" className={s.scrim} aria-label="Close sidebar" onClick={onClose} />}
    </>
  )
}
