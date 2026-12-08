import type { ConversationMessage } from '../../types';

/** One answer, one order: explanation, product cards, then the closing question. */
export function splitClosingQuestion(m: Pick<ConversationMessage, 'content' | 'follow_up_question' | 'solution_recommendations'>) {
  const content = m.content || '';
  const question = (m.follow_up_question || '').trim();
  if (!question || !m.solution_recommendations?.length || !content.trimEnd().endsWith(question)) {
    return { body: content, question: '' };
  }
  return { body: content.trimEnd().slice(0, -question.length).trimEnd(), question };
}
