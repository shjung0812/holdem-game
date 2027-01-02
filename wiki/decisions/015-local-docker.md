# 015. 로컬 Docker 실행

- **요약**: React 빌드와 FastAPI를 단일 앱 이미지로 실행하고 외부 MySQL을 사용한다.
- **상태**: 단일 컨테이너 실행을 로컬과 서버에서 확인했다. 이후 배포 방향은 [017 결정](017-docker-manual-deployment.md)으로 변경했다.
- **기록일**: 2026-12-31.
- **확인일**: 2027-01-02.
- **근거**: [Dockerfile](../../Dockerfile), [Compose 설정](../../compose.yaml), [실행 안내](../../README.md), [기존 구성 전략](../../output/plans/2026-12-31-docker-strategy.md).

## 맥락과 결정

- **범위**: 사용자는 기존 Ubuntu의 `river.service`와 GitHub Actions 자동 배포를 유지하면서 로컬에서 컨테이너 실행을 확인하고자 한다.
- **이미지**: 화면 빌드 결과를 FastAPI가 제공하므로 하나의 앱 이미지와 단일 프로세스 컨테이너를 사용한다. 두 컨테이너를 비교하려던 기존 로컬 설정은 제거했다.
- **설정과 저장**: 외부 MySQL 연결 정보는 실행 시 전달하고 개발용 outbox는 별도 볼륨에 둔다. 실제 연결과 인증 흐름은 대상 DB에서 확인해야 한다.
- **배포 경계 변경**: 초기 로컬 검증 이후 서버도 Docker로 실행하며 수동 배포를 구성한다. [017 결정](017-docker-manual-deployment.md).
