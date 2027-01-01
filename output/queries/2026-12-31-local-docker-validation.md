# 로컬 Docker 구성 검증 기록

- **날짜**: 2026-12-31.
- **범위**: [Dockerfile](../../Dockerfile), [Compose 설정](../../compose.yaml), [실행 안내](../../README.md).
- **결과**: 현재 작업 환경에 `docker` 명령이 없어 이미지 빌드, Compose 설정 검증, 컨테이너 기동과 외부 MySQL 연결은 실행하지 못했다.
- **호스트 검증**: `npm run build` 성공, `node --test tests/*.test.js` 22개 통과. Python 전체 테스트는 브라우저 테스트 대기 중 수동 중단하여 완료 결과가 없다.
- **남은 확인**: Docker가 설치된 환경에서 이미지 빌드, 화면과 health, 테스트 DB를 이용한 가입·로그인·방 생성 및 outbox를 확인한다. 이력 사용 시 스키마와 재시작 복구도 별도로 확인한다.
