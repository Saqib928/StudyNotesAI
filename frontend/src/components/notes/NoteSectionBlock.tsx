import { AlertTriangle, ArrowRight, Bookmark, FlaskConical, Lightbulb } from 'lucide-react';
import type { NoteSection, SourceSummary } from '../../models';
import { buildYoutubeTimestampUrl, renderHighlightedText } from './highlightText';

interface NoteSectionBlockProps {
  section: NoteSection;
  index: number;
  source: SourceSummary;
  isHidden: boolean;
  onReveal: () => void;
}

const _ALREADY_PREFIXED_RE = /^(?:\d+[.)]|[-•—→⇒*])\s+/;

function formatPointPrefix(point: string): string {
  return _ALREADY_PREFIXED_RE.test(point.trim()) ? '' : '— ';
}

export function NoteSectionBlock({ section, index, source, isHidden, onReveal }: NoteSectionBlockProps) {
  const ytUrl =
    source.source_type === 'youtube' ? buildYoutubeTimestampUrl(source.source_ref, section.time_ref) : null;

  const hasFlow = Boolean(section.flow_steps && section.flow_steps.length > 0);
  const hasComparison = Boolean(section.comparison && section.comparison.rows.length > 0);

  return (
    <section className="print-avoid-break grid grid-cols-1 md:grid-cols-[152px_1fr] gap-2 md:gap-0 border-b border-dashed border-notebook-rule/60 dark:border-dark-outline-variant/50 pb-5 last:border-b-0 last:pb-0">
      {/* Cornell Left Margin Cue Column */}
      <div className="md:pr-5 md:pt-1 flex flex-col gap-1.5">
        {section.cue_question && (
          <p className="font-handwritten text-[15px] leading-snug text-primary/90 dark:text-[#9AB4FF] italic">
            {section.cue_question}
          </p>
        )}
        {section.time_ref &&
          (ytUrl ? (
            <a
              href={ytUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="self-start inline-flex items-center px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container dark:bg-primary/25 dark:text-dark-on-surface font-mono text-[10.5px] hover:underline"
            >
              {section.time_ref}
            </a>
          ) : (
            <span className="self-start inline-flex items-center px-2 py-0.5 rounded-full bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
              {section.time_ref}
            </span>
          ))}
      </div>

      {/* Main Handwritten Note Column */}
      <div className="md:pl-7 flex flex-col gap-2.5 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-handwritten text-handwritten-lg text-light-on-surface dark:text-dark-on-surface underline decoration-primary/40 decoration-2 underline-offset-4">
            {index + 1}. {section.topic_heading}
          </h3>
          {isHidden && (
            <button
              type="button"
              onClick={onReveal}
              className="no-print px-2.5 py-0.5 rounded-full border border-primary/40 text-primary font-label text-[11px] hover:bg-primary-container/50"
            >
              Reveal notes
            </button>
          )}
        </div>

        <div
          onClick={isHidden ? onReveal : undefined}
          className={`flex flex-col gap-2.5 transition-all duration-200 print:blur-none print:opacity-100 print:select-auto ${
            isHidden ? 'blur-sm opacity-30 select-none cursor-pointer' : ''
          }`}
        >
          {/* Key points (variable depth, natural shorthand) */}
          <div className="flex flex-col gap-1.5 pl-0.5">
            {section.key_points.map((pt, pIdx) => (
              <p
                key={pIdx}
                className="font-handwritten text-handwritten-md text-light-on-surface/95 dark:text-dark-on-surface/95 leading-relaxed"
              >
                {formatPointPrefix(pt)}
                {renderHighlightedText(pt, section.highlighted_phrases)}
              </p>
            ))}
          </div>

          {/* Arrow flow chain */}
          {hasFlow && (
            <div className="flex flex-wrap items-center gap-1.5 py-1.5 px-3 rounded-sm border border-dashed border-primary/35 bg-primary-container/25 dark:bg-primary/10">
              {section.flow_steps!.map((step, sIdx) => (
                <div key={sIdx} className="inline-flex items-center gap-1.5">
                  <span className="font-handwritten text-[15px] leading-tight px-2 py-0.5 rounded-sm bg-light-surface-container-low/90 dark:bg-dark-surface-container-high/90 border border-notebook-rule/80 dark:border-dark-outline-variant text-light-on-surface dark:text-dark-on-surface">
                    {step}
                  </span>
                  {sIdx < section.flow_steps!.length - 1 && (
                    <ArrowRight className="w-3.5 h-3.5 text-primary shrink-0" aria-hidden="true" />
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Side-by-side comparison table */}
          {hasComparison && section.comparison && (
            <div className="overflow-x-auto my-1 rounded-sm border border-notebook-rule dark:border-dark-outline-variant">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-light-surface-container/80 dark:bg-dark-surface-container/80 border-b border-notebook-rule dark:border-dark-outline-variant">
                    <th className="py-1.5 px-2.5 font-label text-[11px] uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant w-[26%]">
                      vs
                    </th>
                    <th className="py-1.5 px-2.5 font-handwritten text-[15px] font-semibold text-light-on-surface dark:text-dark-on-surface border-l border-notebook-rule/70 dark:border-dark-outline-variant/70">
                      {section.comparison.left_label}
                    </th>
                    <th className="py-1.5 px-2.5 font-handwritten text-[15px] font-semibold text-light-on-surface dark:text-dark-on-surface border-l border-notebook-rule/70 dark:border-dark-outline-variant/70">
                      {section.comparison.right_label}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {section.comparison.rows.map((row, rIdx) => (
                    <tr
                      key={rIdx}
                      className="border-b border-notebook-rule/50 dark:border-dark-outline-variant/50 last:border-b-0"
                    >
                      <td className="py-1.5 px-2.5 font-label text-[11.5px] font-medium text-light-on-surface-variant dark:text-dark-on-surface-variant align-top">
                        {row.aspect}
                      </td>
                      <td className="py-1.5 px-2.5 font-handwritten text-[15px] leading-snug border-l border-notebook-rule/70 dark:border-dark-outline-variant/70 align-top">
                        {row.left}
                      </td>
                      <td className="py-1.5 px-2.5 font-handwritten text-[15px] leading-snug border-l border-notebook-rule/70 dark:border-dark-outline-variant/70 align-top">
                        {row.right}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Definition / Formula */}
          {section.definition_or_formula && (
            <div className="border-l-2 border-primary bg-light-surface-container/60 dark:bg-dark-surface-container/60 px-3.5 py-2 rounded-r-sm">
              <span className="block font-label text-[10px] uppercase tracking-wider font-semibold text-primary mb-0.5">
                Def / Formula
              </span>
              <p className="font-mono text-[12.5px] leading-relaxed text-light-on-surface dark:text-dark-on-surface">
                {section.definition_or_formula}
              </p>
            </div>
          )}

          {/* Worked Example / Anchor Analogy */}
          {section.worked_example && (
            <aside className="bg-emerald-50/70 dark:bg-[#162620] border-l-2 border-emerald-600/80 dark:border-emerald-400/70 text-emerald-950 dark:text-emerald-100 rounded-r-sm px-3.5 py-2 flex items-start gap-2">
              <FlaskConical className="w-3.5 h-3.5 shrink-0 mt-1 text-emerald-700 dark:text-emerald-400" />
              <div className="flex flex-col min-w-0">
                <span className="font-label text-[10px] uppercase tracking-wider font-semibold opacity-80">
                  Example / Dry Run
                </span>
                <p className="font-handwritten text-[15.5px] leading-snug">{section.worked_example}</p>
              </div>
            </aside>
          )}

          {/* Memory Hook */}
          {section.memory_hook && (
            <aside className="bg-indigo-50/70 dark:bg-[#1D1F30] border-l-2 border-indigo-500/80 dark:border-indigo-400/70 text-indigo-950 dark:text-indigo-100 rounded-r-sm px-3.5 py-2 flex items-start gap-2">
              <Bookmark className="w-3.5 h-3.5 shrink-0 mt-1 text-indigo-600 dark:text-indigo-400" />
              <div className="flex flex-col min-w-0">
                <span className="font-label text-[10px] uppercase tracking-wider font-semibold opacity-80">
                  Memory Hook
                </span>
                <p className="font-handwritten text-[15.5px] leading-snug">{section.memory_hook}</p>
              </div>
            </aside>
          )}

          {/* Common Mistake / Exam Trap */}
          {section.common_mistake && (
            <aside className="bg-rose-50/80 dark:bg-[#2C1B1E] border-l-2 border-rose-500 dark:border-rose-400 text-rose-950 dark:text-rose-100 rounded-r-sm px-3.5 py-2 flex items-start gap-2">
              <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-1 text-rose-600 dark:text-rose-400" />
              <div className="flex flex-col min-w-0">
                <span className="font-label text-[10px] uppercase tracking-wider font-semibold opacity-85">
                  Watch Out · Common Trap
                </span>
                <p className="font-handwritten text-[15.5px] leading-snug">{section.common_mistake}</p>
              </div>
            </aside>
          )}

          {/* Optional Exam Tip */}
          {section.exam_tip && (
            <aside className="bg-sticky-tip dark:bg-[#2A2419] border-l-2 border-sticky-tip-accent text-on-sticky-tip dark:text-[#F2D59B] rounded-r-sm px-3.5 py-2 flex items-start gap-2">
              <Lightbulb className="w-3.5 h-3.5 shrink-0 mt-1 text-sticky-tip-accent" />
              <div className="flex flex-col min-w-0">
                <span className="font-label text-[10px] uppercase tracking-wider font-semibold opacity-80">
                  Exam Tip
                </span>
                <p className="font-handwritten text-[15.5px] leading-snug">{section.exam_tip}</p>
              </div>
            </aside>
          )}
        </div>
      </div>
    </section>
  );
}
