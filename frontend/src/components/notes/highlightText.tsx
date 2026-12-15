import type { ReactNode } from 'react';

export function buildYoutubeTimestampUrl(videoId: string | null | undefined, timeRef: string): string | null {
  if (!videoId || !timeRef) return null;
  const match = timeRef.match(/(\d{1,2}):(\d{2})(?::(\d{2}))?/);
  if (!match) return null;
  const [, p1, p2, p3] = match;
  const seconds = p3 ? Number(p1) * 3600 + Number(p2) * 60 + Number(p3) : Number(p1) * 60 + Number(p2);
  return `https://youtu.be/${encodeURIComponent(videoId)}?t=${seconds}`;
}

/** Safely highlight target phrases inside plain text without dangerouslySetInnerHTML. */
export function renderHighlightedText(text: string, phrases: string[]): ReactNode[] {
  const validPhrases = phrases.map((p) => p.trim()).filter((p) => p.length >= 2);
  if (!validPhrases.length) return [text];

  const escaped = validPhrases.map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const regex = new RegExp(`(${escaped.join('|')})`, 'gi');
  const parts = text.split(regex);

  return parts.map((part, idx) => {
    const isMatch = validPhrases.some((p) => p.toLowerCase() === part.toLowerCase());
    if (!isMatch) return part;
    return (
      <mark
        key={idx}
        className="bg-highlighter text-on-highlighter px-1.5 py-0.5 rounded-sm -skew-x-2 inline-block"
      >
        {part}
      </mark>
    );
  });
}
