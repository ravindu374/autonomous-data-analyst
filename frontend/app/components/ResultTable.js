"use client"

import { useMemo, useState } from "react"
import Icon from "./icons"
import { cx, formatNumber } from "../lib/format"
import { toCSV, toTSV, downloadCSV } from "../lib/csv"
import s from "./ui.module.css"

// Integers get thousands separators from 10,000 up, so years like 2017 stay as they are.
// Decimals show two places (small ones three significant digits). The exact value is in
// the cell's tooltip and in the CSV.
function formatCell(value) {
  if (typeof value !== "number") return String(value)
  if (Number.isInteger(value)) {
    return Math.abs(value) >= 10000 ? value.toLocaleString("en-US") : String(value)
  }
  if (Math.abs(value) >= 1) {
    return value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: Math.abs(value) >= 10000 })
  }
  return String(Number(value.toPrecision(3)))
}

function compare(a, b) {
  if (a == null) return b == null ? 0 : 1      // nulls last
  if (b == null) return -1
  if (typeof a === "number" && typeof b === "number") return a - b
  return String(a).localeCompare(String(b), undefined, { numeric: true })
}

export default function ResultTable({ rows, columns, truncated, maxRows, filename }) {
  const [sort, setSort] = useState(null)       // { index, dir: 1 | -1 } or null
  const [copied, setCopied] = useState(false)

  const arrayRows = Array.isArray(rows[0])
  const cols = columns?.length
    ? columns
    : arrayRows ? rows[0].map((_, i) => `column_${i + 1}`) : Object.keys(rows[0])

  // Rows as arrays in column order, whatever shape the backend sent.
  const matrix = useMemo(
    () => rows.map(r => (Array.isArray(r) ? r : cols.map(c => r[c]))),
    [rows, cols]
  )

  const numeric = cols.map((_, i) => {
    const sample = matrix.find(r => r[i] != null)
    return typeof sample?.[i] === "number"
  })

  const sorted = useMemo(() => {
    if (!sort) return matrix
    return [...matrix].sort((a, b) => compare(a[sort.index], b[sort.index]) * sort.dir)
  }, [matrix, sort])

  const toggleSort = (index) => {
    setSort(prev => {
      if (!prev || prev.index !== index) return { index, dir: numeric[index] ? -1 : 1 }
      if (prev.dir === (numeric[index] ? -1 : 1)) return { index, dir: -prev.dir }
      return null
    })
  }

  const copyTSV = () => {
    navigator.clipboard.writeText(toTSV(cols, sorted)).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  const count = matrix.length

  return (
    <section className={s.block} aria-label="Result">
      <div className={s.blockHead}>
        <h3 className={s.overline}>Result</h3>
        <span className={s.blockMeta}>
          {formatNumber(count)} {count === 1 ? "row" : "rows"}
          {truncated && <> · capped at {formatNumber(maxRows ?? count)}</>}
        </span>
        <div className={s.blockActions}>
          <button type="button" className={s.ghostButton} onClick={copyTSV}>
            <Icon name={copied ? "check" : "copy"} size={14} />
            {copied ? "Copied" : "Copy"}
          </button>
          <button
            type="button"
            className={s.ghostButton}
            onClick={() => downloadCSV(filename, toCSV(cols, sorted))}
          >
            <Icon name="download" size={14} /> CSV
          </button>
        </div>
      </div>

      <div className={s.tableWrap} tabIndex={0} aria-label="Result rows, scrollable">
        <table className={s.table}>
          <thead>
            <tr>
              <th className={s.rowNo} scope="col">#</th>
              {cols.map((col, i) => {
                const dir = sort?.index === i ? sort.dir : 0
                return (
                  <th
                    key={i}
                    scope="col"
                    className={cx(numeric[i] && s.num)}
                    aria-sort={dir === 1 ? "ascending" : dir === -1 ? "descending" : "none"}
                  >
                    <button type="button" className={s.sortButton} onClick={() => toggleSort(i)}>
                      {col}
                      <Icon
                        name={dir === 1 ? "sortUp" : dir === -1 ? "sortDown" : "sortNone"}
                        size={12}
                        className={cx(s.sortIcon, dir !== 0 && s.sortIconActive)}
                      />
                    </button>
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody>
            {sorted.map((row, r) => (
              <tr key={r}>
                <td className={s.rowNo}>{r + 1}</td>
                {row.map((value, i) => (
                  <td
                    key={i}
                    className={cx(numeric[i] && s.num)}
                    title={value == null ? undefined : String(value)}
                  >
                    {value == null ? <span className={s.null}>null</span> : formatCell(value)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
