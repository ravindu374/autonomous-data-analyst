"use client"

import { useEffect, useLayoutEffect, useRef, useState } from "react"
import Icon from "./icons"
import ResultTable from "./ResultTable"
import SqlPanel from "./SqlPanel"
import TracePanel from "./TracePanel"
import { cx, formatNumber, formatSeconds, formatTime, PIPELINE_LABEL, splitUpload } from "../lib/format"
import s from "./ui.module.css"

// LLM text often marks emphasis as **bold**: show it bold instead of as asterisks.
function withBold(text) {
  return String(text).split(/\*\*(.+?)\*\*/g).map((part, i) =>
    i % 2 ? <strong key={i}>{part}</strong> : part
  )
}

// The LLM writes light markdown: paragraphs, "*", "-" or "+" bullets, "1." lists and
// **bold**. Turn it into paragraphs and lists instead of showing the raw symbols.
function toBlocks(text) {
  const blocks = []
  for (const raw of String(text).split("\n")) {
    const line = raw.trimEnd()
    const bullet = line.match(/^(\s*)([*+-]|\d+[.)])\s+(.*)$/)
    const last = blocks[blocks.length - 1]
    if (bullet) {
      const item = { text: bullet[3], nested: bullet[1].length > 0 || bullet[2] === "+" }
      if (last?.type === "list") last.items.push(item)
      else blocks.push({ type: "list", ordered: /\d/.test(bullet[2]), items: [item] })
    } else if (!line.trim()) {
      blocks.push({ type: "break" })
    } else if (last?.type === "p") {
      last.lines.push(line.trim())
    } else {
      blocks.push({ type: "p", lines: [line.trim()] })
    }
  }
  return blocks.filter(b => b.type !== "break")
}

// Long explanations are clamped to about five lines with a "Read more" toggle.
function Prose({ children, clamp = true }) {
  const ref = useRef(null)
  const [overflows, setOverflows] = useState(false)
  const [expanded, setExpanded] = useState(false)

  useLayoutEffect(() => {
    const el = ref.current
    if (el && clamp) setOverflows(el.scrollHeight > el.clientHeight + 1)
  }, [children, clamp])

  return (
    <div>
      <div ref={ref} className={cx(s.prose, clamp && !expanded && s.proseClamped)}>
        {toBlocks(children).map((block, i) => {
          if (block.type === "p") return <p key={i}>{withBold(block.lines.join("\n"))}</p>
          const List = block.ordered ? "ol" : "ul"
          return (
            <List key={i}>
              {block.items.map((item, j) => (
                <li key={j} className={item.nested ? s.nested : undefined}>{withBold(item.text)}</li>
              ))}
            </List>
          )
        })}
      </div>
      {overflows && (
        <button type="button" className={s.textButton} onClick={() => setExpanded(e => !e)}>
          {expanded ? "Show less" : "Read more"}
        </button>
      )}
    </div>
  )
}

function Callout({ icon, title, children }) {
  return (
    <div className={s.callout} role="alert">
      <Icon name={icon} size={16} className={s.calloutIcon} />
      <div>
        <div className={s.calloutTitle}>{title}</div>
        {children && <div className={s.calloutText}>{children}</div>}
      </div>
    </div>
  )
}

function Question({ msg, answer }) {
  const { isUpload, text } = splitUpload(msg?.content)
  const meta = [
    msg?.at && formatTime(msg.at),
    answer?.elapsedMs != null && formatSeconds(answer.elapsedMs),
    PIPELINE_LABEL[answer?.pipeline],
  ].filter(Boolean).join(" · ")

  return (
    <header className={s.question}>
      <span className={s.questionIcon} aria-hidden="true">
        <Icon name={isUpload ? "fileSheet" : "arrowRight"} size={16} />
      </span>
      <h2 className={s.questionText}>{text || "Question"}</h2>
      {meta && <span className={s.questionMeta}>{meta}</span>}
    </header>
  )
}

function slug(text) {
  return String(text).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 48) || "result"
}

function QueryAnswer({ msg, question, limits, copied, onCopy }) {
  const error = msg.error ? String(msg.error) : null
  const blocked = !!error && error.startsWith("BLOCKED")
  const hasRows = msg.rows?.length > 0
  // On errors the backend's explanation is often just the error again; the callout covers it.
  const summary = msg.explanation && !(error && msg.explanation.includes(error)) ? msg.explanation : null

  return (
    <>
      {error && (
        <Callout
          icon={blocked ? "shieldX" : "alert"}
          title={blocked ? "Blocked by the read-only guard" : "The query failed"}
        >
          <code>{blocked ? error.replace(/^BLOCKED:?\s*/, "") : error}</code>
        </Callout>
      )}

      {summary && (
        <section className={s.block} aria-label="Summary">
          <h3 className={s.overline}>Summary</h3>
          <Prose>{summary}</Prose>
        </section>
      )}

      {hasRows && (
        <ResultTable
          rows={msg.rows}
          columns={msg.columns}
          truncated={msg.truncated}
          maxRows={limits?.max_rows}
          filename={`${slug(question)}.csv`}
        />
      )}

      {!error && !hasRows && msg.sql && (
        <p className={s.emptyResult}>The query ran and returned no rows.</p>
      )}

      {msg.trace && <TracePanel trace={msg.trace} />}

      {msg.sql && (
        <SqlPanel
          sql={msg.sql}
          status={blocked ? "blocked" : error ? "failed" : "ok"}
          copied={copied}
          onCopy={onCopy}
        />
      )}
    </>
  )
}

function DatasetAnswer({ msg, api }) {
  const info = msg.datasetInfo
  const missing = Object.entries(msg.missingValues || {}).filter(([, v]) => v > 0)
  const missingTotal = missing.reduce((sum, [, v]) => sum + v, 0)

  return (
    <>
      {info && (
        <section className={s.block} aria-label="Dataset">
          <dl className={s.metrics}>
            <div><dt>Rows</dt><dd>{formatNumber(info.rows)}</dd></div>
            <div><dt>Columns</dt><dd>{formatNumber(info.columns)}</dd></div>
            <div><dt>Missing values</dt><dd>{formatNumber(missingTotal)}</dd></div>
          </dl>
          {info.column_names?.length > 0 && (
            <div className={s.chips}>
              {info.column_names.map(name => (
                <span key={name} className={cx(s.chip, missing.some(([k]) => k === name) && s.chipWarn)}>
                  {name}
                </span>
              ))}
            </div>
          )}
          {missing.length > 0 && (
            <p className={s.smallNote}>
              Missing values in {missing.map(([k, v]) => `${k} (${formatNumber(v)})`).join(", ")}.
            </p>
          )}
        </section>
      )}

      {msg.charts?.length > 0 && (
        <section className={s.block} aria-label="Charts">
          <h3 className={s.overline}>Charts</h3>
          <div className={cx(s.charts, msg.charts.length > 1 && s.chartsTwo)}>
            {msg.charts.map(c => (
              <figure key={c} className={s.chart}>
                {/* eslint-disable-next-line @next/next/no-img-element -- generated by the API at runtime */}
                <img src={`${api}/${c}`} alt={`Chart ${c.split("/").pop()}`} />
              </figure>
            ))}
          </div>
        </section>
      )}

      {msg.report && (
        <section className={s.block} aria-label="Report">
          <h3 className={s.overline}>Report</h3>
          <Prose clamp={false}>{msg.report}</Prose>
        </section>
      )}
    </>
  )
}

function Answer({ msg, question, api, limits, copied, onCopy }) {
  const isDataset = !!(msg.datasetInfo || msg.charts?.length || msg.report)
  const isQuery = !!(msg.sql || msg.rows?.length || msg.error || msg.explanation)

  if (isDataset) return <DatasetAnswer msg={msg} api={api} />
  if (isQuery) return <QueryAnswer msg={msg} question={question} limits={limits} copied={copied} onCopy={onCopy} />
  return <Callout icon="alert" title="No answer">{msg.content}</Callout>
}

// `since` is when the question was sent; questions saved by older versions have none.
function Pending({ label, since }) {
  const [now, setNow] = useState(since)

  useEffect(() => {
    if (since == null) return
    const timer = setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(timer)
  }, [since])

  return (
    <div className={s.pending} role="status">
      <div className={s.pendingRow}>
        <span>{label}</span>
        {since != null && (
          <span className={s.pendingTime}>{Math.max(0, Math.floor((now - since) / 1000))} s</span>
        )}
      </div>
      <div className={s.progress}><span /></div>
    </div>
  )
}

// One question and its answer. `answer` is null while the question is still running.
export default function Exchange({ question, answer, pending, pendingLabel, api, limits, copiedId, onCopy }) {
  return (
    <article className={s.exchange}>
      {question && <Question msg={question} answer={answer} />}
      <div className={s.answer}>
        {answer && (
          <Answer
            msg={answer}
            question={question?.content ?? "result"}
            api={api}
            limits={limits}
            copied={copiedId === answer.id}
            onCopy={() => onCopy(answer.id, answer.sql)}
          />
        )}
        {pending && <Pending label={pendingLabel} since={question?.at} />}
      </div>
    </article>
  )
}
