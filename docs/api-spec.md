# RIVER API 명세

상태: FastAPI API 명세. 화면 포지션 확인일 2026-12-30.

- **기본 경로**: `/api`; 개발 시 Vite가 같은 경로를 백엔드로 전달한다.
- **인증**: 가입 후 로그인하면 HttpOnly·SameSite=Lax 세션 쿠키를 발급한다. 세션은 7일간 유효하고 운영 모드에서 Secure가 적용된다. 로그아웃은 해당 세션을 무효화한다.
- **요청 보호**: 상태 변경 API에는 `X-River-Request: 1` 헤더가 필요하다. Origin 헤더가 있으면 요청 호스트와 일치해야 한다.
- **오류 공통**: 게임 API는 미로그인 시 401, 상태 변경 요청의 헤더·출처 오류 시 403을 반환한다. 유효하지 않은 방이나 다른 계정의 좌석은 404다.
- **게임 참가자**: 방 생성·참가 응답의 `id`와 `code`를 상태 조회 및 행동·채팅에 사용한다. 서버는 로그인 계정과 참가자 소유 관계를 확인한다.
- **데이터**: 계정과 세션은 MySQL에 저장한다. A 모드에서는 게임 이력과 방 복구 상태도 MySQL에 저장한다. MySQL 연결이나 저장소 설정 실패는 503을 반환한다.

| 메서드·경로 | 요청 | 성공 응답 | 오류 |
| --- | --- | --- | --- |
| GET `/api/health` | 없음 | 200 `{"status":"ok"}` | — |
| POST `/api/auth/register` | `email`, `password`, `nickname` | 200 가입 완료 | 400 입력 오류, 409 이메일 중복, 429 요청 제한 |
| POST `/api/auth/verify-email` | `email`, `password`, `code` | 200 이메일 확인 완료 | 400 유효하지 않거나 만료된 코드, 429 요청 제한 |
| POST `/api/auth/resend-verification` | `email` | 200 확인 안내 | 400 입력 오류, 429 요청 제한, 503 발송 실패 |
| POST `/api/auth/login` | `email`, `password` | 200 `{"user":{"id":"...","nickname":"..."}}` 및 세션 쿠키 | 401 인증 실패, 429 요청 제한 |
| GET `/api/auth/me` | 세션 쿠키 | 200 현재 사용자 | 401 비로그인 |
| POST `/api/auth/logout` | 세션 쿠키 | 200 `{"ok":true}` 및 쿠키 삭제 | 403 요청 출처 오류 |
| POST `/api/auth/password-reset/request` | `email` | 200 재설정 안내 | 400 입력 오류, 429 요청 제한, 503 발송 실패 |
| POST `/api/auth/password-reset/confirm` | `code`, `password` | 200 변경 완료. 해당 계정의 모든 세션 무효화 | 400 유효하지 않거나 만료된 코드·비밀번호 오류, 429 요청 제한 |
| POST `/api/create` | `{"name":"별명","ai":true,"showHandProbabilities":false}`. `name`은 호환용이며 계정 닉네임 사용. `showHandProbabilities`는 선택 불리언이며 기본값은 `false` | 200 `{"id":"...","code":"1234"}` | 401 비로그인, 400 방 생성 불가, 422 형식 오류 |
| POST `/api/join` | `{"name":"별명","code":"1234"}`. `name`은 호환용 | 200 `{"id":"...","code":"1234"}`. 기존 계정 참가자는 진행 중에도 자기 좌석 복구 | 401 비로그인, 400 방 없음·정원 초과·진행 중, 422 형식 오류 |
| POST `/api/games/join-invitation` | `{"gameId":"게임 고유 ID"}`와 로그인 세션 | 200 `{"id":"...","code":"1234"}` | 401 비로그인, 400 종료·없는 방·정원 초과, 422 게임 ID 형식 오류 |
| POST `/api/ai/invite` | `{"code":"1234","id":"호스트 세션 ID"}` | 200 `{"ok":true}` | 400 호스트가 아님·대기실 아님·AI 중복·정원 초과, 404 세션 없음, 422 형식 오류 |
| POST `/api/settings/auto-start` | `{"code":"1234","id":"호스트 세션 ID","enabled":false}` | 200 `{"ok":true,"autoStart":false}` | 400 호스트가 아님, 404 세션 없음, 422 형식 오류 |
| GET `/api/state` | 쿼리 `code`, `id` | 200 게임 상태와 초대용 `gameId`, 공개 패, 방별 `showHandProbabilities`, 참가자별 현재 핸드 `positionNames` 배열, `potPayments`, `foldEvents`, `lastAction`, `autoStart`, `turnVersion`, 서버 시각·차례 시각, `chat`, `aiThinking` | 404 세션 없음, 422 필수값 누락 |
| POST `/api/action` | `{"code":"1234","id":"...","action":"call","handNumber":1,"turnVersion":1}`. 레이즈는 `amount`로 라운드 총액 지정 | 200 `{"ok":true}` | 400 차례·행동·금액 오류, 전환 대기 또는 오래된 핸드·차례, 404 세션 없음, 422 형식 오류 |
| POST `/api/chat` | `{"code":"1234","id":"...","text":"안녕하세요"}` (최대 240자) | 200 `{"ok":true}` | 400 빈 메시지, 404 세션 없음, 422 형식 오류 |

- **딜링 시각**: 상태 응답의 `dealStartedAt`과 `dealEndsAt`은 서버 기준 유닉스 초 단위이며 해당 정보가 없는 이전 상태에서는 `null`이다. 브라우저는 `serverTime`을 기준으로 남은 연출을 재생한다. 첫 행동과 즉시 올인 시 공개는 딜링 종료를 기다린다.

- **공용 카드 딜링 시각**: `boardDealStartedAt`과 `boardDealEndsAt`은 가장 최근 공용 카드 공개 연출의 시작·종료를 나타내는 서버 기준 유닉스 초이며, 정보가 없으면 `null`이다. `burnedCardCount`로 버린 카드의 장수만 알리고 카드 내용은 상태 응답에 포함하지 않는다.

- **팟의 납입액**: `potPayments`는 현재 핸드의 블라인드와 행동별 실제 납입액 배열이며 합계는 `pot`과 같다. 과거 복구 상태에 핸드 사건이 없거나 불완전하면 팟 전체를 한 납입액으로 제공한다. 개별 칩의 실제 재고는 제공하지 않는다.
- **다이 사건**: `foldEvents`는 현재 핸드의 다이 사건별 번호 `id`, 요청자 기준 참가자 ID `playerId`, 발생 시각 `occurredAt`을 순서대로 담는다. 사건 번호는 현재 핸드에서만 고유하다. 개인 카드 내용은 포함하지 않으며 새 핸드에 초기화한다.
- **최근 행동**: `lastAction`에는 `playerId`, `name`, `action`, 행동 식별용 `eventId`, 이번 행동으로 추가한 칩 `chipsAdded`가 포함된다. 체크·폴드는 `chipsAdded`가 0이다. 상태를 다시 조회해도 같은 행동의 `eventId`는 유지된다.

- **행동 종류**: `start`, `fold`, `check`, `call`, `raise`, `allin`. 시작은 호스트만 가능하다.
- **게임 API 권한**: 모든 게임 API는 로그인해야 하며 기존 좌석 접근은 해당 계정의 참가자만 허용한다.
- **메일과 제한**: 개발 환경 기본 발송은 로컬 outbox이며 SMTP 설정 시 실제 이메일로 발송한다. 가입 시 이메일 소유를 확인하지 않는다. 재설정 코드는 15분 동안 유효하고 일회용이다. 이전 이메일 확인 API는 호환용으로 유지한다. 인증 요청 제한은 IP별 분당 15회로 단일 프로세스 메모리에만 적용된다.
- **비밀번호 길이**: 가입과 비밀번호 변경은 4~128자를 허용한다.
- **AI 실패**: 모델 지연·오류·유효하지 않은 행동 시 체크할 수 있으면 체크하고 그 외에는 폴드한다.
- **차례 시간**: 사람의 행동 시간은 제한하지 않는다. 딜링 및 행동 사이의 전환 대기는 유지하며 `turnVersion`을 보내면 이전 차례의 요청은 거절한다. `turnEndsAt`은 제한 시간이 없으므로 `null`이다.
- **자동 시작**: 기본으로 꺼져 있으며 결과 화면에서 호스트가 수동으로 시작할 수 있다. 호스트가 켜고 진행 가능한 플레이어가 2명 이상이면 6초 뒤 시작한다.
- **문서 확인**: 서버 실행 시 `/docs`, `/openapi.json`에서 자동 생성 명세를 확인한다. 현재 게임·채팅 응답의 상세 스키마와 오류 코드는 추가 정리가 필요하다.
