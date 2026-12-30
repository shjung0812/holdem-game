# A 모드 이탈·복귀 구현 검증

- **확인일**: 2026-12-30.
- **범위**: 자발적 이탈과 마지막 인증 요청 이후 30초 경과에 따른 이탈, 호스트 승계, 방별 칩 보존과 재참가, 사람 전원 이탈 시 종료.
- **근거**: `backend/services/game.py`, `backend/main.py`, `src/hooks/useGame.js`, `tests/test_mode_a_departure.py`, `tests/test_room_lifecycle.py`, `tests/test_mode_a_mysql_rollback.py`, `tests/test_invitation_page_browser.py`.
- **서비스·브라우저 회귀**: `uv run python -m unittest discover -s tests` 70개 실행, 12개 건너뜀, 나머지 통과. 빌드된 화면의 복귀 브라우저 시나리오를 포함한다. 이후 추가한 동시 연결 끊김 사례를 포함해 `tests.test_mode_a_departure` 8개를 다시 실행해 모두 통과했다.
- **MySQL 복구**: `RIVER_MYSQL_ROLLBACK_TEST=1 uv run python -m unittest tests.test_mode_a_mysql_rollback` 통과. 설정된 MySQL에서 합성 계정과 게임을 한 트랜잭션으로 생성해 이탈자의 좌석 반환, 스냅샷 복구와 보존된 735칩으로 재참가를 확인하고 롤백했다.
- **프런트엔드**: `npm run build` 성공, `node --test tests/*.test.js` 9개 통과.
- **검증 한계**: 격리 MySQL 서버의 마이그레이션 및 인증 HTTP 테스트 등 환경 조건이 없는 12개는 건너뛰었다. 실제 휴대전화의 백그라운드 네트워크 제한 및 운영 서버 배포는 확인하지 않았다.
