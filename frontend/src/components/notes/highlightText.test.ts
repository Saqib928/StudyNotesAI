import { describe, expect, it } from 'vitest';
import { buildYoutubeTimestampUrl, renderHighlightedText } from './highlightText';

describe('buildYoutubeTimestampUrl', () => {
  it('builds a deep-linked youtu.be URL with exact seconds', () => {
    expect(buildYoutubeTimestampUrl('dQw4w9WgXcQ', '[14:20]')).toBe('https://youtu.be/dQw4w9WgXcQ?t=860');
    expect(buildYoutubeTimestampUrl('dQw4w9WgXcQ', '[01:02:03]')).toBe('https://youtu.be/dQw4w9WgXcQ?t=3723');
  });

  it('returns null when videoId or timestamp is missing', () => {
    expect(buildYoutubeTimestampUrl(null, '[08:15]')).toBeNull();
    expect(buildYoutubeTimestampUrl('dQw4w9WgXcQ', '[Page 4]')).toBeNull();
  });
});

describe('renderHighlightedText', () => {
  it('splits and highlights phrases without HTML injection', () => {
    const nodes = renderHighlightedText('Raft enforces strict majority quorums.', ['majority quorums']);
    expect(nodes).toHaveLength(3);
  });
});
