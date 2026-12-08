import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { 
  Check, 
  Copy, 
  Layers, 
  Target, 
  Box, 
  Workflow, 
  Calendar, 
  Code, 
  ExternalLink,
  ChevronRight
} from 'lucide-react';
import { MermaidDiagram } from './MermaidDiagram';

interface MarkdownRendererProps {
  content: string;
  /** 'conversational' is the readable product-consultant style: 15-16px body text, plain headings. */
  variant?: 'default' | 'conversational';
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content, variant = 'default' }) => {
  const chat = variant === 'conversational';
  const body = chat ? 'text-[15px] sm:text-base leading-7' : 'text-sm leading-relaxed';
  // Pre-process: strip robotic "Part X" prefixes only (never strip valid requirement sections)
  const cleanedContent = React.useMemo(() => {
    if (!content) return '';
    let res = content;

    // Strip robotic "PART X — " or "Part X — " prefixes from headings
    res = res.replace(/(^|\n)(#{1,4}\s*)(?:PART\s*[A-Z]\s*[-—–:]\s*)/gi, '$1$2');
    res = res.replace(/(^|\n)(\*\*)(?:PART\s*[A-Z]\s*[-—–:]\s*)/gi, '$1$2');

    // Normalize single-line inline Markdown tables (e.g. "...: | Col1 | Col2 | | :--- | :--- | | Val1 | Val2 |")
    res = res.replace(/\|\s+\|/g, '|\n|');
    res = res.replace(/([^\n|])\s+(\|[^\n]+\|\n\|\s*:?-{2,}:?)/g, '$1\n\n$2');

    return res.trim();
  }, [content]);

  return (
    <div className={`markdown-content text-[#191D1B] ${body} space-y-3 font-normal selection:bg-[#126D65]/20`} data-variant={variant}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          // H1
          h1: ({ children }) => (
            <h1 className="text-xl font-bold text-[#191D1B] tracking-tight mt-6 mb-3 pb-1 border-b border-[#DDE2DE]">
              {children}
            </h1>
          ),
          // H2
          h2: ({ children }) => (
            <h2 className="text-lg font-bold text-[#104E49] tracking-tight mt-5 mb-2.5 flex items-center gap-2">
              {!chat && <ChevronRight className="w-4 h-4 text-[#126D65]" />}
              <span>{children}</span>
            </h2>
          ),
          // H3 - Stylized Section Headers matching Reference Design
          h3: ({ children }) => {
            const headingText = String(children || '');
            let IconComponent = Target;
            if (headingText.includes('Architecture') || headingText.includes('Technical')) {
              IconComponent = Layers;
            } else if (headingText.includes('Module') || headingText.includes('CALDIM') || headingText.includes('Product')) {
              IconComponent = Box;
            } else if (headingText.includes('Workflow') || headingText.includes('Solution') || headingText.includes('Process')) {
              IconComponent = Workflow;
            } else if (headingText.includes('Roadmap') || headingText.includes('Implementation') || headingText.includes('Phase')) {
              IconComponent = Calendar;
            } else if (headingText.includes('Requirement') || headingText.includes('Analysis')) {
              IconComponent = Target;
            } else if (headingText.includes('Matrix') || headingText.includes('Gap') || headingText.includes('Capability')) {
              IconComponent = Check;
            } else if (headingText.includes('Integration') || headingText.includes('Development') || headingText.includes('API')) {
              IconComponent = Code;
            } else if (headingText.includes('Risk') || headingText.includes('Acceptance')) {
              IconComponent = Target;
            }

            // Strip any remaining "PART X — " label from heading text if rendered as string
            const cleanDisplay = typeof children === 'string'
              ? children.replace(/^(?:PART\s*[A-Z]\s*[-—–:]\s*)/i, '')
              : children;

            if (chat) {
              return <h3 className="text-[17px] sm:text-lg font-semibold text-[#104E49] tracking-tight mt-5 mb-2">{cleanDisplay}</h3>;
            }
            return (
              <div className="mt-5 mb-2.5 pt-2">
                <h3 className="text-base font-bold text-[#126D65] flex items-center gap-2 tracking-tight">
                  <span className="w-6 h-6 rounded-md bg-[#E8F2F0] text-[#126D65] flex items-center justify-center shrink-0 border border-[#126D65]/20">
                    <IconComponent className="w-3.5 h-3.5" />
                  </span>
                  <span>{cleanDisplay}</span>
                </h3>
                <div className="h-[1px] bg-[#DDE2DE] w-full mt-2 mb-3" />
              </div>
            );
          },
          // H4
          h4: ({ children }) => (
            <h4 className={`${chat ? 'text-[15px] sm:text-base' : 'text-sm'} font-bold text-[#191D1B] mt-4 mb-1.5 tracking-tight`}>
              {children}
            </h4>
          ),
          // Paragraphs
          p: ({ children }) => (
            <p className={`${body} text-[#191D1B] mb-3`}>
              {children}
            </p>
          ),
          // Unordered Lists
          ul: ({ children }) => (
            <ul className={`list-disc list-outside pl-5 space-y-1.5 mb-3 ${body} text-[#191D1B]`}>
              {children}
            </ul>
          ),
          // Ordered Lists
          ol: ({ children }) => (
            <ol className={`list-decimal list-outside pl-5 space-y-1.5 mb-3 ${body} text-[#191D1B]`}>
              {children}
            </ol>
          ),
          // List Items
          li: ({ children }) => (
            <li className={`${body} text-[#191D1B]`}>
              {children}
            </li>
          ),
          // Blockquote
          blockquote: ({ children }) => (
            <blockquote className="border-l-4 border-[#126D65] pl-3.5 py-1.5 my-3 bg-[#E8F2F0]/40 text-sm text-[#3E4844] italic rounded-r-lg">
              {children}
            </blockquote>
          ),
          // Tables (Responsive & Matching Reference Design)
          table: ({ children }) => (
            <div className="overflow-x-auto my-4 rounded-xl border border-[#DDE2DE] shadow-xs">
              <table className={`w-full ${chat ? 'text-sm' : 'text-xs min-w-[500px]'} text-left border-collapse`}>
                {children}
              </table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className={`bg-[#E8F2F0] text-[#104E49] border-b border-[#DDE2DE] font-semibold ${chat ? 'text-sm' : 'text-xs uppercase tracking-wider'}`}>
              {children}
            </thead>
          ),
          tbody: ({ children }) => (
            <tbody className="divide-y divide-[#DDE2DE] bg-white">
              {children}
            </tbody>
          ),
          tr: ({ children }) => (
            <tr className="hover:bg-[#F7F7F4]/80 transition-colors">
              {children}
            </tr>
          ),
          th: ({ children }) => (
            <th className="py-2.5 px-3.5 font-bold text-[#104E49] border-r border-[#DDE2DE]/50 last:border-r-0">
              {children}
            </th>
          ),
          td: ({ children }) => (
            <td className="py-2.5 px-3.5 text-[#191D1B] border-r border-[#DDE2DE]/50 last:border-r-0">
              {children}
            </td>
          ),
          // Code Blocks and Inline Code
          code: ({ className, children, ...props }) => {
            const match = /language-(\w+)/.exec(className || '');
            const isInline = !match && !String(children).includes('\n');
            const codeString = String(children).replace(/\n$/, '');

            if (isInline) {
              return (
                <code className="bg-[#F0F2EF] text-[#126D65] px-1.5 py-0.5 rounded text-xs font-mono border border-[#DDE2DE]" {...props}>
                  {children}
                </code>
              );
            }

            // High-fidelity Interactive Mermaid Diagram
            if (match && match[1].toLowerCase() === 'mermaid') {
              return (
                <div className="my-4 not-prose">
                  <MermaidDiagram
                    code={codeString}
                    title="Process Architecture Diagram"
                    badge="INTERACTIVE MERMAID"
                    heightClass="min-h-[360px] h-[480px]"
                  />
                </div>
              );
            }

            return (
              <CodeBlock language={match ? match[1] : 'text'} code={codeString} />
            );
          },
          // Hyperlinks
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className="text-[#126D65] hover:text-[#104E49] underline decoration-[#126D65]/40 hover:decoration-[#104E49] font-medium inline-flex items-center gap-0.5 transition-colors"
            >
              <span>{children}</span>
              <ExternalLink className="w-3 h-3 inline" />
            </a>
          ),
          // Horizontal Rules
          hr: () => <hr className="border-t border-[#DDE2DE] my-4" />,
          // Strong / Bold
          strong: ({ children }) => (
            <strong className="font-bold text-[#191D1B]">{children}</strong>
          )
        }}
      >
        {cleanedContent}
      </ReactMarkdown>
    </div>
  );
};

// Syntax-Highlighted Code Block with Language Badge & Copy Button
const CodeBlock: React.FC<{ language: string; code: string }> = ({ language, code }) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="rounded-xl overflow-hidden my-3 border border-[#334155] bg-[#0F172A] text-slate-100 text-xs font-mono shadow-sm">
      <div className="flex items-center justify-between px-3.5 py-2 bg-[#1E293B] border-b border-[#334155] text-[11px] text-slate-400">
        <div className="flex items-center gap-1.5 font-semibold text-slate-300 uppercase tracking-wider">
          <Code className="w-3.5 h-3.5 text-[#126D65]" />
          <span>{language || 'code'}</span>
        </div>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1 px-2 py-0.5 rounded hover:bg-[#334155] text-slate-300 hover:text-white transition-colors"
          title="Copy code"
        >
          {copied ? (
            <>
              <Check className="w-3.5 h-3.5 text-emerald-400" />
              <span className="text-emerald-400">Copied!</span>
            </>
          ) : (
            <>
              <Copy className="w-3.5 h-3.5" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <div className="p-4 overflow-x-auto leading-relaxed">
        <code>{code}</code>
      </div>
    </div>
  );
};

export default MarkdownRenderer;
