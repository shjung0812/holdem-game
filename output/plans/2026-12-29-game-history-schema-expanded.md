# 이전 상세 스키마 초안 보관

- **작성일**: 2026-12-29.
- **목적**: 최소 스키마로 축소하기 전의 상세 초안을 보관한다. 현재 스키마는 [최소 이력 스키마](../../wiki/architecture/game-history-schema.md)를 따른다.
- **범위**: 아래 내용은 검토 당시의 제안이며 구현 또는 채택된 설계를 뜻하지 않는다.

# 이전 상세 스키마

- **요약**: 게임 참가, 핸드 진행과 정산을 저장하고 사용자 리포트와 마지막 게임 조회에 사용할 관계형 스키마를 정의한다.
- **상태**: MySQL을 기준으로 한 설계 초안이다. 테이블과 제약조건은 구현 전이다.
- **확인일**: 2026-12-29.
- **목표**: 한 게임의 참가자와 핸드, 행동과 정산을 식별하고 사용자의 게임 이력을 안전하게 조회한다.
- **범위**: 아래 필드와 제약은 구현을 위한 제안이다. SQL 마이그레이션을 실행한 결과는 아니다. 대화, AI 판단 기록, 보고서 발행본은 이 스키마의 저장 대상에 포함하지 않는다.
- **근거**: [게임·플레이 이력 저장 구조](../../wiki/architecture/game-history.md), [게임 이력 저장 기획](2026-12-29-game-history-storage-plan.md), [계정 저장소](../../backend/infra/auth_repository.py), [게임 엔진](../../backend/domain/game.py).

## 표기와 공통 규칙

- **필수와 선택**: `필수`는 값이 있어야 하며 `선택`은 `NULL`을 허용한다. PK는 기본키, FK는 외래키, UQ는 유일 제약이다.
- **ID 형식**: 새 ID는 애플리케이션이 생성하는 32자리 소문자 16진수 문자열로 제안한다. 타입은 `CHAR(32)`이며 기존 계정 ID와 같은 `ascii` 문자 집합과 `ascii_bin` 정렬을 사용한다. 서로 다른 종류의 ID를 바꿔 쓰지 않는다.
- **카드 형식**: 카드 한 장은 `{"rank":"A","suit":"♠"}`처럼 숫자·문자를 포함한 랭크와 무늬를 가진 JSON 객체로 기록한다. 랭크는 `2`~`10`, `J`, `Q`, `K`, `A`, 무늬는 `♠`, `♥`, `♦`, `♣`다. 배열의 순서는 공개 또는 배분 순서다.
- **시각과 칩**: 시각은 UTC 기준 `DATETIME(6)`, 칩과 금액은 정수 `BIGINT`로 저장한다. 순변화를 제외한 칩 수는 0 이상이며 소수 금액은 사용하지 않는다.
- **참조 무결성**: 아래의 같은 게임·핸드 여부를 보장하는 복합 FK와 대상 UQ를 생성한다. 참조하는 문자열 열의 타입·문자 집합·정렬을 대상 열과 일치시킨다. 구현 시 InnoDB 트랜잭션과 실제 서버 버전에 맞춰 제약을 검증한다.
- **방 코드와 요청 키**: `room_code`와 `request_key`는 `ascii` 문자 집합과 `ascii_bin` 정렬로 비교한다. 방 코드는 숫자 4자리 형식으로 검증한다.
- **삭제 경계**: 이력과 계정의 삭제는 관련 기록이 남은 상태에서 자동으로 연쇄 삭제하지 않는 방향을 제안한다. 삭제 요청을 처리할 때 기록·복구 상태·보고서의 범위를 함께 확인한다.

## 테이블 관계

```mermaid
erDiagram
    river_auth_users ||--o{ river_game_participants : identifies
    river_games ||--o| river_active_room_codes : uses
    river_games ||--o{ river_game_participants : has
    river_games ||--o{ river_hands : contains
    river_games ||--o{ river_game_commands : accepts
    river_hands ||--o{ river_hand_participants : includes
    river_game_participants ||--o{ river_hand_participants : plays
    river_hands ||--o{ river_hand_events : orders
    river_game_commands ||--o{ river_hand_events : causes
    river_hand_events ||--o| river_hand_actions : action
    river_hand_events ||--o| river_hand_boards : board_reveal
    river_hand_events ||--o| river_hand_public_cards : hand_reveal
    river_hands ||--o{ river_hand_pots : settles
    river_hand_pots ||--o{ river_pot_participants : funded_by
    river_pot_participants ||--o| river_pot_awards : may_receive
    river_hand_participants ||--o| river_hand_results : result
    river_games ||--o| river_game_snapshots : recovery
    river_hand_participants ||--o| river_hand_private_cards : private_cards
```

- **관계의 범위**: `river_game_snapshots`와 `river_hand_private_cards`는 별도 권한과 정책이 필요한 선택적 저장 후보이며, 나머지는 이력·조회 스키마의 초안이다. 한 핸드의 사건과 팟·정산이 동일한 게임과 참가자를 참조하도록 아래 복합 제약을 적용한다.

## 게임과 참가자

### `river_games`: 게임

- **한 행**: 게임방 한 개의 생명주기를 나타낸다. 방이 생성될 때 기록한다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `game_id` | `CHAR(32)` | 필수 | PK. 재사용하지 않는 게임 ID |
| `room_code` | `CHAR(4)` | 필수 | 참가에 사용하는 숫자 4자리 코드. 재사용 가능 |
| `status` | `VARCHAR(16)` | 필수 | `lobby`, `playing`, `finished`, `cancelled` 중 하나 |
| `state_version` | `BIGINT` | 필수 | 게임 상태가 확정될 때 증가하는 버전. 초기값 0 |
| `created_at` | `DATETIME(6)` | 필수 | 방 생성 시각 |
| `started_at` | `DATETIME(6)` | 선택 | 게임 시작 시각. 대기실이면 `NULL` |
| `ended_at` | `DATETIME(6)` | 선택 | 게임 종료 또는 취소 시각 |

- **제약**: `room_code`는 게임의 PK가 아니다. 종료된 게임의 코드는 다른 게임에서 다시 쓸 수 있다. 활성 방의 코드 중복 방지는 아래 `river_active_room_codes`에서 보장한다.
- **종료 상태**: `finished`는 게임을 정상 종료한 경우, `cancelled`는 게임을 취소한 경우다. 접속이 끊겼다는 이유만으로 게임을 종료 처리하지 않는다.

### `river_active_room_codes`: 사용 중인 방 코드

- **한 행**: 활성 게임이 사용 중인 방 코드 하나를 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `room_code` | `CHAR(4)` | 필수 | PK. 활성 게임이 사용하는 숫자 4자리 코드 |
| `game_id` | `CHAR(32)` | 필수 | UQ. FK → `river_games.game_id` |

- **제약**: 방을 만들 때 `river_games`와 이 테이블을 같은 트랜잭션에서 기록한다. 방이 종료되면 코드 사용 행을 제거하되 게임 이력의 `room_code`는 남긴다. `room_code`는 연결된 게임 행의 코드와 같아야 하며 복합 FK로 검증한다. 이를 위해 `river_games`에 `UQ(game_id, room_code)`를 둔다.

### `river_game_participants`: 게임 참가자

- **한 행**: 한 게임에 참가하는 사람 또는 AI 한 명을 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `participant_id` | `CHAR(32)` | 필수 | PK. 게임 참가자 ID |
| `game_id` | `CHAR(32)` | 필수 | FK → `river_games.game_id` |
| `participant_type` | `VARCHAR(8)` | 필수 | `human` 또는 `ai` |
| `user_id` | `CHAR(32)` | 선택 | 사람의 계정 ID. FK → `river_auth_users.id`; AI는 `NULL` |
| `display_name` | `VARCHAR(18)` | 필수 | 참가 당시 테이블에 표시한 이름 |
| `seat_no` | `SMALLINT` | 필수 | 게임 안의 좌석 번호. 0부터 시작 |
| `is_host` | `BOOLEAN` | 필수 | 해당 참가자의 호스트 여부 |
| `joined_at` | `DATETIME(6)` | 필수 | 게임에 참가한 시각 |
| `left_at` | `DATETIME(6)` | 선택 | 게임 참가가 종료된 시각. 연결 끊김만으로 기록하지 않음 |
| `starting_chips` | `BIGINT` | 필수 | 참가 시 보유 칩 |
| `ending_chips` | `BIGINT` | 선택 | 참가 종료 시 보유 칩 |

- **제약**: 사람은 `user_id`가 있고 AI는 없다. `UQ(game_id, seat_no)`로 게임 안의 좌석을 구분한다. 한 계정은 한 게임에 한 번 참가하는 초안을 기준으로 사람에게 `UQ(game_id, user_id)`를 적용한다. AI의 `NULL` 계정은 서로 다른 AI 참가자를 구분하는 데 사용하지 않는다.
- **복합 참조**: `UQ(participant_id, game_id)`를 두어 다른 테이블이 참가자와 게임의 소속을 함께 검증한다.
- **호스트 권한**: 게임당 호스트 한 명이라는 규칙은 트랜잭션과 서비스 검증으로 보장한다.
- **조회 인덱스**: `(user_id, joined_at, game_id)`로 사용자의 참가 이력을 찾는다. AI 행은 계정별 조회 대상에서 제외한다.

## 핸드와 행동

### `river_hands`: 핸드

- **한 행**: 게임 안에서 카드 배분부터 결과 확정까지의 핸드 한 판을 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `hand_id` | `CHAR(32)` | 필수 | PK. 핸드 ID |
| `game_id` | `CHAR(32)` | 필수 | FK → `river_games.game_id` |
| `hand_no` | `INT` | 필수 | 게임 안에서 1부터 증가하는 핸드 번호 |
| `status` | `VARCHAR(16)` | 필수 | `in_progress`, `settled`, `cancelled` 중 하나 |
| `dealer_participant_id` | `CHAR(32)` | 필수 | 해당 핸드의 딜러 참가자 ID |
| `small_blind` | `BIGINT` | 필수 | 해당 핸드의 스몰블라인드 기준액 |
| `big_blind` | `BIGINT` | 필수 | 해당 핸드의 빅블라인드 기준액 |
| `started_at` | `DATETIME(6)` | 필수 | 핸드 시작 시각 |
| `ended_at` | `DATETIME(6)` | 선택 | 정산 또는 취소 시각 |
| `end_reason` | `VARCHAR(16)` | 선택 | `fold_win`, `showdown`, `cancelled` 중 하나 |

- **제약**: `UQ(game_id, hand_no)`와 `UQ(hand_id, game_id)`를 둔다. `(dealer_participant_id, game_id)`는 같은 게임의 참가자를 참조한다. 상태에 맞는 종료 시각과 종료 사유를 서비스에서 검증한다.

### `river_hand_participants`: 핸드 참가자

- **한 행**: 한 핸드에 실제로 패를 받고 참가한 사람 또는 AI 한 명을 나타낸다. 핸드에 참가하지 않은 좌석은 행을 만들지 않는다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `hand_id` | `CHAR(32)` | 필수 | PK 일부. 핸드 ID |
| `participant_id` | `CHAR(32)` | 필수 | PK 일부. 게임 참가자 ID |
| `game_id` | `CHAR(32)` | 필수 | 핸드와 참가자가 속한 게임 ID |
| `seat_no` | `SMALLINT` | 필수 | 핸드 시작 시 좌석 번호 |
| `starting_chips` | `BIGINT` | 필수 | 블라인드를 내기 전 보유 칩 |
| `ending_chips` | `BIGINT` | 선택 | 정산 후 보유 칩 |
| `folded` | `BOOLEAN` | 필수 | 핸드 종료 시 폴드 여부 |
| `reached_showdown` | `BOOLEAN` | 필수 | 쇼다운에 참가했는지 여부 |

- **제약**: PK는 `(hand_id, participant_id)`다. `(hand_id, game_id)`와 `(participant_id, game_id)`를 각각 핸드와 게임 참가자의 복합 유일키에 연결해 두 행이 같은 게임에 속하는지 검증한다. 한 핸드 안의 좌석 번호는 `UQ(hand_id, seat_no)`다.
- **초기값**: `folded`와 `reached_showdown`은 핸드 시작 시 `false`이며 진행과 정산에 따라 갱신한다. `reached_showdown`은 폴드 승리가 아닌 정산에서 끝까지 남은 참가자에게 `true`다. `ending_chips`는 정산 확정 시 기록한다.
- **집계 범위**: 취소된 핸드는 참가 기록과 완료된 정산을 구분한다. 사용자 리포트의 완료 핸드 집계는 `river_hands.status = 'settled'`를 대상으로 한다.

### `river_game_commands`: 요청과 중복 방지

- **한 행**: 사용자 또는 서버가 게임 상태를 바꾸기 위해 제출한 요청 하나를 나타낸다. 하나의 요청이 여러 행동·공개·정산 기록을 만들 수 있다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `command_id` | `CHAR(32)` | 필수 | PK. 서버가 구분하는 요청 ID |
| `game_id` | `CHAR(32)` | 필수 | FK → `river_games.game_id` |
| `request_key` | `VARCHAR(128)` | 필수 | 게임 안에서 요청을 중복 확인하는 키. `ascii_bin`으로 비교 |
| `request_payload` | `JSON` | 필수 | 중복 요청이 같은 내용인지 비교할 정규화된 요청 데이터 |
| `participant_id` | `CHAR(32)` | 선택 | 요청한 게임 참가자. 자동 진행 등 서버 요청은 `NULL` |
| `command_type` | `VARCHAR(32)` | 필수 | 예: `start_hand`, `action`, `advance`, `settle` |
| `expected_version` | `BIGINT` | 필수 | 요청이 전제로 하는 게임 상태 버전 |
| `committed_version` | `BIGINT` | 필수 | 성공적으로 반영된 게임 상태 버전 |
| `committed_at` | `DATETIME(6)` | 필수 | 요청과 게임 상태를 확정한 시각 |
| `result_payload` | `JSON` | 필수 | 중복 요청에 같은 결과를 돌려주기 위한 성공 응답. 비공개 덱·패는 포함하지 않음 |

- **제약**: `UQ(game_id, request_key)`와 `UQ(command_id, game_id)`를 둔다. 참가자 요청은 `(participant_id, game_id)`로 게임 소속을 확인한다. 요청 키는 게임별로 고유해야 하며, 재시도 시 같은 요청 키와 같은 내용인지 확인한다. 다른 내용의 재사용은 거절한다.
- **저장 범위**: 이 테이블은 성공적으로 확정된 요청을 기록한다. 거절된 요청과 오류 로깅은 별도로 다룬다. `request_payload`는 동작 유형·대상·금액 등 중복 비교에 필요한 값만 저장하며, 원문 채팅이나 비공개 덱·패는 포함하지 않는다. 요청자가 다른 계정일 때 같은 키를 재사용해도 저장된 결과를 제공하지 않는다.

### `river_hand_events`: 핸드 사건 순서

- **한 행**: 행동, 공용 카드 공개, 플레이어 패 공개 또는 핸드 정산 하나를 나타낸다. 모든 사건은 같은 핸드 순서를 공유한다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `event_id` | `CHAR(32)` | 필수 | PK. 사건 ID |
| `hand_id` | `CHAR(32)` | 필수 | 사건이 속한 핸드 ID |
| `game_id` | `CHAR(32)` | 필수 | 핸드와 요청이 속한 게임 ID |
| `command_id` | `CHAR(32)` | 필수 | 사건을 확정한 요청 ID |
| `sequence_no` | `INT` | 필수 | 행동과 공개 등 사건 전체에서 1부터 증가하는 핸드 내 순서 |
| `event_type` | `VARCHAR(24)` | 필수 | `action`, `board_reveal`, `hand_reveal`, `hand_settled` 중 하나 |
| `occurred_at` | `DATETIME(6)` | 필수 | 사건 확정 시각 |

- **제약**: `UQ(hand_id, sequence_no)`와 `UQ(event_id, hand_id)`를 둔다. `(hand_id, game_id)` 및 `(command_id, game_id)`는 핸드와 요청이 같은 게임에 속하는지 검증한다. 한 요청이 여러 사건을 만들면 사건마다 순서를 부여한다.
- **세부 행**: `action`, `board_reveal`, `hand_reveal` 사건은 아래의 해당 세부 테이블에 정확히 한 행을 둔다. 세부 테이블과 `event_type`의 일치는 같은 트랜잭션과 서비스 검증으로 보장한다. `hand_settled`의 결과는 아래 정산 테이블에 기록한다.

### `river_hand_actions`: 핸드 행동

- **한 행**: 핸드에서 참가자가 낸 강제 베팅 또는 선택한 행동 하나를 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `event_id` | `CHAR(32)` | 필수 | PK. `action` 유형의 사건 ID |
| `hand_id` | `CHAR(32)` | 필수 | 핸드 ID |
| `participant_id` | `CHAR(32)` | 필수 | 행동한 핸드 참가자 ID |
| `street` | `VARCHAR(12)` | 필수 | `preflop`, `flop`, `turn`, `river` 중 하나 |
| `action_type` | `VARCHAR(16)` | 필수 | `small_blind`, `big_blind`, `fold`, `check`, `call`, `raise` 중 하나 |
| `is_all_in` | `BOOLEAN` | 필수 | 행동 후 남은 칩이 없어 올인인지 여부 |
| `pot_before` | `BIGINT` | 필수 | 행동 직전 팟. 행동으로 낼 칩은 아직 포함하지 않음 |
| `chips_added` | `BIGINT` | 필수 | 이 행동으로 실제 추가한 칩. 폴드·체크는 0 |
| `street_total_after` | `BIGINT` | 필수 | 행동 후 해당 라운드에 누적해 낸 칩 |

- **제약**: `(event_id, hand_id)`는 핸드 사건을, `(hand_id, participant_id)`는 핸드 참가자를 참조한다. 사건은 `action` 유형이어야 하며 칩 필드는 0 이상이다.
- **표현 기준**: 블라인드는 프리플롭의 강제 행동으로 기록한다. 올인은 기본 행동을 `call` 또는 `raise`로 기록하고 `is_all_in`으로 표시한다. `chips_added`와 `street_total_after`는 서로 다른 금액이며 레이즈의 목표 총액을 추가 기여액으로 취급하지 않는다.

### `river_hand_boards`: 공용 카드 공개

- **한 행**: 플롭·턴·리버에서 카드가 공개된 사건 하나를 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `event_id` | `CHAR(32)` | 필수 | PK. `board_reveal` 유형의 사건 ID |
| `hand_id` | `CHAR(32)` | 필수 | 공개가 속한 핸드 ID |
| `street` | `VARCHAR(12)` | 필수 | `flop`, `turn`, `river` 중 하나 |
| `board_cards` | `JSON` | 필수 | 해당 공개 직후까지 공개된 카드 배열 |

- **제약**: `(event_id, hand_id)`는 핸드 사건을 참조하고 `UQ(hand_id, street)`를 둔다. 사건은 `board_reveal` 유형이어야 한다. 카드 배열은 플롭 3장, 턴 4장, 리버 5장이며 각 카드는 중복되지 않아야 한다. 이전 단계 배열과 이어지는지 서비스에서 검증한다. 이후 카드가 공개되기 전에는 그 카드를 이전 시점의 조회나 AI 입력에 포함하지 않는다.

### `river_hand_public_cards`: 공개된 플레이어 패

- **한 행**: 쇼다운에서 한 참가자의 패를 실제로 공개한 사건을 나타낸다. 폴드한 참가자의 미공개 패에는 행을 만들지 않는다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `event_id` | `CHAR(32)` | 필수 | PK. `hand_reveal` 유형의 사건 ID |
| `hand_id` | `CHAR(32)` | 필수 | 공개가 속한 핸드 ID |
| `participant_id` | `CHAR(32)` | 필수 | 패를 공개한 핸드 참가자 ID |
| `cards` | `JSON` | 필수 | 실제로 공개된 두 장의 카드 |

- **제약**: `(event_id, hand_id)`는 핸드 사건을, `(hand_id, participant_id)`는 핸드 참가자를 참조한다. `UQ(hand_id, participant_id)`를 둔다. 공개 여부와 공개 순서는 연결된 사건으로 확인한다.
- **공개 경계**: 이 행은 공개된 이후의 조회에만 제공한다. 별도의 비공개 패 저장 여부와 관계없이 실제 공개된 패를 기록한다.

## 정산

### `river_hand_pots`: 핸드별 팟

- **한 행**: 핸드가 끝난 뒤 별도로 분배되는 메인 팟 또는 사이드 팟 하나를 나타낸다. 미매칭 반환액은 팟에 포함하지 않는다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `pot_id` | `CHAR(32)` | 필수 | PK. 팟 ID |
| `hand_id` | `CHAR(32)` | 필수 | FK → `river_hands.hand_id` |
| `pot_no` | `INT` | 필수 | 0은 메인 팟, 1 이상은 생성 순서의 사이드 팟 |
| `amount` | `BIGINT` | 필수 | 이 팟에서 분배할 칩 합계 |

- **제약**: `UQ(hand_id, pot_no)`와 `UQ(pot_id, hand_id)`를 둔다. `amount`는 0보다 커야 한다.

### `river_pot_participants`: 팟 기여와 수령 자격

- **한 행**: 한 핸드 참가자가 해당 팟에 기여한 금액과 수령 자격을 나타낸다. 폴드한 사람의 기여도 기록한다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `pot_id` | `CHAR(32)` | 필수 | PK 일부. 팟 ID |
| `participant_id` | `CHAR(32)` | 필수 | PK 일부. 핸드 참가자 ID |
| `hand_id` | `CHAR(32)` | 필수 | 팟과 참가자가 속한 핸드 ID |
| `contribution` | `BIGINT` | 필수 | 반환액을 제외하고 해당 팟에 기여한 칩 |
| `eligible` | `BOOLEAN` | 필수 | 해당 팟을 수령할 자격이 있는지 여부 |

- **제약**: PK는 `(pot_id, participant_id)`다. `(pot_id, hand_id)`와 `(hand_id, participant_id)`를 각각 팟과 핸드 참가자에 연결한다. `contribution`은 0 이상이며, 기여액이 0인 행은 해당 팟의 수령 자격이 있는 경우에만 허용한다. 팟별 기여액 합계는 `river_hand_pots.amount`와 일치해야 한다.

### `river_pot_awards`: 팟별 수령

- **한 행**: 한 팟에서 한 참가자에게 지급된 금액을 나타낸다. 공동 승리이면 팟 하나에 여러 행이 생긴다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `pot_id` | `CHAR(32)` | 필수 | PK 일부. 팟 ID |
| `participant_id` | `CHAR(32)` | 필수 | PK 일부. 수령한 핸드 참가자 ID |
| `amount` | `BIGINT` | 필수 | 해당 참가자가 이 팟에서 받은 칩 |

- **제약**: PK와 FK는 `(pot_id, participant_id)`이며 `river_pot_participants`를 참조한다. 수령자는 `eligible = true`여야 하고 `amount`는 0보다 커야 한다. 팟별 수령액 합계는 해당 팟의 `amount`와 같아야 한다. 폴드 승리, 미매칭 금액과 사이드 팟의 수령 자격은 게임 엔진의 정산 사례와 대조해 검증한다.

### `river_hand_results`: 핸드 참가자별 결과

- **한 행**: 정산이 확정된 핸드의 참가자별 기여액과 반환액을 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `hand_id` | `CHAR(32)` | 필수 | PK 일부. 핸드 ID |
| `participant_id` | `CHAR(32)` | 필수 | PK 일부. 참가자 ID |
| `contribution` | `BIGINT` | 필수 | 핸드 동안 실제로 낸 칩 합계. 반환 전 금액 |
| `refund` | `BIGINT` | 필수 | 매칭되지 않아 참가자에게 돌려준 칩 |
| `hand_rank` | `VARCHAR(32)` | 선택 | 공개가 허용된 경우의 족보 명칭 |
| `settled_at` | `DATETIME(6)` | 필수 | 결과 확정 시각 |

- **제약**: PK와 FK는 `(hand_id, participant_id)`이며 핸드 참가자를 참조한다. `0 ≤ refund ≤ contribution`이다. 참가자의 팟별 기여액 합계와 반환액을 더한 값은 `contribution`과 일치해야 한다.
- **리포트 계산**: 해당 참가자의 팟별 수령액 합계를 `payout`이라 하면 순변화는 `payout + refund - contribution`이다. `ending_chips`는 `starting_chips + 순변화`와 일치해야 한다. 핸드 전체의 순변화 합은 0이어야 한다.

### 정산 기록 예시

- **상황**: 참가자 A, B, C가 각각 100, 60, 20칩을 냈다. A의 매칭되지 않은 40칩은 A에게 반환하고, 메인 팟 60칩은 C가, 사이드 팟 80칩은 B가 받는다.

| 참가자 | 낸 칩 `contribution` | 반환 `refund` | 팟 수령 합계 | 순변화 |
| --- | ---: | ---: | ---: | ---: |
| A | 100 | 40 | 0 | -60 |
| B | 60 | 0 | 80 | +20 |
| C | 20 | 0 | 60 | +40 |

- **저장**: `river_hand_pots`에 60칩 메인 팟과 80칩 사이드 팟을 기록한다. `river_pot_participants`에는 메인 팟에 A·B·C가 각각 20칩, 사이드 팟에 A·B가 각각 40칩을 기여한 것으로 기록한다. `river_pot_awards`에는 메인 팟의 C 수령액과 사이드 팟의 B 수령액을 기록한다.
- **합계 확인**: 세 참가자의 기여액 합계 180칩은 팟 수령 합계 140칩과 반환액 40칩의 합과 같다. 참가자별 순변화의 합은 0이다.

## 선택적 별도 저장

### `river_game_snapshots`: 진행 상태 복구용

- **목적**: 서버 종료 후 게임을 재개하기 위한 서버 내부 상태를 저장하는 초안이다. 이력이나 마지막 게임 정보만으로는 실행 상태가 복구되지 않는다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `game_id` | `CHAR(32)` | 필수 | PK. FK → `river_games.game_id` |
| `state_version` | `BIGINT` | 필수 | 이 상태가 나타내는 게임 버전 |
| `format_version` | `INT` | 필수 | 복구 상태 형식의 버전 |
| `state_payload` | `JSON` | 필수 | 덱·비공개 패·차례·칩·베팅·타이머 등의 실행 상태 |
| `saved_at` | `DATETIME(6)` | 필수 | 해당 상태 확정 시각 |

- **권한**: `state_payload`에는 덱 순서와 공개되지 않은 패가 포함될 수 있다. 일반 이력 조회, 리포트와 AI 입력에 제공하지 않는다. 접근 범위와 데이터 보호·삭제 정책을 설계한다.
- **저장 경계**: 이 행을 사용할 경우 `state_version`을 `river_games.state_version`과 일치시켜야 한다. 게임 버전 변경, 관련 사건과 복구 상태를 한 트랜잭션으로 확정하는 방안을 제안한다. 메모리 상태와 DB만 각각 갱신해 두 작업이 원자적이라고 가정하지 않는다.
- **재시작 작업**: 타이머와 AI 작업은 저장된 시각·게임 버전을 재검사해 재예약한다. 중복 실행과 종료된 게임의 작업 재개를 방지한다.

### `river_hand_private_cards`: 비공개 패 기록 후보

- **목적**: 본인 리포트에 자신의 패를 보여 주기 위한 선택적 기록 초안이다. 패 수집이나 공개를 확정하는 정의가 아니다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `hand_id` | `CHAR(32)` | 필수 | PK 일부. 핸드 ID |
| `participant_id` | `CHAR(32)` | 필수 | PK 일부. 패의 소유자 |
| `cards` | `JSON` | 필수 | 해당 참가자에게 배분한 두 장 |

- **제약**: PK와 FK는 `(hand_id, participant_id)`이며 핸드 참가자를 참조한다. 두 카드는 서로 달라야 한다. 참가자·공용 카드 사이의 중복도 서버에서 검증한다.
- **접근 범위**: 패의 소유자와 쇼다운에서 실제 공개된 정보를 별도로 취급한다. 이 테이블의 존재만으로 다른 사용자나 AI에 패를 제공하지 않는다. 공개 시점과 보관·삭제 정책은 별도 설계한다.

## 사용 흐름과 저장 경계

- **마지막 게임 조회**: 인증된 `user_id`로 `river_game_participants`를 조회한다. `joined_at` 내림차순과 `game_id` 내림차순으로 한 게임을 선택하고, 게임 ID로 실제 방과 같은 계정의 좌석을 확인한다. 같은 시각에 참가한 기록의 순서는 게임 ID로 결정한다. 과거 방 코드는 식별에 단독 사용하지 않는다.
- **복귀 동의**: 서버는 돌아갈 수 있는 게임을 찾으면 참가자에게 복귀 여부를 묻는다. 참가자가 수락하면 게임 ID와 계정으로 방과 기존 좌석을 다시 확인한다. 기존 좌석을 찾지 못할 때 복귀 요청이 새 참가자를 생성하지 않도록 한다.
- **리포트 조회**: 사용자 ID → 게임 참가자 → 핸드 참가자 → 정산된 핸드·행동·팟 수령 순서로 읽는다. 시간 필터는 핸드 종료 시각을 기준으로 하고 기간과 핸드 수를 결과에 함께 표시하는 방안을 제안한다.
- **원자적 확정 제안**: 같은 DB 트랜잭션에서 요청 키와 기대 버전을 확인하고, 새로운 상태 버전·핸드 사건·행동·공개·정산 기록과 복구 상태를 저장한 뒤 커밋한다. 커밋 성공 후 결과를 반환하고 메모리 화면 상태를 갱신한다. 실패 시 기록과 버전은 함께 되돌린다. 복구 상태 없이 메모리 게임만 실행하는 단계에서는 이 원자적 상태 확정과 서버 재시작 복구를 보장하지 않는다.
- **동시성 검증**: 같은 버전으로 요청 두 개가 들어왔을 때 하나만 확정되는지, 같은 요청을 재전송해도 행동과 정산이 한 번만 기록되는지 확인한다. 자동 진행과 AI 요청도 같은 경계를 사용한다.
- **복구와 실패 검증**: 커밋 직전·직후 프로세스가 종료된 경우, 메모리 반영이 실패한 경우, 타이머나 AI 응답이 늦게 도착한 경우를 별도로 시험한다. 재시작 후 복구 전후의 차례·카드·칩과 사건 순서가 일치해야 한다.
- **마이그레이션 검증**: 실제 MySQL 버전, 복합 FK·문자 집합·정렬과 유일 제약, 체크 제약의 동작을 대상으로 시험한다. 게임 이력이 없는 기존 계정도 그대로 로그인할 수 있어야 한다. 원본 사건이 없는 이전 핸드를 임의로 생성하지 않는다.
