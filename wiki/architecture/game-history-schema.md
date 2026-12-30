# 게임·플레이 이력 최소 스키마

- **요약**: 게임, 참가자, 핸드, 핸드 참가자와 사건 다섯 테이블로 마지막 게임 조회와 기본 리포트를 지원하는 구조를 제안한다.
- **상태**: MySQL 마이그레이션을 서비스 DB에 적용했다. A 게임 기록·마지막 게임 복귀와 서버 재시작 복구를 구현했다. 현재 실행 중인 서버에는 재시작 후 반영된다.
- **확인일**: 2026-12-29.
- **목표**: 마지막 A 게임을 조회하고 방 운영과 사용자별 핸드·행동·칩 결과를 기록한다.
- **범위**: 사람과 AI의 식별 정보는 기존 `river_auth_users`를 확장해 사용한다. 게임·핸드 이력과 별도 테이블의 서버 재시작 복구 상태를 다룬다.
- **근거**: [게임·플레이 이력 저장 구조](game-history.md), [게임 이력 저장 기획](../../output/plans/2026-12-29-game-history-storage-plan.md), [계정 저장소](../../backend/infra/auth_repository.py), [게임 엔진](../../backend/domain/game.py).

## 공통 규칙

- **표기**: `필수`는 `NOT NULL`, `선택`은 `NULL` 허용을 뜻한다. PK는 기본키, FK는 외래키, UQ는 유일 제약이다.
- **ID**: 게임·참가자·핸드 ID는 32자리 소문자 16진수 `CHAR(32)`로 제안한다. 계정 ID와 참조 ID는 기존 계정 테이블에 맞춰 `ascii` 문자 집합과 `ascii_bin` 정렬을 사용한다. AI 모델은 제공자와 모델 식별자를 함께 기록한다.
- **시간**: `DATETIME(6)`에는 애플리케이션이 UTC로 변환한 값을 저장하고, 한국 사용자의 화면과 리포트에는 `Asia/Seoul` 기준으로 변환해 표시하는 안이다. `DATETIME` 값 자체에는 시간대가 저장되지 않으므로 저장과 조회 시 UTC라는 규칙을 적용해야 한다. 예를 들어 UTC `2026-12-29 03:00`은 한국 시간 `2026-12-29 12:00`이다. 한국 날짜를 조회할 때도 한국 시간의 기간 경계를 UTC로 변환해 비교한다. [MySQL 날짜·시간 설명](https://dev.mysql.com/doc/refman/8.4/en/datetime.html).
- **금액**: 칩은 정수 `BIGINT`를 사용한다. 낸 칩과 받은 칩은 0 이상이고, 순변화는 이 값을 이용해 계산한다.
- **카드**: 공개 카드는 `{"rank":"A","suit":"♠"}` 형식의 JSON 객체로 기록한다. 랭크는 `2`~`10`, `J`, `Q`, `K`, `A`, 무늬는 `♠`, `♥`, `♦`, `♣`다.
- **참조 검증**: 사건의 참가자는 해당 핸드의 참가자여야 한다. 핸드 참가자의 게임 소속은 아래 서비스 검증으로 확인한다. 실제 MySQL 서버 버전과 제약 동작은 마이그레이션 전에 검증한다.

## 테이블 관계

```mermaid
erDiagram
    river_auth_users ||--o{ river_game_participants : identifies
    river_games o|--o{ river_auth_users : last_a_game
    river_games ||--o{ river_game_participants : has
    river_games ||--o{ river_hands : contains
    river_game_participants ||--o{ river_hand_participants : plays
    river_hands ||--o{ river_hand_participants : includes
    river_hands ||--o{ river_hand_events : records
    river_hand_participants o|--o{ river_hand_events : acts
```

- **범위**: `river_auth_users`는 기존 계정 테이블을 확장하는 제안이다. 이력용 신규 테이블은 아래 다섯 개다.

## 계정과 참가자 식별

### `river_auth_users`: 사람과 AI의 공통 식별 정보

- **한 행**: 사람 계정 또는 제공자·모델 이름으로 식별하는 AI 모델 하나를 나타낸다. 아래는 기존 테이블을 확장하는 제안이며 기존 인증 코드에는 적용되지 않았다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `id` | `CHAR(32)` | 필수 | PK. 사람 계정 또는 AI 모델의 공통 ID |
| `email` | `VARCHAR(254)` | 선택 | 사람의 로그인 이메일. AI는 `NULL` |
| `password_hash` | `VARCHAR(255)` | 선택 | 사람의 비밀번호 해시. AI는 `NULL` |
| `nickname` | `VARCHAR(18)` | 선택 | 사람의 닉네임. AI는 `NULL` |
| `verified` | `BOOLEAN` | 필수 | 기존 이메일 확인 상태. AI는 `false`로 두고 이메일 인증에 사용하지 않음 |
| `model_provider` | `VARCHAR(64)` | 선택 | AI 모델 제공자. 사람은 `NULL` |
| `model_name` | `VARCHAR(191)` | 선택 | 제공자의 모델 이름. 사람은 `NULL` |
| `last_a_game_id` | `CHAR(32)` | 선택 | FK → `river_games.game_id`. 사람의 마지막 A 게임 |

- **사람 행**: `email`, `password_hash`, `nickname`은 필수이고 `model_provider`, `model_name`은 `NULL`이다. 이메일은 기존처럼 중복될 수 없다.
- **AI 행**: `model_provider`와 `model_name`은 비어 있지 않은 값이어야 하고 사람용 이메일·비밀번호·닉네임은 `NULL`이다. `UQ(model_provider, model_name)`으로 같은 제공자의 같은 모델을 식별한다. 제공자는 소문자로 정규화하고 모델 이름은 제공자가 정한 대소문자를 보존해 `utf8mb4_bin`으로 비교한다. 예를 들어 `upstage`와 `solar-mini4`를 함께 저장한다. 동일한 모델 이름이라도 제공자가 다르면 별개의 AI다. 모델 이름이 제공자의 변경 가능한 별칭이면 이름만으로 실제 모델 버전의 재현을 보장하지 않는다.
- **공통 ID**: 게임 참가자는 사람과 AI 모두 `river_auth_users.id`를 참조한다. 모델별 별칭을 별도 열에 복제하지 않고 AI 표시에는 제공자와 모델 이름을 사용한다.
- **마지막 A 게임**: 사람의 방 생성·참가·기존 좌석 복귀가 성공하면 해당 게임 ID를 갱신한다. AI는 항상 `NULL`이다. 계정 행을 잠그고 참가 기록과 ID 갱신을 같은 트랜잭션으로 확정해 동시 요청의 순서를 정한다. 실패한 참가와 상태 조회는 ID를 바꾸지 않는다. 게임이 끝나도 ID를 보존해 이전 게임이 잘못 복귀 대상으로 선택되지 않게 한다.
- **참조 검증**: FK는 게임의 존재만 보장한다. 서버는 ID를 갱신하기 전에 A 모드와 해당 사람의 참가를 확인한다. 조회와 복귀 수락 시에도 같은 게임과 본인의 좌석을 재확인한다.
- **인증 경계**: AI 행은 게임에서 식별하기 위한 계정 행이다. 사람의 이메일 로그인·비밀번호 재설정이나 로그인 세션 발급 대상으로 사용하지 않도록 인증·세션 발급과 세션 조회에서 사람 행만 허용하는 방안을 제안한다.
- **기존 스키마와의 차이**: 기존 사람 계정의 이메일·비밀번호·닉네임은 `NOT NULL`이다. AI 행을 추가하려면 해당 열의 허용 범위, 사람·AI 행의 필수 값 제약, 모델 고유 제약과 기존 인증·세션 처리를 함께 변경해야 한다.

## 게임과 참가자

### `river_games`: 게임

- **한 행**: 방이 생성된 시점부터 게임이 종료될 때까지의 게임 하나를 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `game_id` | `CHAR(32)` | 필수 | PK. 방 코드와 별도의 게임 고유 ID |
| `room_code` | `CHAR(4)` | 필수 | 사람이 방을 찾을 때 쓰는 숫자 4자리 코드 |
| `mode` | `VARCHAR(1)` | 필수 | `A` 또는 `B`. 초기 구현은 `A` |
| `status` | `VARCHAR(16)` | 필수 | `lobby`, `playing`, `finished`, `cancelled` 중 하나 |
| `active_room_code` | `CHAR(4)` | 선택 | 상태에서 계산되는 생성 열. `lobby`·`playing`이면 `room_code`, 그 외에는 `NULL` |
| `creator_id` | `CHAR(32)` | 필수 | FK → `river_auth_users.id`. 방을 만든 사람 |
| `host_id` | `CHAR(32)` | 필수 | FK → `river_auth_users.id`. 현재 호스트, 종료 후에는 최종 호스트 |
| `closing_reason` | `VARCHAR(24)` | 선택 | `host_request` 또는 `one_human_left` (이전 이름이며 현재는 마지막 사람의 이탈을 의미) |
| `closing_requested_at` | `DATETIME(6)` | 선택 | 종료 절차가 시작된 시각 |
| `created_at` | `DATETIME(6)` | 필수 | 방 생성 시각 |
| `ended_at` | `DATETIME(6)` | 선택 | 게임 종료 또는 취소 시각 |

- **방 코드**: `room_code`와 `active_room_code`는 `ascii_bin`으로 비교한다. `UQ(active_room_code)`로 사용 중인 코드의 중복을 막는다. 종료된 게임은 생성 열이 `NULL`이므로 같은 코드를 쓰던 과거 기록을 남길 수 있다. MySQL의 [생성 열](https://dev.mysql.com/doc/refman/8.4/en/create-table-generated-columns.html)과 [`NULL`을 허용하는 유일 인덱스](https://dev.mysql.com/doc/refman/8.4/en/create-index.html)를 이용하는 제안이다.
- **방 존재 확인**: `status`가 활성이라고 해서 실제로 접근 가능한 게임방이 있다는 뜻은 아니다. 복귀할 때는 게임 ID로 실제 방과 좌석을 확인한다. 게임을 종료하거나 서버가 재시작될 때 코드 예약 상태를 정리하는 절차도 필요하다.
- **게임 식별**: 방 코드는 다시 사용될 수 있으므로 마지막 게임과 기존 좌석은 `game_id`로 식별한다.
- **호스트와 종료**: 생성자와 호스트는 해당 게임의 사람 참가자인지 서버가 검사한다. 호스트 승계 시 `host_id`를 갱신하고 방이 끝난 뒤에는 고정한다. 종료 사유와 시각은 함께 기록하며, 종료 절차가 시작되면 새 핸드를 막고 진행 중인 핸드를 정산한 뒤 종료한다. 종료 요청자와 중간 승계 이력은 이 필드만으로 복원되지 않는다.
- **종료 상태**: 활성 상태의 `ended_at`은 `NULL`이다. 종료·취소 시 `ended_at`을 기록한다. 코드 예약 해제는 종료를 확정한 뒤 수행한다.

### `river_game_participants`: 게임 참가자

- **한 행**: 한 게임에 참가하는 사람 또는 AI 한 명을 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `participant_id` | `CHAR(32)` | 필수 | PK. 게임 참가자 ID |
| `game_id` | `CHAR(32)` | 필수 | FK → `river_games.game_id` |
| `user_id` | `CHAR(32)` | 필수 | FK → `river_auth_users.id`. 사람과 AI 모두의 공통 식별자 |
| `seat_no` | `SMALLINT` | 필수 | 게임 안의 좌석 번호 |
| `joined_at` | `DATETIME(6)` | 필수 | 참가 시각 |
| `left_at` | `DATETIME(6)` | 선택 | 퇴장을 확정하고 좌석을 반환한 시각 |
| `active_seat_no` | `SMALLINT` | 선택 | 생성 열. `left_at`이 `NULL`이면 `seat_no`, 아니면 `NULL` |

- **좌석과 참가자**: `seat_no`는 1~9의 게임별 좌석 번호다. `UQ(game_id, active_seat_no)`로 점유 중인 좌석의 중복을 막고 퇴장한 과거 참가자의 좌석 번호는 보존한다. 같은 방에서 좌석을 다시 배정받으면 새 참가 행을 만든다. 30초 연결 끊김에 따른 이탈도 좌석 반환 시 `left_at`을 채운다. 진행 중인 핸드는 해당 참가자의 정산을 완료한 뒤 좌석을 반환한다.
- **이름과 모델 조회**: `user_id`로 `river_auth_users`를 조회해 사람은 닉네임을, AI는 `model_provider`와 `model_name`을 표시한다. 사람의 참가 당시 닉네임은 따로 저장하지 않으므로 닉네임이 바뀌면 이력에도 변경된 이름이 표시된다.
- **같은 모델의 여러 좌석**: 하나의 AI 모델 행을 여러 참가자 행이 참조할 수 있다. 이때 `user_id`는 같아도 `participant_id`와 `seat_no`는 서로 다르다. 사람 계정의 게임 내 중복 참가 방지는 참가 처리에서 별도로 검증한다.
- **동시 참가 검증**: 같은 게임의 참가 요청을 직렬화한 뒤 사람 계정의 기존 좌석을 확인하고 참가자를 추가하는 방안을 제안한다. 사람 계정의 중복을 막으면서 같은 AI 모델의 여러 좌석을 허용하기 위해 모든 `user_id`에 `UQ(game_id, user_id)`를 적용하지 않는다.
- **조회 인덱스**: `(user_id, game_id)`는 사용자별 참가와 좌석을 찾는다. 핸드와 참가자의 게임 일치는 서버에서 검증하므로 사용하지 않는 `UQ(game_id, participant_id)`는 두지 않는다.

## 핸드와 이력

### `river_hands`: 핸드

- **한 행**: 한 게임에서 카드 배분부터 정산까지의 한 판을 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `hand_id` | `CHAR(32)` | 필수 | PK. 핸드 ID |
| `game_id` | `CHAR(32)` | 필수 | FK → `river_games.game_id` |
| `hand_no` | `INT` | 필수 | 게임 안에서 1부터 증가하는 핸드 번호 |
| `small_blind` | `BIGINT` | 필수 | 스몰블라인드 기준액 |
| `big_blind` | `BIGINT` | 필수 | 빅블라인드 기준액 |
| `started_at` | `DATETIME(6)` | 필수 | 핸드 시작 시각 |
| `ended_at` | `DATETIME(6)` | 선택 | 정산 또는 취소 시각 |
| `end_reason` | `VARCHAR(16)` | 선택 | `fold_win`, `showdown`, `cancelled`. 진행 중이면 `NULL` |

- **제약**: `UQ(game_id, hand_no)`를 둔다. `end_reason`과 `ended_at`은 함께 존재하거나 함께 `NULL`이어야 한다. 두 값이 모두 `NULL`이면 진행 중이며 `fold_win` 또는 `showdown`이면 정산이 끝난 핸드다. 딜러는 아래 핸드 참가자의 `position_names`에서 확인한다.

### `river_hand_participants`: 핸드별 참가자와 결과

- **한 행**: 핸드에서 패를 받고 참가한 사람 또는 AI 한 명과 시작 시 보유 칩을 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `hand_id` | `CHAR(32)` | 필수 | PK 일부. FK → `river_hands.hand_id` |
| `participant_id` | `CHAR(32)` | 필수 | PK 일부. FK → `river_game_participants.participant_id` |
| `starting_chips` | `BIGINT` | 필수 | 블라인드를 내기 전 보유 칩 |
| `position_names` | `JSON` | 필수 | 이 핸드의 포지션 명칭 배열. 예: `["BTN", "SB"]` |

- **제약**: PK는 `(hand_id, participant_id)`다. 핸드와 참가자의 게임 ID는 각각 참조한 행에서 확인할 수 있으므로 이 테이블에 `game_id`를 다시 저장하지 않는다. 두 행이 같은 게임에 속하는지는 기록 전에 서비스에서 검증한다. 이 검증은 단일 FK 두 개만으로 보장되지 않는다.
- **포지션**: `seat_no`는 게임 안에서 자리를 가리키고 `position_names`는 해당 핸드의 역할을 나타낸다. 포지션을 쉽게 조회하기 위해 파생 가능한 역할을 저장하므로 핸드 시작 시의 딜러·블라인드와 일치하도록 함께 검증한다. 예를 들어 헤즈업에서 딜러 버튼과 스몰블라인드를 함께 맡으면 `["BTN", "SB"]`로 기록한다. `BTN`, `SB`, `BB`, `UTG`, `HJ`, `CO` 등 각 명칭의 부여는 핸드 참가 인원과 딜러 위치를 기준으로 한다. 핸드가 바뀌면 같은 좌석의 포지션도 달라질 수 있다.
- **포지션 검증**: 각 핸드에는 `BTN`, `SB`, `BB`를 각각 한 명에게 부여하며, 헤즈업에서는 `BTN`과 `SB`가 같은 참가자다. 블라인드 역할이 행동 이력의 강제 베팅과 일치하는지 서비스에서 검증한다. 딜러 ID를 `river_hands`에 다시 저장하지 않는다.
- **리포트 인덱스**: `(participant_id, hand_id)`로 게임 참가자의 핸드 목록을 찾는다.
- **결과 계산**: 참가자가 낸 칩은 `action.chips_added`, 반환액은 `refund.amount`, 수령액은 `pot_award.amount`를 각각 합산한다. 순변화는 수령액 + 반환액 - 낸 칩이다. 폴드 여부는 `action`의 `fold`, 쇼다운 참가 여부는 핸드 종료 사유가 `showdown`이고 폴드하지 않은 참가자인지로 계산한다.
- **중복 방지**: 기여액·반환액·수령액과 폴드 여부를 이 테이블에 다시 저장하지 않고 사건에서 계산한다.

### `river_hand_events`: 핸드 사건

- **한 행**: 핸드에서 발생한 행동, 카드 공개 또는 팟 수령 하나를 순서대로 나타낸다.

| 필드 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `hand_id` | `CHAR(32)` | 필수 | PK 일부. FK → `river_hands.hand_id` |
| `participant_id` | `CHAR(32)` | 선택 | 사건의 참가자. 공용 카드 공개는 `NULL` |
| `sequence_no` | `INT` | 필수 | PK 일부. 핸드 안에서 1부터 증가하는 사건 순서 |
| `event_type` | `VARCHAR(24)` | 필수 | 아래 사건 유형 중 하나 |
| `payload` | `JSON` | 필수 | 사건 유형별 값 |
| `occurred_at` | `DATETIME(6)` | 필수 | 사건이 확정된 시각 |

- **제약**: PK는 `(hand_id, sequence_no)`이며 이 두 값을 사건 식별자로 사용한다. 별도의 사건 ID는 두지 않는다. 참가자가 있는 사건은 `(hand_id, participant_id)`가 `river_hand_participants`를 참조한다. DB의 FK는 `participant_id`가 `NULL`이면 참가자를 검사하지 않으므로 사건 유형별 필수 여부는 서비스에서 검증한다.
- **`action`**: `participant_id`가 필수다. `payload`에는 단계(`street`), 행동(`small_blind`, `big_blind`, `fold`, `check`, `call`, `raise`), 올인 여부(`is_all_in`), 행동 전 팟(`pot_before`), 실제 추가 칩(`chips_added`), 행동 후 라운드 총액(`street_total_after`)을 기록한다. `street` 값은 `preflop`, `flop`, `turn`, `river`이며 `is_all_in`은 불리언, 칩 값은 0 이상의 정수다. 폴드·체크의 추가 칩은 0이다.
- **행동 선택 방식**: 블라인드를 제외한 `action`의 `payload.decision_source`는 `participant`, `disconnect_auto`, `ai_fallback` 중 하나다. 참가자가 사람이면 `participant` 또는 `disconnect_auto`, AI면 `participant` 또는 `ai_fallback`이다. 블라인드에는 이 필드를 두지 않는다. 자동 행동의 실제 칩 변화는 손익에 반영한다.
- **`board_reveal`**: `participant_id`는 `NULL`이다. `payload`에는 `street`와 `cards`를 기록한다. `street`는 `flop`, `turn`, `river`이고 `cards`는 해당 단계까지 공개된 공용 카드 배열이다. 플롭은 3장, 턴은 4장, 리버는 5장이다.
- **`showdown_reveal`**: `participant_id`가 필수다. `payload.cards`에는 실제로 공개한 해당 참가자의 카드 두 장을 기록한다. 공개하지 않은 패는 사건에 넣지 않는다.
- **`refund`**: `participant_id`가 필수다. `payload.amount`에는 매칭되지 않아 참가자에게 돌려준 0보다 큰 정수 칩을 기록한다. 반환액이 없으면 사건을 만들지 않는다.
- **`pot_award`**: `participant_id`가 필수다. `payload`에는 팟 번호(`pot_no`, 메인 팟은 0)와 해당 참가자가 이 팟에서 받은 칩(`amount`)을 기록한다. `pot_no`는 0 이상의 정수, `amount`는 0보다 큰 정수다. 공동 승리면 수령자별로 사건을 둔다.
- **정산 검증**: 핸드별 전체 `pot_award.amount`와 `refund.amount`의 합은 `action.chips_added`의 합과 일치해야 한다. 참가자별 반환액은 해당 참가자의 총 기여액보다 클 수 없다. 같은 핸드·팟·수령자의 수령 사건은 한 번만 기록하도록 서비스에서 검증한다. 팟별 기여액과 수령 자격은 별도 열로 저장하지 않으므로 상세 정산 검증은 행동 이력을 함께 사용한다.
- **검증 책임**: 사건 유형, JSON의 필수 필드와 칩 범위, 카드 중복, 공개 순서와 참가자 자격은 서버에서 검증한다. 사건을 기록한 시점보다 먼저 공개되지 않은 카드는 과거 시점의 조회나 AI 입력에 제공하지 않는다.

## 조회와 보호

- **마지막 게임**: 인증된 사람의 `last_a_game_id`를 읽는다. ID에 해당하는 A 게임과 계정의 점유 좌석 또는 보존 잔액을 확인하고, 실제 방이 살아 있으면 복귀 여부를 묻는다. ID가 없거나 마지막 방이 종료된 경우 이전 게임을 조회하지 않는다. 실제 방을 조회할 수 없는 오류와 방이 사라진 경우는 구분한다.
- **리포트**: 사용자 ID로 게임 참가 기록을 찾고, 해당 참가자의 종료 사유가 `fold_win` 또는 `showdown`인 핸드와 사건을 조회한다. `cancelled`는 완료 핸드 집계에서 제외한다. 핸드 수, 폴드·쇼다운 횟수와 칩 순변화를 집계할 수 있다. 핸드 종료 시각으로 기간을 제한한다.
- **정보 공개**: 본인의 이력만 조회하도록 인증과 참가자 소유를 확인한다. 사건에는 실제로 공개된 카드만 기록하며 다른 참가자의 미공개 패와 실제 덱 순서를 리포트나 AI 입력으로 제공하지 않는다.
- **기본 범위 밖**: 본인의 비공개 패, 대화 원문과 서버 재시작 복구 상태는 이력용 다섯 테이블에 저장하지 않는다. 복구 상태에는 현재 방의 비공개 카드와 대화가 포함되며 리포트에는 제공하지 않는다. 리포트 발행본과 본인의 패를 포함한 장기 분석은 별도다.
- **저장 일관성**: 같은 핸드의 사건과 핸드 종료 사유·종료 시각은 하나의 DB 트랜잭션으로 저장하는 방안을 제안한다. 현재처럼 실행 상태가 메모리에 있으면 DB 트랜잭션만으로 메모리 변경과 기록 저장의 동시 성공이나 서버 재시작 후 복구를 보장하지 못한다.
- **중복 요청**: 핸드 ID와 순서의 PK는 같은 순서의 사건이 중복 저장되는 것은 막지만, 같은 사용자 요청이 서로 다른 순번으로 다시 처리되는 것을 막지는 못한다. 요청의 중복 적용 방지는 게임 상태 저장 방식과 함께 별도로 설계해야 한다.
- **마이그레이션 순서**: 기존 계정 확장과 게임·참가 테이블 생성 후 마지막 게임 FK를 추가한다. 기존 계정·세션을 유지하고 기존 계정의 마지막 게임은 `NULL`로 둔다. MySQL의 기존 `CREATE TABLE IF NOT EXISTS`만으로 기존 테이블이 변경되지는 않는다. 테스트 DB에서 마이그레이션과 역방향 복구 절차를 검증한다.
- **마이그레이션 파일**: [001_game_history.sql](../../backend/migrations/001_game_history.sql)을 2026-12-29에 서비스 DB의 MySQL 8.0.46에 적용했다. 적용 전 인증 테이블을 로컬에 백업하고 기존 계정과 세션의 보존을 확인했다. 격리된 MySQL 8.4에서 계정·방 코드·좌석 제약도 시험했다. DDL은 중간 실패 시 앞선 변경이 남을 수 있어 적용 전 백업과 실패 복구 절차가 필요하다.
- **실행 설정**: `RIVER_HISTORY_ENABLED=1`이면 [게임 서비스](../../backend/services/game.py)가 방 생성·참가, 핸드 사건과 복구 상태를 기록한다. 로그인한 사용자는 [마지막 게임 조회와 복귀 API](../../backend/api/game.py)로 기존 좌석을 찾는다. 로컬 설정은 기능을 켜도록 변경했으며 실행 중인 서버는 재시작 후 적용된다.
- **복구 상태**: [002_game_snapshots.sql](../../backend/migrations/002_game_snapshots.sql)의 `river_game_snapshots`에 비공개 카드·덱·칩·차례와 대화 등 현재 방 상태를 저장한다. 서버 내부에서만 읽고 이력 조회나 상대 플레이어에게 원문을 제공하지 않는다. 서버 시작 시 활성 방을 불러온다. `departedPlayers`에는 좌석이 반환된 사람의 계정별 칩 잔액을 저장해 같은 방 재참가 시 복원한다.
- **구현의 한계**: DB 기록 실패 또는 커밋 결과를 확인할 수 없는 방은 일시 중지한다. 서버를 다시 시작하면 마지막으로 DB에 확정된 상태에서 복구한다. 사용자 요청을 식별하는 별도의 중복 처리와 리포트 조회는 구현하지 않았다. B 모드 공유 칩도 구현하지 않았다.
- **검증**: 사람 계정 로그인과 AI 계정의 로그인 차단, 제공자·모델별 AI 식별, 같은 모델의 여러 좌석, 헤즈업·다인 포지션, 한국 시간 경계의 리포트, 같은 계정의 다른 기기 복귀, 방 코드 재사용, 다른 계정의 이력 차단, 폴드·올인·공동 승리·사이드 팟의 칩 합계와 행동 순서를 확인한다. SQL 마이그레이션 및 DB 제약의 실제 동작도 별도로 시험한다.
