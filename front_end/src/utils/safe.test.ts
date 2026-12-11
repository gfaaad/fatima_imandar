import { describe, expect, it } from 'vitest';
import { escapeHtml, safeHttpUrl } from './safe';

describe('escapeHtml', () => {
  it('neutralises markup from external data', () => {
    expect(escapeHtml('<img src=x onerror="alert(1)">')).toBe('&lt;img src=x onerror=&quot;alert(1)&quot;&gt;');
    expect(escapeHtml("O'Brien & Co")).toBe('O&#39;Brien &amp; Co');
  });
  it('handles null, undefined and numbers', () => {
    expect(escapeHtml(null)).toBe('');
    expect(escapeHtml(undefined)).toBe('');
    expect(escapeHtml(4.2)).toBe('4.2');
  });
});

describe('safeHttpUrl', () => {
  it('accepts absolute http(s) URLs', () => {
    expect(safeHttpUrl('https://www.acra.gov.sg/x')).toBe('https://www.acra.gov.sg/x');
    expect(safeHttpUrl('http://example.com')).toBe('http://example.com/');
  });
  it.each(['javascript:alert(1)', 'JaVaScRiPt:alert(1)', 'data:text/html,<b>x</b>', 'vbscript:x', '/relative', '', null, 42])(
    'rejects %s',
    (value) => {
      expect(safeHttpUrl(value)).toBeNull();
    },
  );
});
