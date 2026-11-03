/**
 * Exact-integer JSON parsing.
 *
 * AXIOM's core invariant (CLAUDE.md §3.3, ADR-0031) forbids routing integers
 * through binary float: distinct integers above 2^53 collapse. A plain
 * `JSON.parse` in JavaScript does exactly that. This parser keeps every
 * integer literal that is not a safe JS integer as its exact decimal *string*
 * so the UI can never silently display a corrupted value.
 *
 * It uses the JSON.parse source-text-access reviver (`context.source`,
 * shipped in Chromium 114 / WebView2). When that is unavailable it falls back
 * to a lexical rewrite that quotes unsafe integer literals before parsing, so
 * behaviour does not depend on the webview version.
 */

type ReviverContext = { source?: string };

const INT_LITERAL = /^-?\d+$/;

function isUnsafeIntegerSource(src: string): boolean {
  if (!INT_LITERAL.test(src)) return false;
  return !Number.isSafeInteger(Number(src));
}

/** Quote integer literals outside the safe range, skipping string contents. */
export function quoteUnsafeIntegers(text: string): string {
  let out = "";
  let i = 0;
  const n = text.length;
  while (i < n) {
    const ch = text[i];
    if (ch === '"') {
      // copy the whole string literal verbatim (respecting escapes)
      let j = i + 1;
      while (j < n && text[j] !== '"') j += text[j] === "\\" ? 2 : 1;
      out += text.slice(i, j + 1);
      i = j + 1;
      continue;
    }
    if (ch === "-" || (ch >= "0" && ch <= "9")) {
      let j = i + 1;
      while (j < n && /[0-9eE.+-]/.test(text[j])) j++;
      const lit = text.slice(i, j);
      out += isUnsafeIntegerSource(lit) ? `"${lit}"` : lit;
      i = j;
      continue;
    }
    out += ch;
    i++;
  }
  return out;
}

let sourceAccessSupported: boolean | null = null;

function supportsSourceAccess(): boolean {
  if (sourceAccessSupported === null) {
    let seen = false;
    try {
      JSON.parse("1", ((_k: string, v: unknown, ctx?: ReviverContext) => {
        if (ctx && typeof ctx.source === "string") seen = true;
        return v;
      }) as (this: unknown, key: string, value: unknown) => unknown);
    } catch {
      seen = false;
    }
    sourceAccessSupported = seen;
  }
  return sourceAccessSupported;
}

/** Parse JSON, preserving integers outside ±(2^53 − 1) as exact strings. */
export function parseExactJson<T = unknown>(text: string): T {
  if (supportsSourceAccess()) {
    return JSON.parse(text, ((_k: string, v: unknown, ctx?: ReviverContext) => {
      if (typeof v === "number" && ctx?.source && isUnsafeIntegerSource(ctx.source)) {
        return ctx.source;
      }
      return v;
    }) as (this: unknown, key: string, value: unknown) => unknown) as T;
  }
  return JSON.parse(quoteUnsafeIntegers(text)) as T;
}

/** Test hook: force a specific code path (null = auto-detect). */
export function _setSourceAccessSupport(value: boolean | null): void {
  sourceAccessSupported = value;
}
