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

친구 초대 링크와 QR의 주소는 `.env`의 `VITE_PUBLIC_APP_ORIGIN`으로 지정합니다. 현재는 같은 네트워크의 휴대폰에서 접근할 수 있도록 `http://컴퓨터의내부IP:5173`을 사용합니다. 내부 IP가 바뀌거나 `npm start`로 실행해 포트가 바뀌면 설정도 변경합니다. 도메인을 등록한 뒤에는 `https://게임도메인`으로 바꿀 수 있습니다. 비워 두면 현재 브라우저의 주소를 사용합니다. 주소를 바꾼 후 Vite 개발 서버는 재시작하고, 배포 빌드는 다시 만들어야 합니다. HTTP에서는 로그인 정보가 암호화되지 않으므로 외부 공개 시 HTTPS를 구성하세요.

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

GitHub Actions의 `Deployment`는 `main`에 push하거나 수동으로 실행할 때 빌드와 테스트를 수행합니다. 성공하면 SSH로 Ubuntu 서버의 코드를 갱신하고 화면을 빌드한 뒤 `river.service`를 재시작합니다. 문서만 변경해도 배포가 실행되며, 재시작은 진행 중인 게임에 영향을 줄 수 있습니다. 서버 코드 갱신 이후의 실패는 자동 롤백하지 않습니다. 설정과 확인 범위는 [배포 계획](output/plans/2026-12-31-manual-deployment-plan.md)을 참고하세요.
