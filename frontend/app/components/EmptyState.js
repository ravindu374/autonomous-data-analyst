"use client"

import Icon from "./icons"
import { formatNumber } from "../lib/format"
import s from "./ui.module.css"

// Questions that this database (orders, order_items, payments, products, customers) can answer.
const SUGGESTIONS = [
  "How many orders are there for each order status?",
  "What is the average payment value for each payment type?",
  "Top 5 product categories by total sales",
  "What is the average shipping charge per order item?",
]

function DatabaseSummary({ schema, onRetry }) {
  if (schema.status === "offline" || schema.status === "error") {
    return (
      <div className={s.dbSummary}>
        <p className={s.dbProblem}>
          {schema.status === "offline"
            ? "The API is not reachable. Start the backend on port 8000, then retry."
            : "The API is running but could not read the database."}
        </p>
        <button type="button" className={s.ghostButton} onClick={onRetry}>
          <Icon name="refresh" size={14} /> Retry
        </button>
      </div>
    )
  }

  const total = schema.tables.reduce((sum, t) => sum + (t.rows ?? 0), 0)
  const loading = schema.status === "checking" && schema.tables.length === 0

  return (
    <div className={s.dbSummary}>
      <div className={s.dbFigure}>
        <span className={s.heroNumber}>{loading ? "—" : formatNumber(total)}</span>
        <span className={s.heroLabel}>
          {loading ? "Reading your database…" : `rows across ${schema.tables.length} tables`}
        </span>
      </div>
      {!loading && (
        <table className={s.dbTable}>
          <tbody>
            {schema.tables.map(t => (
              <tr key={t.name}>
                <th scope="row">{t.name}</th>
                <td>{t.columns.length} cols</td>
                <td>{formatNumber(t.rows)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}

export default function EmptyState({ schema, onAsk, onUpload, onRetry, disabled }) {
  return (
    <section className={s.empty}>
      <p className={s.emptyOverline}>Text-to-SQL analyst · PostgreSQL</p>
      <h1 className={s.headline}>Ask your database a question.</h1>
      <p className={s.lede}>
        Write it in plain English. DataMind finds the relevant tables, writes read-only SQL,
        runs it, and explains what the numbers say.
      </p>

      <DatabaseSummary schema={schema} onRetry={onRetry} />

      <h2 className={s.overline}>Try asking</h2>
      <ul className={s.suggestions}>
        {SUGGESTIONS.map(q => (
          <li key={q}>
            <button type="button" className={s.suggestion} onClick={() => onAsk(q)} disabled={disabled}>
              <span>{q}</span>
              <Icon name="arrowRight" size={16} />
            </button>
          </li>
        ))}
        <li>
          <button type="button" className={s.suggestion} onClick={onUpload} disabled={disabled}>
            <span className={s.suggestionAlt}>
              <Icon name="paperclip" size={16} />
              Or analyze a CSV file instead
            </span>
            <Icon name="arrowRight" size={16} />
          </button>
        </li>
      </ul>
    </section>
  )
}
