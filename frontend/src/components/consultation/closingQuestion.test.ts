import { describe, expect, it } from 'vitest';
import { splitClosingQuestion } from './closingQuestion';
import type { SolutionRecommendation } from '../../types';

const cards = [{ product_id: 'p1' }] as SolutionRecommendation[];

describe('splitClosingQuestion', () => {
  it('moves the closing question below the cards, once', () => {
    const result = splitClosingQuestion({ content: 'Answer.\n\nHow many?', follow_up_question: 'How many?', solution_recommendations: cards });
    expect(result).toEqual({ body: 'Answer.', question: 'How many?' });
  });

  it('leaves the text alone without cards or without a matching question', () => {
    expect(splitClosingQuestion({ content: 'Answer. How many?', follow_up_question: 'How many?' }).question).toBe('');
    expect(splitClosingQuestion({ content: 'Answer.', follow_up_question: 'How many?', solution_recommendations: cards }))
      .toEqual({ body: 'Answer.', question: '' });
  });
});
