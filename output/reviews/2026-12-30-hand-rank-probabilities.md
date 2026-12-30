# 방별 족보 확률 기능 검증

- **확인일**: 2026-12-30.
- **범위**: 방 생성 시 기본 꺼짐 설정, 초대 참가자에게 설정 전달, 족보 패널과 최종 족보 분포, 기존 방과 저장된 방의 호환성.
- **근거**: [족보 패널](../../src/components/HandGuide.jsx), [계산기](../../src/handProbabilities.js), [API와 게임 상태](../../backend/api/game.py), [계산 테스트](../../tests/hand-probabilities.test.js), [화면 테스트](../../tests/test_invitation_page_browser.py).
- **Python 전체**: `uv run python -m unittest discover -s tests` 74개 실행, 12개 건너뜀, 나머지 통과. MySQL 마이그레이션용 격리 서버와 별도 선택 테스트 등 환경 조건이 없으면 해당 검사를 건너뛴다.
- **JavaScript**: `node --test tests/*.test.js` 12개 통과. 서버 족보 계산과 무작위 7장 조합 10,000개를 비교해 분류 불일치 0건을 확인했다.
- **MySQL 복구**: `RIVER_MYSQL_ROLLBACK_TEST=1 uv run python -m unittest tests.test_mode_a_mysql_rollback` 통과. 설정값과 이탈 잔액을 스냅샷에서 복구하고 테스트 트랜잭션을 롤백했다.
- **브라우저**: 빌드된 화면의 데스크톱·모바일 크기에서 옵션 켜짐·꺼짐, 목록과 확률 열 표시, 행동 중 공용 카드가 바뀐 뒤 갱신, 닫기를 검사했다. API는 대체 응답을 사용한다.
- **계산의 한계**: 공용 카드 공개 전은 30,000개 표본을 이용한 추정이며, 플롭 이후는 남은 공용 카드 조합을 전부 센다. 상대의 숨겨진 카드와 실제 덱 순서는 사용하지 않는다.
- **환경의 한계**: 실제 삼성 인터넷과 운영 서버 배포는 확인하지 않았다.
