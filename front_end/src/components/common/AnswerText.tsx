import React from 'react';

/** Shows the two bits of Markdown the assistant uses (bold and bullets) as text, never as HTML. */
export const AnswerText: React.FC<{ text: string }> = ({ text }) => (
  <>
    {text
      .replace(/^(\s*)[*-]\s+/gm, '$1• ')
      .split(/\*\*(.+?)\*\*/g)
      .map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part))}
  </>
);
