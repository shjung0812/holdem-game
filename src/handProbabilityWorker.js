import { calculateProbabilities } from './handProbabilities.js';

self.onmessage = event => {
  try {
    self.postMessage({ result: calculateProbabilities(event.data.holeCards, event.data.board) });
  } catch {
    self.postMessage({ error: '확률을 계산할 수 없어요. 카드 상태를 다시 확인해 주세요.' });
  }
};
