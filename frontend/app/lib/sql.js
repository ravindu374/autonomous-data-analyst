// One pass over the SQL: every token is wrapped exactly once and all text is
// HTML-escaped, because the result is rendered with dangerouslySetInnerHTML.
const SQL_TOKEN = /(--[^\n]*|\/\*[\s\S]*?\*\/)|('(?:[^']|'')*')|\b(GROUP\s+BY|ORDER\s+BY|SELECT|FROM|WHERE|JOIN|LEFT|RIGHT|INNER|OUTER|ON|HAVING|LIMIT|OFFSET|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|TABLE|INDEX|DROP|ALTER|AS|AND|OR|NOT|IN|EXISTS|BETWEEN|LIKE|IS|NULL|DISTINCT|COUNT|SUM|AVG|MIN|MAX|CASE|WHEN|THEN|ELSE|END|WITH|UNION|ALL|BY|ASC|DESC)\b|\b(COALESCE|ISNULL|NVL|CAST|CONVERT|DATE|NOW|ROUND|FLOOR|CEIL|LENGTH|SUBSTR|TRIM|UPPER|LOWER|CONCAT|REPLACE|EXTRACT|DATE_TRUNC)\b|\b(\d+(?:\.\d+)?)\b|([=<>!]+|[+\-*/%])/gi

const SQL_CLASS = ["comment", "string", "keyword", "function", "number", "operator"]

export function escapeHtml(text) {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
}

export function highlightSQL(sql) {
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
