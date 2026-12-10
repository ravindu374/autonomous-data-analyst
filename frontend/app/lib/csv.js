// CSV/TSV export of a query result. `rows` are arrays in column order.

// Text that starts with = + - @ could run as a formula when opened in Excel,
// so it gets a leading apostrophe. Numbers are left alone.
function safeText(value) {
  if (value == null) return ""
  if (typeof value === "string" && /^[=+\-@\t\r]/.test(value)) return "'" + value
  return String(value)
}

export function toCSV(columns, rows) {
  const cell = (value) => {
    const text = safeText(value)
    return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
  }
  return [columns, ...rows].map(row => row.map(cell).join(",")).join("\r\n")
}

// Tab-separated text pastes straight into Excel or Google Sheets as cells.
export function toTSV(columns, rows) {
  const cell = (value) => safeText(value).replace(/[\t\r\n]+/g, " ")
  return [columns, ...rows].map(row => row.map(cell).join("\t")).join("\n")
}

export function downloadCSV(filename, csv) {
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" })
  const url = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
