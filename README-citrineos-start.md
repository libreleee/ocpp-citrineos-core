# CitrineOS 서버 기동 가이드

이 문서는 CitrineOS 서버를 빠르게 기동하는 방법을 설명합니다.

## 사전 요구사항

- Rocky Linux 9 (또는 호환되는 Linux 배포판)
- Docker 및 Docker Compose 설치
- Node.js 18+ 및 npm 설치
- Git 설치

## 설치 및 기동 절차

### 1. 소스 코드 클론

```bash
git clone https://github.com/citrineos/citrineos-core.git
cd citrineos-core
```

### 2. 의존성 설치 및 빌드

```bash
npm ci
npm run install-all || true
npm run build
```

### 3. CitrineOS 서버 실행

```bash
cd Server
docker compose up -d --build
```

### 3.1 (선택사항) Directus 관리자 UI 실행

```bash
# Directus 데이터 관리 UI 실행 (포트 8055)
cd Server
docker compose -f docker-compose-directus.yml up -d --build

# 접속: http://localhost:8055
# 기본 자격증명:
#   - 이메일: admin@citrineos.com
#   - 비밀번호: CitrineOS!
```

### 4. 상태 확인

```bash
# 컨테이너 상태 확인
docker compose ps

# 로그 확인
docker compose logs -f citrine

# MinIO 헬스체크
curl -fsS http://localhost:9000/minio/health/ready

# WebSocket 포트 확인
ss -tlnp | grep -E "8081|8082|8092"
```

## OCPP 연결 정보

서버가 정상 기동되면 다음 포트로 OCPP 클라이언트를 연결할 수 있습니다. `<HOST_IP>`는 서버의 IP 주소(예: `localhost` 또는 `192.168.1.100`)로 교체하세요.

### OCPP 2.0.1

#### Profile 0: 비-TLS (보안 없음)

- **포트**: 8081
- **프로토콜**: `ws://` (평문 WebSocket)
- **인증**: 없음
- **URL 형식**: `ws://<HOST_IP>:8081/<STATION_ID>`
- **예시**: `ws://localhost:8081/CP_201`
- **사용 사례**: 개발/테스트 환경, 신뢰할 수 있는 네트워크
- **테스트**: ✅ 성공

#### Profile 1: 평문 기본 인증 (TLS 없음)

- **포트**: 8082
- **프로토콜**: `ws://` (평문 WebSocket)
- **인증**: Basic Auth (username:password)
- **URL 형식**: `ws://<HOST_IP>:8082/<STATION_ID>`
- **예시**: `ws://localhost:8082/CP_201`
- **자격증명**:
  - **Username**: 충전소 ID (예: `CP_201`)
  - **Password**: SecurityCtrlr.BasicAuthPassword (데이터베이스 설정)
- **사용 사례**: 기본 인증만 필요한 환경
- **테스트**: ✅ 성공

#### Profile 2: TLS + 기본 인증

- **포트**: 8443
- **프로토콜**: `wss://` (TLS 암호화 WebSocket)
- **인증**: Basic Auth + TLS
- **URL 형식**: `wss://<HOST_IP>:8443/<STATION_ID>`
- **예시**: `wss://localhost:8443/CP_201`
- **자격증명**:
  - **Username**: 충전소 ID (예: `CP_201`)
  - **Password**: SecurityCtrlr.BasicAuthPassword (데이터베이스 설정)
- **사용 사례**: 일반적인 프로덕션 환경 (권장)
- **테스트**: ✅ 성공

#### Profile 3: mTLS (양방향 인증)

- **포트**: 8444
- **프로토콜**: `wss://` (mTLS 암호화 WebSocket)
- **인증**: 클라이언트 + 서버 인증서
- **URL 형식**: `wss://<HOST_IP>:8444/<STATION_ID>`
- **예시**: `wss://localhost:8444/CP_201`
- **필수 조건**:
  - 클라이언트 인증서 (CSMS에서 서명함)
  - 클라이언트 개인키
  - CA 인증서 체인
- **사용 사례**: 고보안 프로덕션 환경
- **테스트**: ⏳ 클라이언트 인증서 필요

### OCPP 1.6

#### 비-TLS (보안 없음)

- **포트**: 8092
- **프로토콜**: `ws://` (평문 WebSocket)
- **인증**: 없음
- **URL 형식**: `ws://<HOST_IP>:8092/<STATION_ID>`
- **예시**: `ws://localhost:8092/CP_101`
- **사용 사례**: 레거시 충전소 지원, 개발/테스트
- **테스트**: ⏳ 레거시 프로토콜

_참고: OCPP 1.6의 TLS 버전(Profile 2, 3)은 현재 구성에서 지원되지 않습니다._

## 클라이언트 연결 테스트

제공된 테스트 스크립트를 사용하여 각 포트의 연결을 확인할 수 있습니다:

**테스트 스크립트 위치**: `/home/i/work/csms/citrineos-core/test-ocpp-client.js`

```bash
# Profile 0: 비-TLS (8081)
node test-ocpp-client.js CP_201 8081

# Profile 1: 평문 Basic Auth (8082)
node test-ocpp-client.js CP_201 8082

# Profile 2: TLS + Basic Auth (8443)
node test-ocpp-client.js CP_201 8443

# Profile 3: mTLS (8444) - 클라이언트 인증서 필요
# node test-ocpp-client.js CP_201 8444
```

### 기본 인증 설정 (Profile 1, 2)

클라이언트가 Profile 1(포트 8082) 또는 Profile 2(포트 8443)로 연결하려면 Basic Auth 자격증명이 필요합니다:

**데이터베이스에서 BasicAuthPassword 설정:**

```bash
# PostgreSQL 접속
docker exec -it server-ocpp-db-1 psql -U citrine -d citrine

# 해당 충전소의 BasicAuthPassword 확인
SELECT "stationId", value FROM "VariableAttributes"
WHERE "stationId" = 'CP_201' AND "variableId" = 6;

# 새로운 충전소에 대해 BasicAuthPassword 설정 (필요시)
# 1. SecurityCtrlr 컴포넌트와 BasicAuthPassword 변수 확인
SELECT id FROM "Components" WHERE name = 'SecurityCtrlr';
SELECT id FROM "Variables" WHERE name = 'BasicAuthPassword';

# 2. VariableAttributes에 추가 (ID는 위의 쿼리 결과 사용)
INSERT INTO "VariableAttributes" (
  "stationId", type, "dataType", value,
  "variableId", "componentId", "createdAt", "updatedAt", "tenantId"
) VALUES (
  'CP_NEW', 'Actual', 'string',
  'PBKDF2:1000:64:sha512:dacc3dfb4bf7745af8a72ae78e0eb2b3:ce687e6c418130d9a31b28239802ecbc5a3615fa1e1dec6308bfca4b6f2720c27f855a0c64873b1bf9e4d021c2227bc0b8a0b256d4c650a8f683c6f6c678fb5d',
  6, 3, NOW(), NOW(), 1
);
```

## 추가 포트

- **HTTP API**: `http://localhost:8080` (REST API 엔드포인트)
- **Directus UI**: `http://localhost:8055` (관리자 대시보드, 기본 자격증명 참고)
- **MinIO S3**: `localhost:9000` (파일 스토리지)
- **RabbitMQ**: `localhost:5672` (메시지 브로커, 관리: `localhost:15672`)
- **PostgreSQL**: `localhost:5432` (데이터베이스)

## 문제 해결

### WebSocket 연결 실패

**"HTTP 401 Unauthorized" 오류**

- Profile 1, 2 연결 시 충전소의 BasicAuthPassword가 설정되지 않음
- 데이터베이스에서 충전소의 `SecurityCtrlr.BasicAuthPassword`를 설정했는지 확인하세요
- Username은 충전소 ID, Password는 설정된 BasicAuthPassword 값입니다

```bash
# 충전소의 BasicAuthPassword 확인
docker exec -it server-ocpp-db-1 psql -U citrine -d citrine << EOF
SELECT "stationId", value FROM "VariableAttributes"
WHERE "stationId" = 'CS_CITRINE_1' AND "variableId" = 6;
EOF

# 미설정 시 추가
docker exec -it server-ocpp-db-1 psql -U citrine -d citrine << EOF
INSERT INTO "VariableAttributes" (
  "stationId", type, "dataType", value,
  "variableId", "componentId", "createdAt", "updatedAt", "tenantId"
) VALUES (
  'CS_CITRINE_1', 'Actual', 'string',
  'PBKDF2:1000:64:sha512:dacc3dfb4bf7745af8a72ae78e0eb2b3:ce687e6c418130d9a31b28239802ecbc5a3615fa1e1dec6308bfca4b6f2720c27f855a0c64873b1bf9e4d021c2227bc0b8a0b256d4c650a8f683c6f6c678fb5d',
  6, 3, NOW(), NOW(), 1
);
EOF
```

**"SSL Record Layer Failure" 또는 "socket hang up" 오류**

- Profile 1 (포트 8082): `ws://` (평문)을 사용하세요, `wss://`이 아닙니다
- Profile 2 (포트 8443): `wss://` (TLS)을 사용하세요
- 올바른 프로토콜을 사용했는지 확인하세요

**"Unknown charging station" 오류**

- 충전소 ID가 데이터베이스에 등록되었는지 확인하세요
- `SELECT id FROM "ChargingStations" WHERE id = 'CP_201';`
- 등록되지 않았으면 Directus UI 또는 방법 2, 3을 참고하세요

### 일반 문제

- 컨테이너가 시작되지 않으면: `docker compose logs citrine`로 로그 확인
- 포트 충돌 시: `docker compose down` 후 재시작
- SELinux 문제 시: `setenforce 0` (임시 해제)
- 데이터베이스 연결 실패: PostgreSQL 컨테이너 상태 확인

## 중지 방법

```bash
cd Server
docker compose down
```

---

_이 가이드는 기본적인 기동 절차를 다룹니다. 자세한 설정은 프로젝트 README를 참고하세요._

---

## 충전소 등록 방법

충전소 ID를 등록하는 방법은 다음과 같습니다. 등록하지 않으면 OCPP 연결 시 "Unknown charging station" 오류가 발생할 수 있습니다.

### 방법 1: Directus UI를 통한 등록 (권장)

1. Directus 서버가 실행 중인지 확인하세요 (포트 8055).
   ```bash
   docker compose -f docker-compose-directus.yml ps | grep directus
   ```
2. 브라우저에서 `http://<HOST_IP>:8055`로 접속하세요 (예: `http://192.168.123.222:8055`).
3. 관리자 계정으로 로그인하세요:
   - 이메일: `admin@citrineos.com`
   - 비밀번호: `CitrineOS!`
4. 좌측 메뉴에서 'Charging Stations' 컬렉션으로 이동하세요.
5. '+' 버튼을 클릭하여 새 항목을 추가하세요.
6. 필수 필드를 입력하세요:
   - **ID**: 충전소 ID (예: `CP_201`)
   - **Name**: 충전소 이름 (예: `Charging Station 201`)
   - 기타 필드: 필요에 따라 입력
7. 저장하세요.

등록 후 OCPP 클라이언트가 해당 ID로 연결할 수 있습니다.

### 방법 2: 데이터베이스 직접 삽입

PostgreSQL 데이터베이스에 직접 삽입할 수 있습니다. (개발/테스트용)

```bash
# 데이터베이스 접속
docker exec -it <postgres_container_name> psql -U citrine -d citrine

# 충전소 삽입 예시
INSERT INTO charging_stations (id, name, created_at, updated_at)
VALUES ('CP_201', 'Charging Station 201', NOW(), NOW());
```

### 방법 3: CitrineOS API를 통한 등록

CitrineOS의 REST API를 사용하여 등록할 수 있습니다.

```bash
curl -X POST http://localhost:8080/api/charging-stations \
  -H "Content-Type: application/json" \
  -d '{"id": "CP_201", "name": "Charging Station 201"}'
```

_참고: 프로덕션 환경에서는 Directus UI를 사용하는 것을 권장합니다. 자세한 API 문서는 프로젝트 문서를 참고하세요._
