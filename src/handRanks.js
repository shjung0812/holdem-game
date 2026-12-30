// Display metadata. Keys and ordering match the Python calculation contract.
export const HAND_RANKS = [
  { key: 'high_card', name: '하이 카드', description: '아래 족보가 없을 때 가장 높은 카드', example: 'A♠ J♥ 9♦ 6♣ 3♠' },
  { key: 'one_pair', name: '원 페어', description: '같은 숫자 카드 두 장', example: 'A♠ A♥ J♦ 7♣ 3♠' },
  { key: 'two_pair', name: '투 페어', description: '서로 다른 숫자의 페어 두 쌍', example: 'A♠ A♥ 7♦ 7♣ 3♠' },
  { key: 'three_of_a_kind', name: '트리플', description: '같은 숫자 카드 세 장', example: 'K♠ K♥ K♦ 8♣ 3♠' },
  { key: 'straight', name: '스트레이트', description: '숫자가 연속된 카드 다섯 장', example: '9♠ 8♥ 7♦ 6♣ 5♠' },
  { key: 'flush', name: '플러시', description: '같은 무늬 카드 다섯 장', example: 'A♠ J♠ 9♠ 6♠ 3♠' },
  { key: 'full_house', name: '풀 하우스', description: '트리플 한 개와 다른 숫자의 페어 한 개', example: 'K♠ K♥ K♦ 8♣ 8♠' },
  { key: 'four_of_a_kind', name: '포카드', description: '같은 숫자 카드 네 장', example: 'Q♠ Q♥ Q♦ Q♣ 3♠' },
  { key: 'straight_flush', name: '스트레이트 플러시', description: '같은 무늬로 이어지는 숫자 다섯 장', example: '9♠ 8♠ 7♠ 6♠ 5♠' },
];

