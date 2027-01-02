# 전체 구조

- **요약**: React 클라이언트가 HTTP API로 서버에 요청하고, 서버가 MySQL 계정과 메모리 게임 상태를 관리한다.
- **상태**: 현재 구현.
- **확인일**: 2027-01-02. 컨테이너 구성은 현재 Compose 설정과 사용자 확인을 반영했다. 나머지는 2027-01-01에 확인했다.

- **화면 요청**: React UI가 FastAPI에 방 생성, 참가, 상태 조회, 행동과 채팅을 요청한다.
- **API 계층**: [game.py](../../backend/api/game.py)가 HTTP 요청을 받는다.
- **인증 계층**: [인증 API](../../backend/api/auth.py), [인증 서비스](../../backend/services/auth.py), [계정 저장소](../../backend/infra/auth_repository.py)와 [메일 발송](../../backend/infra/mail.py)이 가입·인증·로그인 세션을 담당한다.
- **게임 규칙**: [game.py](../../backend/domain/game.py)와 [cards.py](../../backend/domain/cards.py)가 카드, 베팅, 차례와 정산을 관리한다.
- **AI 조정**: [서비스](../../backend/services/game.py)가 AI 차례와 채팅을 예약하고 [Upstage 어댑터](../../backend/agents/upstage.py)가 모델을 호출한다.
- **저장과 타이머**: [rooms.py](../../backend/infra/rooms.py)가 메모리 상태와 작업을 보관하고 서비스가 타이머를 조정한다.
- **실행 경로**: [package.json](../../package.json)의 기본 실행 명령은 FastAPI의 [main.py](../../backend/main.py)를 사용한다. [server](../../server/)는 이전 Node.js 구현이다.
- **컨테이너 경로**: [Dockerfile](../../Dockerfile)과 [Compose 설정](../../compose.yaml)은 앱 컨테이너 하나를 실행하고 외부 MySQL에 연결한다. 사용자는 서버에서 컨테이너 실행이 정상이라고 확인했다. [실행 안내](../../README.md).
- **로컬 프록시 경로**: [Nginx Compose 설정](../../compose.nginx.yaml)은 로컬 Nginx를 앱 앞에 두며 서버 적용 및 실행 검증은 별도다. [016 결정](../decisions/016-nginx-container.md).
- **배포 경로**: [GitHub Actions 설정](../../.github/workflows/manual-deploy.yml)은 `main`에 push하거나 수동 실행하면 빌드·테스트 후 SSH로 [서버 배포 스크립트](../../scripts/deploy-server.sh)를 실행한다. 서버는 코드를 갱신하고 화면을 빌드한 뒤 `river.service`를 재시작한다. 자동 실행 경로의 실제 검증은 별도다.
- **동기화와 저장**: 클라이언트는 주기적으로 상태를 조회한다. 계정과 로그인 세션은 MySQL에 저장하며 방은 서버 메모리에서 실행한다. 이력 저장이 활성화되면 A 모드의 복구 상태도 저장해 서버 시작 시 불러온다. [이력 저장 구조](game-history.md).
- **API 명세**: [API 명세](../../docs/api-spec.md)와 FastAPI의 `/docs`를 참고한다.
