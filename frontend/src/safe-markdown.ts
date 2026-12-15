import { Marked } from 'marked'
import type { Token, Tokens } from 'marked'

const SAFE_ADDRESS = /^(https?:|mailto:|tel:|\/|#|\.\/|\.\.\/)/i

function escapeHtml(text: string): string {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

function hasUnsafeAddress(address: string): boolean {
  const trimmed = address.trim()
  return /^[a-z][a-z0-9+.-]*:/i.test(trimmed) && !SAFE_ADDRESS.test(trimmed)
}

function neutralizeAddress(token: Token): void {
  if (token.type !== 'link' && token.type !== 'image') return
  const addressToken = token as Tokens.Link | Tokens.Image
  if (hasUnsafeAddress(addressToken.href)) addressToken.href = ''
}

const markedWithoutRawHtml = new Marked({
  walkTokens: neutralizeAddress,
  renderer: { html: (token: Tokens.HTML | Tokens.Tag) => escapeHtml(token.text) },
})

/** Renders markdown to html. Raw html in the text is shown as text, and links to scripts are dropped. */
export function renderSafeMarkdown(markdown: string): string {
  return markedWithoutRawHtml.parse(markdown) as string
}
