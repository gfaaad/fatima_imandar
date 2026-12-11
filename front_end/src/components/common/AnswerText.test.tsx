import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { AnswerText } from './AnswerText';

describe('AnswerText', () => {
  it('turns bold and bullets into readable text and escapes markup', () => {
    expect(renderToStaticMarkup(<AnswerText text={'Rates:\n* **15 percent** until 2027 [1]\n<img src=x>'} />))
      .toBe('Rates:\n• <strong>15 percent</strong> until 2027 [1]\n&lt;img src=x&gt;');
  });
});
