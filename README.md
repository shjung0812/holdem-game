# RIVER Hold'em

React와 FastAPI로 만든 홀덤 게임입니다. 사람끼리 방 코드로 참가하거나 Upstage AI 한 명과 대전할 수 있습니다.

## 실행

Node.js, `uv`와 사용할 MySQL 데이터베이스가 필요합니다. 최초 실행 전 `npm install`과 `uv sync`로 의존성을 설치하고, 프로젝트 루트의 `.env`에 `UPSTAGE_API_KEY`와 아래 MySQL 연결 정보를 설정합니다. `.env.example`은 형식 참고용입니다. 키와 비밀번호는 채팅이나 저장소에 올리지 마세요.

```dotenv
MYSQL_HOST=서버주소
MYSQL_PORT=3306
MYSQL_DATABASE=미리_생성한_데이터베이스명
MYSQL_USER=접속_계정
MYSQL_PASSWORD=접속_비밀번호
MYSQL_SSL_CA=
```

`MYSQL_SSL_CA`는 서버 인증서를 검증해야 하는 경우 CA 인증서 파일의 경로를 지정합니다. 애플리케이션은 데이터베이스 자체를 생성하지 않습니다. 해당 데이터베이스의 계정에 테이블 생성과 `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `REFERENCES` 권한이 필요합니다. 첫 계정 저장소 사용 시 `river_auth_` 접두사의 테이블을 생성합니다.

```sh
npm install
uv sync
npm run dev
```

PC에서는 `http://localhost:5173`, 같은 Wi-Fi의 휴대폰에서는 `http://<컴퓨터 IP>:5173`으로 접속합니다. `npm start`는 화면을 빌드한 뒤 앱과 API를 3000번 포트에서 실행합니다. FastAPI 자동 문서는 서버의 `/docs`에서 확인할 수 있습니다.

친구 초대 링크와 QR은 초대하는 사람이 브라우저에서 접속한 주소를 사용합니다. 다른 기기에 공유하려면 해당 기기에서도 접근할 수 있는 주소로 접속하세요. HTTP에서는 로그인 정보가 암호화되지 않으므로 외부 공개 시 HTTPS를 구성하세요.

## 로그인과 비밀번호 재설정

이메일·비밀번호·닉네임으로 가입한 뒤 바로 로그인합니다. 이메일이 이미 등록되어 있으면 가입할 수 없습니다. 가입 시 이메일 소유 여부는 확인하지 않으며, 비밀번호는 4~128자입니다. 이전에 확인을 마치지 못한 계정도 기존 비밀번호로 로그인할 수 있습니다.

비밀번호 재설정 시 기본 개발 설정은 이메일을 외부로 보내지 않고 `.local-data/outbox/`에 개별 파일로 코드를 기록합니다. 최신 파일을 열어 본인의 재설정 코드를 복사해 입력하세요. 이 방식은 로컬 테스트용이며 실제 이메일 소유를 확인하지 않습니다. 이 디렉터리와 기존 SQLite 파일은 Git에 포함되지 않습니다. 코드가 담긴 파일은 다른 사람과 공유하지 말고 필요 없어진 파일은 삭제하세요.

기존 `.local-data/auth.sqlite3` 계정은 자동으로 옮기거나 삭제하지 않습니다. 기존 계정을 옮기려면 MySQL 설정 후 먼저 `uv run python -m backend.tools.migrate_sqlite_accounts`로 대상 수와 충돌을 확인하고, 문제가 없으면 `uv run python -m backend.tools.migrate_sqlite_accounts --apply`를 실행하세요. 충돌이 있으면 아무 계정도 복사하지 않습니다. 비밀번호 해시와 사용자 ID는 유지하고, 기존 로그인 세션과 미사용 이메일 코드는 이전하지 않아 다시 로그인하거나 확인 코드를 재발급받아야 합니다.

실제 이메일 발송은 `.env`에 `RIVER_MAIL_MODE=smtp`, `RIVER_SMTP_HOST`, `RIVER_SMTP_PORT`, `RIVER_SMTP_FROM`과 필요 시 `RIVER_SMTP_USER`, `RIVER_SMTP_PASSWORD`를 설정합니다. SMTP는 STARTTLS를 사용합니다. 운영 시 `RIVER_APP_ENV=production`과 HTTPS가 필요하며, 개발용 outbox는 운영 모드에서 사용할 수 없습니다. 프로세스 단위 요청 제한과 현재 방의 메모리 저장은 단일 프로세스 개발 환경 기준입니다.

## 구조와 문서

- `src/`: React 화면과 API 호출
- `backend/api/`: HTTP API
- `backend/services/`: 계정·게임 흐름과 AI 호출 조정
- `backend/domain/`: 카드·베팅·쇼다운 규칙
- `backend/agents/`: Upstage 모델 호출
- `backend/infra/`: MySQL 계정 저장소, 이메일 발송과 메모리 방 저장소
- `wiki/index.md`: 현재 구조와 설계 기록
- `docs/api-spec.md`: API 명세

`RIVER_HISTORY_ENABLED=1`이면 A 모드의 이력과 현재 방의 복구 상태를 MySQL에 저장합니다. 서버 시작 시 저장된 활성 방을 복구합니다. 마이그레이션은 `backend/migrations/`에 있으며 기존 DB에는 순서대로 한 번 적용해야 합니다. DB 저장 실패 시 해당 방을 일시 중지하며 서버 재시작 시 마지막으로 확정된 상태로 복구합니다. B 모드와 리포트 조회는 구현 전입니다.

`server/`는 이전 Node.js 구현이며 기본 실행 경로는 `backend/`입니다.

## 배포

GitHub Actions의 `Build image and deploy manually`는 `main`에 push하면 `linux/amd64` 이미지를 빌드하고 이미지의 화면 빌드 결과로 테스트한 뒤, 성공한 이미지를 커밋 SHA 태그로 GHCR에 올립니다. 서버는 자동으로 변경하지 않습니다. GitHub Actions에서 이 워크플로를 `main`으로 수동 실행하면 실행 시점의 `main` 커밋에 해당하는 기존 이미지를 서버에서 내려받아 배포합니다. 이미지를 다시 빌드하거나 테스트하지 않습니다. 이 설정은 실제 GitHub Actions와 서버에서 아직 검증하지 않았습니다. [설계 결정](wiki/decisions/017-docker-manual-deployment.md).

서버 준비:

1. GHCR의 `holdem-game` 패키지 설정에서 **Manage Actions access**에 이 저장소를 추가하고 패키지 쓰기 권한을 부여합니다. 기존에 수동으로 만든 패키지는 저장소와 자동 연결되지 않을 수 있습니다.
2. 기존 Actions secrets `DEPLOY_HOST`, `DEPLOY_PORT`(기본 22), `DEPLOY_USER`, `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS`를 설정합니다. 서버 SSH 계정은 `/home/morgan/web/holdem-game`에 접근하고 `sudo -n docker`를 실행할 수 있어야 합니다. Docker 권한은 서버 관리 권한에 해당하므로 계정 접근을 제한합니다.
3. 서버의 `/home/morgan/web/holdem-game/.env`, 기존 Compose 앱 컨테이너, Docker Compose와 Python 3를 준비합니다. 서버에서 `sudo docker login ghcr.io -u shjung0812`로 `read:packages` 권한의 토큰을 사용해 로그인합니다. 토큰은 저장소에 넣지 않습니다.
4. `main` push의 이미지 생성 워크플로가 성공했는지 확인한 뒤 GitHub Actions에서 `Build image and deploy manually` → `Run workflow` → `main`을 선택합니다. 수동 실행은 시작 시점의 `main` 커밋 이미지를 사용합니다. 이미지가 없거나 다운로드할 수 없으면 기존 컨테이너를 유지하고 실패합니다.

서버에서 이미지를 받는 데 실패하면 기존 컨테이너를 유지합니다. 교체 또는 `/api/health` 확인에 실패하면 이전 이미지로 복원을 시도하고 워크플로는 실패로 표시합니다. 복원도 실패할 수 있으므로 서버 로그를 확인해야 합니다. 응답 확인은 DB와 로그인·게임 기능을 보장하지 않습니다. 컨테이너 교체는 진행 중인 게임에 영향을 줄 수 있으며 DB 마이그레이션은 자동 실행하지 않습니다. 서버 소스 파일은 배포 시 갱신하지 않습니다. 서버 재부팅 시 자동 시작은 별도 설정이 필요합니다.

## 로컬 Docker 실행

Docker Engine과 Compose가 필요합니다. React 빌드와 FastAPI를 담은 이미지로 앱 컨테이너 하나를 실행하며 MySQL은 외부 서버를 사용합니다.

1. `cp .env.example .env`로 설정 파일을 만들고 접속 정보를 입력합니다. `.env`는 Git과 이미지에 포함되지 않습니다. 쓰기 작업이 운영 데이터에 영향을 줄 수 있으므로 별도 테스트 데이터베이스와 계정을 사용하세요. 컨테이너 안의 `localhost`는 호스트가 아니라 컨테이너 자신입니다. MySQL 서버에서 컨테이너의 연결을 허용해야 합니다.
2. `docker compose up --build`로 실행하고 `http://localhost:5000`과 `/api/health`를 확인합니다. 종료는 `docker compose down`입니다. health 응답은 DB 연결을 보장하지 않으므로 가입·로그인과 방 생성도 확인하세요.
3. 개발용 비밀번호 재설정 코드는 Docker의 `outbox` 볼륨에 저장합니다. `docker compose exec app ls -l /app/.local-data/outbox`로 파일을 확인하고 `docker compose exec app cat /app/.local-data/outbox/<파일명>`으로 읽을 수 있습니다. 코드 파일에는 민감한 정보가 있으므로 보호하세요. `docker compose down -v`는 이 볼륨을 삭제합니다.

기본 포트는 로컬 컴퓨터에만 공개됩니다. 휴대폰으로 확인하려면 `compose.yaml`의 포트 바인딩을 바꾸고 휴대폰에서 접근 가능한 주소로 접속하며 네트워크 접근을 제한하세요. MySQL CA가 필요한 경우 인증서 파일을 별도로 읽기 전용 마운트하고 `MYSQL_SSL_CA`에 컨테이너 내 경로를 지정합니다. `RIVER_HISTORY_ENABLED=1`을 사용하려면 기존 안내에 따라 스키마를 먼저 준비하세요. 이력 저장을 끄면 컨테이너 재시작 시 메모리의 방이 사라집니다. 앱은 단일 프로세스로 실행합니다.

## Nginx 로컬 확인

기존 서버의 서비스와 별도로 Nginx 컨테이너를 로컬에서 시험하는 설정입니다. 아래 명령은 `app`과 Nginx를 실행합니다. `.env`에는 테스트 DB 설정을 사용하세요.

```sh
docker compose -f compose.yaml -f compose.nginx.yaml up --build nginx
```

브라우저에서 `http://localhost:8080`을 엽니다. 요청은 Nginx를 거쳐 `app`으로 전달됩니다. `/api/health`와 가입·로그인 등도 확인하세요. `Ctrl+C`로 멈추고 컨테이너를 제거하려면 같은 파일 옵션으로 `docker compose -f compose.yaml -f compose.nginx.yaml down`을 실행합니다. 앱의 5000번 포트와 Nginx의 8080번 포트는 로컬에서만 접근할 수 있습니다.

이 설정은 HTTP 로컬 검증용이며 운영 배포 설정이 아닙니다. 실제 서버에는 기존 서비스의 포트와 접속 경로, HTTPS 인증서와 프록시 헤더, 인증 요청 제한의 클라이언트 IP 처리를 확인한 뒤 별도 구성이 필요합니다. Nginx를 거치면 현재 앱의 요청 제한은 프록시 주소를 기준으로 적용될 수 있습니다.
