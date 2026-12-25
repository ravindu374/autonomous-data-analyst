"use client"

import { useId, useState } from "react"
import Icon from "./icons"
import { cx, formatNumber } from "../lib/format"
import s from "./ui.module.css"

// A revision problem as one short line: "Failed: column x does not exist", "No rows", "Ran".
function attemptText(problem) {
  if (!problem) return { ok: true, text: "Ran" }
  if (problem.startsWith("It ran without an error but returned no rows")) return { ok: false, text: "Ran, but returned no rows" }
  const line = problem.split("\n")[0].replace(/^\([\w.]+\)\s*/, "")
  return { ok: false, text: `Failed: ${line}` }
}

const seconds = (value) => (value == null ? "" : `${value.toFixed(1)} s`)

// How the CHESS pipeline reached its SQL (Step 14): keywords, stored values that
// match them, the columns it chose from the whole schema, and each SQL attempt.
// Closed by default, like the SQL panel; the figures come from the API's trace.
export default function TracePanel({ trace }) {
  const [open, setOpen] = useState(false)
  const bodyId = useId()
  const { keywords = [], values = [], schema = {}, attempts = [], seconds: time = {} } = trace
  const total = Object.values(time).reduce((sum, v) => sum + (v || 0), 0)
  const meta = [
    `${schema.columns?.length ?? 0} of ${formatNumber(schema.total_columns)} columns`,
    `${attempts.length} SQL ${attempts.length === 1 ? "attempt" : "attempts"}`,
    seconds(total),
  ].join(" · ")

  return (
    <section className={s.sqlPanel} aria-label="How CHESS answered">
      <div className={s.sqlHead}>
        <button
          type="button"
          className={s.sqlToggle}
          aria-expanded={open}
          aria-controls={bodyId}
          onClick={() => setOpen(o => !o)}
        >
          <Icon name="chevronRight" size={14} className={cx(s.chevron, open && s.chevronOpen)} />
          <span className={s.overline}>How CHESS answered</span>
          <span className={s.sqlMeta}>{meta}</span>
        </button>
      </div>

      {open && (
        <div id={bodyId} className={s.traceBody}>
          <table className={s.traceTable}>
            <thead>
              <tr><th scope="col">Step</th><th scope="col">What it found</th><th scope="col" className={s.num}>Time</th></tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Keywords</th>
                <td>
                  <div className={s.traceChips}>
                    {keywords.map(k => <span key={k} className={s.chip}>{k}</span>)}
                  </div>
                </td>
                <td className={s.num}>{seconds(time.keywords)}</td>
              </tr>

              <tr>
                <th scope="row">Stored values</th>
                <td>
                  {values.length === 0 ? (
                    <span className={s.traceMuted}>No stored value looks like a word in the question.</span>
                  ) : (
                    <ul className={s.traceList}>
                      {values.map(v => (
                        <li key={v.hint} className={cx(!v.kept && s.traceMuted)}>
                          <code>{v.hint}</code>{!v.kept && " (not used)"}
                        </li>
                      ))}
                    </ul>
                  )}
                </td>
                <td className={s.num}>{seconds(time.values)}</td>
              </tr>

              <tr>
                <th scope="row">Schema</th>
                <td>
                  <p className={s.traceNote}>
                    {schema.fallback ? "The selector's answer was unusable, so the shortlist was used: " : "Kept "}
                    {schema.columns?.length} columns from {schema.tables?.length} tables, out of a shortlist of{" "}
                    {schema.shortlist_columns} columns and {formatNumber(schema.total_columns)} in the database:
                  </p>
                  <div className={s.traceChips}>
                    {(schema.columns || []).map(c => <span key={c} className={s.chip}>{c}</span>)}
                  </div>
                  {schema.reasoning && <p className={cx(s.traceNote, s.traceMuted)}>{schema.reasoning}</p>}
                </td>
                <td className={s.num}>{seconds(time.select)}</td>
              </tr>

              <tr>
                <th scope="row">SQL</th>
                <td>
                  <ol className={s.traceList}>
                    {attempts.map((a, i) => {
                      const { ok, text } = attemptText(a.problem)
                      return <li key={i} className={cx(ok ? s.traceOk : s.traceBad)}>{i + 1}. {text}</li>
                    })}
                  </ol>
                  {attempts.length > 1 && (
                    <p className={cx(s.traceNote, s.traceMuted)}>Each problem was sent back to the model to fix.</p>
                  )}
                </td>
                <td className={s.num}>{seconds(time.write)}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
