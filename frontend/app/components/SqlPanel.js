"use client"

import { useId, useState } from "react"
import Icon from "./icons"
import { cx } from "../lib/format"
import { highlightSQL } from "../lib/sql"
import s from "./ui.module.css"

const STATUS_TEXT = {
  ok: "Ran in a read-only transaction",
  blocked: "Not run: stopped by the read-only guard",
  failed: "Failed when run",
}

// The generated SQL. Closed by default; open when the query was blocked or failed,
// because then the SQL is what the reader needs to look at.
export default function SqlPanel({ sql, status = "ok", copied, onCopy }) {
  const [open, setOpen] = useState(status !== "ok")
  const bodyId = useId()

  return (
    <section className={cx(s.sqlPanel, open && s.sqlPanelOpen)} aria-label="Generated SQL">
      <div className={s.sqlHead}>
        <button
          type="button"
          className={s.sqlToggle}
          aria-expanded={open}
          aria-controls={bodyId}
          onClick={() => setOpen(o => !o)}
        >
          <Icon name="chevronRight" size={14} className={cx(s.chevron, open && s.chevronOpen)} />
          <span className={s.overline}>SQL</span>
          <span className={s.sqlMeta}>{STATUS_TEXT[status]}</span>
        </button>
        <button type="button" className={s.ghostButton} onClick={onCopy}>
          <Icon name={copied ? "check" : "copy"} size={14} />
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      {open && (
        <pre
          id={bodyId}
          className={s.sqlCode}
          dangerouslySetInnerHTML={{ __html: highlightSQL(sql) }}
        />
      )}
    </section>
  )
}
