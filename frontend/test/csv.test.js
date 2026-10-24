import assert from 'node:assert/strict'
import test from 'node:test'
import { csvCell, rowsToCsv } from '../src/utils/csv.js'


test('formula-like user text is explicitly exported as text', () => {
  for (const value of ['=1+1', '+SUM(1,2)', '-1+2', '@SUM(A1)', '  =1+1', '\t=1+1', '\r=1+1', '\n=1+1', '\uFEFF=1+1']) {
    assert.equal(csvCell(value), `"'${value}"`)
  }
})

test('commas, quotes and line breaks stay within one quoted cell', () => {
  assert.equal(csvCell('Chen, "Tingrui"\nAdmin'), '"Chen, ""Tingrui""\nAdmin"')
})

test('ordinary names, Unicode and empty values remain readable', () => {
  assert.equal(csvCell('管理员'), '"管理员"')
  assert.equal(csvCell('A+B'), '"A+B"')
  assert.equal(csvCell("O'Connor"), '"O\'Connor"')
  assert.equal(csvCell(null), '""')
  assert.equal(csvCell(123), '"123"')
})

test('export uses complete quoted rows and standard CSV line endings', () => {
  assert.equal(rowsToCsv([['Actor', 'Entity'], ['=1+1', 'USER']]), '"Actor","Entity"\r\n"\'=1+1","USER"')
})
