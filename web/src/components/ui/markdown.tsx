import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

/** Renders AI-authored markdown safely (react-markdown does not render raw HTML by default). */
export function Markdown({ children }: { children: string }) {
  return (
    <div className="prose-ai">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ href, children: c }) => (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {c}
            </a>
          ),
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
