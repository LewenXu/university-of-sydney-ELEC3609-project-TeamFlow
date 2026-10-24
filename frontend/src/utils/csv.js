// CSV quoting protects structure; a text prefix separately prevents formula
// interpretation of user-controlled cells by spreadsheet applications.
export function csvCell(value) {
  const text = String(value ?? '')
  const formulaLike = /^(?:[\t\r\n]|[\s\uFEFF]*[=+\-@])/.test(text)
  const safe = formulaLike ? `'${text}` : text
  return `"${safe.replaceAll('"', '""')}"`
}

export function rowsToCsv(rows) {
  return rows.map((row) => row.map(csvCell).join(',')).join('\r\n')
}
