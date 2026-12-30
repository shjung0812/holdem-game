# 포커 진행 피드백과 현재 구현 대조

- **조사일**: 2026-12-30.
- **목적**: 사용자가 제공한 진행 피드백의 항목별 현재 동작을 코드와 대조한다. 이 기록은 조사 당시의 구현이며 이후 바뀔 수 있다.
- **근거**: [피드백 원본](../../raw/requirements/2026-12-30-poker-play-feedback.md), [게임 엔진](../../backend/domain/game.py), [게임 서비스](../../backend/services/game.py), [딜링 화면](../../src/components/OpeningDeal.jsx), [방 저장소](../../backend/infra/rooms.py).

| 항목 | 2026-12-30 코드에서 확인한 동작 | 근거 |
| --- | --- | --- |
| 토너먼트 레벨 | 방 생성 기본 SB 10·BB 20을 사용한다. 토너먼트의 시간별 레벨 상승 로직은 확인되지 않는다. | `create_room`, `start_hand` |
| 개인 카드 실제 배분 | 참여 가능한 `players`를 목록 순서로 순회하며 한 사람에게 카드 2장을 연속으로 할당한다. 딜러·SB 결정은 이 할당 뒤에 수행한다. | `start_hand` |
| 개인 카드 화면 연출 | 딜러 다음 좌석부터 순회하며 각 참가자에게 한 장씩 두 바퀴 날리는 애니메이션이 있다. 실제 서버 할당 순서와 별개다. 애니메이션은 브라우저가 숨겨졌거나 동작 줄이기가 켜진 경우 생략한다. | `OpeningDeal.jsx` |
| 딜러 버튼 | 두 번째 핸드부터 참가 가능한 다음 좌석으로 `dealerIndex`를 이동한다. 첫 핸드의 딜러가 참가할 수 없는 경우도 다음 참가 가능 좌석을 찾는다. 두 사람일 때 딜러가 SB다. 인원 변동 시 모든 특수 규칙을 검증한 것은 아니다. | `start_hand`, `next_index`, `tests/test_hand_events.py` |
| 정원 | 사람과 AI를 합해 최대 9명이다. 6인·9인 선택 설정은 확인되지 않는다. | `rooms.join`, `tests/test_room_lifecycle.py` |
| 앤티 | SB·BB 강제 베팅은 있으나 앤티 납부 로직은 확인되지 않는다. | `post_blind`, `start_hand` |
| 번 카드 | 일반 진행의 `advance`와 올인 후 공개의 `reveal_step` 모두 덱에서 공용 카드를 직접 꺼낸다. 공용 카드 공개 전 한 장을 별도로 제거하는 처리는 확인되지 않는다. | `advance`, `reveal_step` |
| 30초 행동 제한 | 연결된 사람의 차례 마감 시각은 `None`이고 시간 경과만으로 자동 행동하지 않는다. [사람의 차례 테스트](../../tests/test_unlimited_turn.py)가 이를 검사한다. | `schedule`, `tests/test_unlimited_turn.py` |
| 30초 연결 끊김 | 인증된 게임 요청이 30초 이상 없으면 감시 검사에서 이탈 처리한다. 이미 진행 중인 핸드에서는 이탈자의 자동 체크·콜을 예약한다. 이는 생각 시간 제한과 별개다. | `DISCONNECT_SECONDS`, `monitor_connections`, `auto_disconnected_turn` |

- **테스트 유의점**: 이 표는 코드 열람에 근거한 조사다. 모든 인원 조합·브라우저·방 복구 시나리오를 직접 실행해 확인한 결과는 아니다.
