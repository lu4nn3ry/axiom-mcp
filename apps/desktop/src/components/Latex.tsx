import katex from "katex";
import { useMemo } from "react";

interface Props {
  tex: string;
  display?: boolean;
}

/** Render LaTeX with KaTeX; on parse failure show the raw source instead of throwing. */
export function Latex({ tex, display = true }: Props) {
  const html = useMemo(() => {
    try {
      return katex.renderToString(tex, {
        displayMode: display,
        throwOnError: false,
        strict: "ignore",
        trust: false, // never allow \href / \includegraphics etc. from engine output
        maxExpand: 1000,
      });
    } catch {
      return null;
    }
  }, [tex, display]);

  if (html === null) return <code className="latex-fallback">{tex}</code>;
  return <span className="latex" dangerouslySetInnerHTML={{ __html: html }} />;
}
