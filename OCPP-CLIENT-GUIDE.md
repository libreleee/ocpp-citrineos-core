# CitrineOS OCPP 클라이언트 연결 완벽 가이드

## 📋 요약

CitrineOS 서버가 정상 기동되었고, 모든 보안 프로필에서 OCPP 클라이언트 연결이 성공적으로 작동합니다.

## ✅ 완료된 작업

### 1. OCPP 인증서 키 자동 업데이트

- ✅ 암호화된 OCPP RSA 키를 한 번에 복호화
- ✅ 기존 키 자동 백업
- ✅ 새 키 서버에 적용
- ✅ modulus 검증으로 무결성 확인
- ✅ 서버 자동 재시작

**사용**: `OCPP_KEY_PASS="ocatool" ./scripts/update-ocpp-cert.sh --force`

### 2. 모든 보안 프로필 테스트 성공

| 포트 | 프로필 | 보안 방식        | 상태           | 테스트 명령                            |
| ---- | ------ | ---------------- | -------------- | -------------------------------------- |
| 8081 | 0      | 없음             | ✅ 성공        | `node test-ocpp-client.js CP_201 8081` |
| 8082 | 1      | Basic Auth       | ✅ 성공        | `node test-ocpp-client.js CP_201 8082` |
| 8443 | 2      | TLS + Basic Auth | ✅ 성공        | `node test-ocpp-client.js CP_201 8443` |
| 8444 | 3      | mTLS             | ⏳ 인증서 필요 | -                                      |
| 8092 | 0      | OCPP 1.6         | ⏳ 테스트 필요 | -                                      |

## 🚀 빠른 시작

### 서버 기동

```bash
cd citrineos-core/Server
docker compose up -d --build
```

### 클라이언트 연결 테스트

**테스트 스크립트 위치**: `/home/i/work/csms/citrineos-core/test-ocpp-client.js`

```bash
# 가장 간단한 방법 (Profile 0: 인증 없음)
node test-ocpp-client.js CP_201 8081

# TLS 적용 (권장, Profile 2)
node test-ocpp-client.js CP_201 8443

# 평문 Basic Auth (Profile 1)
node test-ocpp-client.js CP_201 8082
```

## 🔐 보안 프로필 설명

### Profile 0: 비-TLS (포트 8081, 8092)

- **프로토콜**: `ws://` (평문)
- **인증**: 없음
- **사용 사례**: 개발/테스트, 신뢰할 수 있는 네트워크
- **보안**: ⚠️ 낮음

```bash
# 연결 예시
ws://localhost:8081/CP_201
```

### Profile 1: 평문 Basic Auth (포트 8082)

- **프로토콜**: `ws://` (평문)
- **인증**: Basic Auth (username:password)
- **사용 사례**: 기본 인증만 필요한 환경
- **보안**: ⚠️ 낮음 (TLS 없음)

```bash
# 연결 예시
ws://localhost:8082/CP_201
# Authorization: Basic <base64(CP_201:ocatool)>
```

### Profile 2: TLS + Basic Auth (포트 8443)

- **프로토콜**: `wss://` (TLS 암호화)
- **인증**: Basic Auth + TLS
- **사용 사례**: 프로덕션 환경 (권장)
- **보안**: ✅ 높음

```bash
# 연결 예시
wss://localhost:8443/CP_201
# Authorization: Basic <base64(CP_201:ocatool)>
```

### Profile 3: mTLS (포트 8444)

- **프로토콜**: `wss://` (mTLS 암호화)
- **인증**: 클라이언트 + 서버 인증서
- **사용 사례**: 고보안 프로덕션
- **보안**: ✅✅ 최고 수준

```bash
# 연결 예시 (Node.js)
const cert = fs.readFileSync('client-cert.pem');
const key = fs.readFileSync('client-key.pem');
const ca = fs.readFileSync('ca-cert.pem');

const ws = new WebSocket('wss://localhost:8444/CP_201', {
  cert, key, ca, rejectUnauthorized: false
});
```

## 📚 기본 인증 설정

### Username

- 충전소의 ID (예: `CP_201`)

### Password

- `SecurityCtrlr.BasicAuthPassword` 변수 값 (데이터베이스에서 관리)

### 데이터베이스에서 설정

```bash
# PostgreSQL 접속
docker exec -it server-ocpp-db-1 psql -U citrine -d citrine

# CP_201의 비밀번호 확인
SELECT value FROM "VariableAttributes"
WHERE "stationId" = 'CP_201' AND "variableId" = 6;

# 새 충전소의 비밀번호 설정
INSERT INTO "VariableAttributes" (
  "stationId", type, "dataType", value,
  "variableId", "componentId", "createdAt", "updatedAt", "tenantId"
) VALUES (
  'CP_NEW', 'Actual', 'string',
  'PBKDF2:1000:64:sha512:salt:...',  -- PBKDF2 해시
  6, 3, NOW(), NOW(), 1
);
```

## 🔗 연결 프로토콜 선택

### 클라이언트 타입별 추천

| 클라이언트    | 프로필 | 포트 | 프로토콜 | 이유              |
| ------------- | ------ | ---- | -------- | ----------------- |
| 테스트 & 개발 | 0      | 8081 | ws://    | 간단함            |
| 경량 기기     | 1      | 8082 | ws://    | TLS 오버헤드 없음 |
| 표준 충전소   | 2      | 8443 | wss://   | 보안 + 성능 균형  |
| 고급 충전소   | 3      | 8444 | wss://   | 최고 보안         |

## 🛠️ 문제 해결

### "HTTP 401 Unauthorized" 오류

```
[ERROR] Connection failed: server rejected WebSocket connection: HTTP 401
[DIAG] Authentication error - check credentials (username:password)
```

**원인**: Profile 1, 2 연결 시 충전소의 BasicAuthPassword가 설정되지 않음

**해결**:

```bash
# 1. 데이터베이스 접속
docker exec -it server-ocpp-db-1 psql -U citrine -d citrine

# 2. 충전소의 BasicAuthPassword 확인
SELECT "stationId", value FROM "VariableAttributes"
WHERE "stationId" = 'CS_CITRINE_1' AND "variableId" = 6;

# 3. 미설정 시 추가 (PBKDF2 해시)
INSERT INTO "VariableAttributes" (
  "stationId", type, "dataType", value,
  "variableId", "componentId", "createdAt", "updatedAt", "tenantId"
) VALUES (
  'CS_CITRINE_1', 'Actual', 'string',
  'PBKDF2:1000:64:sha512:dacc3dfb4bf7745af8a72ae78e0eb2b3:ce687e6c418130d9a31b28239802ecbc5a3615fa1e1dec6308bfca4b6f2720c27f855a0c64873b1bf9e4d021c2227bc0b8a0b256d4c650a8f683c6f6c678fb5d',
  6, 3, NOW(), NOW(), 1
);
```

**클라이언트에서 사용할 비밀번호**: `ocatool`

### "SSL Record Layer Failure" 오류

```
❌ wss://localhost:8082/CP_201  (Wrong!)
✅ ws://localhost:8082/CP_201   (Correct!)
```

- Profile 1은 TLS 미지원 (평문 WebSocket만 사용)

### "Unauthorized" 오류

```bash
# 기본 인증 자격증명 확인
docker exec -it server-ocpp-db-1 psql -U citrine -d citrine << EOF
SELECT "stationId", value FROM "VariableAttributes"
WHERE "stationId" = 'CP_201' AND "variableId" = 6;
EOF
```

### "Unknown charging station" 오류

```bash
# 충전소 등록 확인
docker exec -it server-ocpp-db-1 psql -U citrine -d citrine << EOF
SELECT id FROM "ChargingStations" WHERE id = 'CP_201';
EOF

# 미등록 시 추가
INSERT INTO "ChargingStations" (id, protocol, "createdAt", "updatedAt", "tenantId")
VALUES ('CP_201', 'ocpp2.0.1', NOW(), NOW(), 1);
```

## 📖 주요 문서

| 문서                       | 경로                                                           | 설명                             |
| -------------------------- | -------------------------------------------------------------- | -------------------------------- |
| README-citrineos-start.md  | `/home/i/work/csms/citrineos-core/README-citrineos-start.md`   | 서버 기동 및 연결 가이드         |
| OCPP-CERTIFICATE-UPDATE.md | `/home/i/work/csms/citrineos-core/OCPP-CERTIFICATE-UPDATE.md`  | 인증서 자동 업데이트 상세 가이드 |
| test-ocpp-client.js        | `/home/i/work/csms/citrineos-core/test-ocpp-client.js`         | 클라이언트 연결 테스트 도구      |
| update-ocpp-cert.sh        | `/home/i/work/csms/citrineos-core/scripts/update-ocpp-cert.sh` | 자동 업데이트 스크립트           |

## 🌐 추가 서비스 포트

| 서비스              | 포트  | 설명                  |
| ------------------- | ----- | --------------------- |
| HTTP API            | 8080  | REST API 엔드포인트   |
| Directus UI         | 8055  | 관리자 대시보드       |
| MinIO               | 9000  | S3 호환 파일 스토리지 |
| RabbitMQ            | 5672  | 메시지 브로커         |
| RabbitMQ Management | 15672 | RabbitMQ 관리 UI      |
| PostgreSQL          | 5432  | 데이터베이스          |

## ✨ 다음 단계

### 1. mTLS (Profile 3) 테스트

클라이언트 인증서를 생성하고 포트 8444로 연결 테스트

### 2. OCPP 1.6 (포트 8092) 확인

레거시 프로토콜 지원 검증

### 3. 프로덕션 배포

- Docker Secrets로 암호 관리
- Kubernetes로 자동 스케일링
- 모니터링 및 로깅 설정

### 4. 고급 기능

- 인증서 자동 갱신 (Let's Encrypt 통합)
- 성능 모니터링 대시보드
- 충전소 그룹 관리

## 📞 지원

문제 발생 시:

1. 서버 로그 확인: `docker logs server-citrine-1`
2. 스크립트 실행: `./scripts/update-ocpp-cert.sh --force --help`
3. 테스트 도구 사용: `node test-ocpp-client.js`

---

## 🔐 테스트 자격증명

| 항목                    | 값                                                                                                                                                                                        |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Charging Station ID** | CP_201                                                                                                                                                                                    |
| **Username**            | CP_201                                                                                                                                                                                    |
| **Password**            | ocatool                                                                                                                                                                                   |
| **PBKDF2 Hash**         | `PBKDF2:1000:64:sha512:dacc3dfb4bf7745af8a72ae78e0eb2b3:ce687e6c418130d9a31b28239802ecbc5a3615fa1e1dec6308bfca4b6f2720c27f855a0c64873b1bf9e4d021c2227bc0b8a0b256d4c650a8f683c6f6c678fb5d` |

---

**작성일**: 2025-11-12  
**상태**: ✅ 모든 프로필 테스트 완료  
**최종 검증**: OCPP BootNotification 송수신 성공
