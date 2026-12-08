import React from 'react';
import type { ProductIntroductionSpec } from '../../types';
import { MarkdownRenderer } from './MarkdownRenderer';

/**
 * Renders the structured product introduction the server composes from the product's
 * published documentation. Content comes entirely from the message; nothing about any
 * product is written here. Sections the documentation does not support are never sent.
 */
const OPEN_BY_DEFAULT = new Set(['overview', 'problems', 'modules']);

export const ProductIntroduction: React.FC<{ intro: ProductIntroductionSpec }> = ({ intro }) => {
  const sections = (intro.sections || []).filter(s => s && s.title && (s.summary || s.detail));
  return (
    <div className="space-y-3" data-testid="product-introduction">
      <div>
        <h3 className="text-base font-semibold text-[#1D2522]">{intro.title}</h3>
        {intro.header && <p className="text-xs text-[#68716D] mt-0.5">{intro.header}</p>}
      </div>
      <div className="divide-y divide-[#E3E7E4] border border-[#E3E7E4] rounded-lg">
        {sections.map(section => (
          <details key={section.key} open={OPEN_BY_DEFAULT.has(section.key)} className="group px-3 py-2"
            data-section={section.key}>
            <summary className="cursor-pointer select-none text-sm font-semibold text-[#126D65] list-none flex items-center gap-2">
              <span aria-hidden="true" className="inline-block transition-transform group-open:rotate-90">›</span>
              {section.title}
            </summary>
            <div className="mt-2 text-sm">
              {section.summary && <MarkdownRenderer content={section.summary} />}
              {section.detail && (
                <details className="mt-2">
                  <summary className="cursor-pointer text-xs text-[#126D65] underline">Show full documented detail</summary>
                  <div className="mt-2"><MarkdownRenderer content={section.detail} /></div>
                </details>
              )}
              {section.sources && section.sources.length > 0 && (
                <p className="mt-1 text-[11px] text-[#68716D]">Source: {section.sources.join('; ')}</p>
              )}
            </div>
          </details>
        ))}
      </div>
      {intro.note && <p className="text-xs text-[#68716D]" role="note">{intro.note}</p>}
    </div>
  );
};
