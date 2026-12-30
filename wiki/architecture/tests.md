# 현재 테스트 구성

- **요약**: 현재 테스트가 확인하는 동작과 실행 방법, 외부 환경이 필요한 범위를 안내한다.
- **상태**: 기존 테스트 코드의 구성과 범위. 테스트의 존재가 해당 기능 전체의 정확성을 보장하지는 않는다.
- **확인일**: 2026-12-30.
- **근거**: [테스트 코드](../../tests/), [Python 설정](../../pyproject.toml), [JavaScript 설정](../../package.json).

## 범위와 구성

- **분류**: `tests/`에는 개별 함수·도메인 동작을 확인하는 유닛 테스트와 서비스 흐름, HTTP 및 데이터베이스를 포함하는 통합 테스트가 함께 있다. 아래 범위는 각 파일의 대표 사례다.
- **게임 규칙과 핸드 사건**: [베팅 엔진](../../tests/test_betting_preset_engine.py)은 레이즈 목표액과 짧은 올인 레이즈를, [핸드 사건](../../tests/test_hand_events.py)은 블라인드·행동·공개·정산 사건의 순서와 일부 반환액, 포지션을 확인한다. 족보와 사이드 팟을 포함한 모든 정산 사례를 검증한 것은 아니다. [게임 상태와 베팅](game-engine.md), [쇼다운](../features/showdown.md).
- **방과 차례**: [방 운영](../../tests/test_room_lifecycle.py)은 호스트 승계, 방 종료, 정원과 연결 끊김 처리를 확인한다. [초대 참가](../../tests/test_room_invitation.py)는 게임 단계별 중간 참가와 정산, 좌석 경쟁과 참가 제한을 확인한다. [중간 참가 HTTP](../../tests/test_midgame_join_http.py)는 격리 서버에 HTTP 요청을 보내 입장부터 다음 핸드까지 확인한다. 이 테스트는 인증을 대체하고 이력 저장을 끈다. [사람의 차례](../../tests/test_unlimited_turn.py)는 시간이 지난 뒤에도 행동할 수 있는지 확인한다.
- **AI 행동과 대화**: [베팅 판단](../../tests/test_betting_decision.py)은 AI 입력의 비공개 정보 제외와 응답·대체 행동을 확인한다. [AI 차례 시간](../../tests/test_ai_turn_timing.py)과 [대화 간격](../../tests/test_chat_rhythm.py)은 시간과 대화 예약 사례를 확인한다.
- **인증과 저장소 설정**: [인증 흐름](../../tests/test_auth_workflows.py)은 메모리 저장소를 사용해 가입·로그인·재설정 사례를 확인한다. [MySQL 설정](../../tests/test_mysql_config.py)은 연결 설정과 트랜잭션 처리 등을 대체 객체로 확인하고 임시 SQLite 파일로 이전 읽기 동작도 검사한다.
- **프런트엔드 계산**: [빠른 베팅](../../tests/betting-presets.test.js)은 버튼별 금액과 허용 여부를, [초대 URL](../../tests/invitation-url.test.js)은 주소 생성과 잘못된 설정의 거절을 확인한다. 두 파일은 화면 렌더링이 아닌 JavaScript 함수 테스트다.
- **테이블 입력**: [브라우저 입력 테스트](../../tests/test_table_hit_targets.py)는 Chrome 또는 Chromium에서 테이블 그림자가 콜 버튼의 포인터 입력을 가로채지 않는지 확인한다. 실행 파일이 없으면 건너뛴다.
- **초대와 복귀 확인 화면**: [브라우저 테스트](../../tests/test_invitation_page_browser.py)는 빌드된 화면에서 초대 참가·거절·오류와 이전 게임 복귀·나중에·오류 흐름을 확인한다. 복귀 대상을 조회하는 동안 방 선택 화면이 표시되지 않는지도 확인한다. API는 대체 응답을 사용한다. Chrome 또는 Chromium과 `npm run build` 결과가 없으면 건너뛴다.
- **MySQL 통합**: [인증 HTTP](../../tests/test_auth_http.py)는 서버와 MySQL을 사용해 인증 및 게임 접근 흐름을 확인한다. [이력 마이그레이션](../../tests/test_game_history_migration.py)은 격리된 MySQL 서버에서 스키마와 이력 저장·복구 사례를 확인한다.

## 실행 방법과 조건

- **준비**: 프로젝트 루트에서 [실행 안내](../../README.md)에 따라 `uv sync`로 Python 의존성을 설치하고 Node.js를 준비한다.
- **Python**: `uv run python -m unittest discover -s tests`로 Python 테스트를 실행한다. `MYSQL_TEST_DATABASE`가 없으면 인증 HTTP 테스트를, `MYSQL_SCHEMA_TEST_SOCKET`이 없으면 이력 마이그레이션 테스트를 건너뛴다.
- **MySQL 사용 조건**: 인증 HTTP 테스트는 `MYSQL_TEST_DATABASE`와 MySQL 연결 설정이 필요하며 해당 DB에 테스트 계정을 생성하고 정리한다. 이력 마이그레이션 테스트는 `MYSQL_SCHEMA_TEST_SOCKET`으로 접속한 서버에서 root로 임시 데이터베이스를 생성하고 삭제한다. 두 테스트에는 격리된 테스트 환경을 사용한다. 상세 설정과 동작은 각 테스트 파일을 확인한다.
- **JavaScript**: `node --test tests/*.test.js`로 Node.js 내장 테스트를 실행한다. 현재 `package.json`에는 테스트 스크립트가 없다.
- **결과 해석**: 건너뛴 테스트는 통과한 검증에 포함하지 않는다. 테스트별 현재 실행 결과는 실행 환경과 시점에 따라 달라진다.
