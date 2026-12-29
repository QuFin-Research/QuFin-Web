import { describe, expect, it } from 'vitest';
import { disclaimerTooltip } from './disclaimers';

describe('disclaimerTooltip', () => {
  it('names each kind of issue on its own line', () => {
    expect(
      disclaimerTooltip([
        { kind: 'missing', text: '22 missing periods. Confidential.' },
        { kind: 'merged', text: 'Joined at January 2003.' }
      ])
    ).toBe(
      'Missing periods: 22 missing periods. Confidential.\nMerged data: Joined at January 2003.'
    );
    expect(disclaimerTooltip([])).toBe('');
  });
});
