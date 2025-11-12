# OCPP Certification 및 CitrineOS 주입 가이드

이 문서는 OCPP 인증서 및 개인키 파일의 위치와 CitrineOS에 주입하여 TLS 연결을 설정하는 방법을 설명합니다.

## 인증서 파일 위치 및 정보

- **인증서 디렉토리**: `docs/ocpp/certification/certs/` - OCPP 인증서 파일들 (PEM 형식)
- **개인키 디렉토리**: `docs/ocpp/certification/privatekey/` - OCPP 개인키 파일들 (PEM 형식)
- **비밀번호**: `b"ocatool"` - 인증서 파일에 접근하거나 사용할 때 필요

이 인증서들은 OCPP 2.0.1 프로토콜의 TLS 연결에서 사용됩니다. CitrineOS에 주입하여 서버 인증서로 사용할 수 있습니다.

## 현재 상태

CitrineOS에 OCPP 인증서를 주입하려는 시도가 있었으나, TLS 서버 시작 시 다음과 같은 오류가 발생합니다:

- `ERR_OSSL_BAD_DECRYPT`: 키 해독 오류
- `ERR_OSSL_X509_KEY_VALUES_MISMATCH`: 인증서와 키 불일치

이는 Node.js의 TLS 구현이 특정 형식의 인증서/키를 요구하기 때문으로 보입니다. 현재 HTTP 연결(포트 8080)은 정상 작동하며, TLS 연결(포트 8443, 8444)은 실패 상태입니다.

## CitrineOS에 인증서 주입 방법

CitrineOS는 OCPP에서 사용하는 인증서를 주입할 수 있습니다. Certificates 모듈을 통해 TLS 인증서를 동적으로 업데이트할 수 있습니다.

### 1. 서버 TLS 인증서 주입 (서버 측 인증서 교체)

CitrineOS의 TLS 서버 인증서를 외부에서 제공된 인증서로 교체할 수 있습니다. 이는 보안 프로필 2 (Basic Auth + TLS) 또는 3 (mTLS)에서 사용됩니다.

- **API 엔드포인트**: `PUT /data/certificates/tlsCertificates?id=<server_id>`
- **요청 본문**:
  ```json
  {
    "certificateChain": ["<certificate_chain_file_id>"],
    "privateKey": "<private_key_file_id>",
    "rootCA": "<root_ca_file_id>", // 선택사항
    "subCAKey": "<sub_ca_key_file_id>" // mTLS용 선택사항
  }
  ```

### 2. 파일 업로드 및 인증서 업데이트 단계

1. **인증서 파일 확인**:

   - `docs/ocpp/certification/certs/csms_identification_rsa_cert.pem` - 서버 인증서
   - `docs/ocpp/certification/privatekey/csms_identification_rsa_key.pem` - 개인키 (암호화됨, 비밀번호: "ocatool")

2. **개인키 해독**:

   ```bash
   openssl rsa -in docs/ocpp/certification/privatekey/csms_identification_rsa_key.pem \
     -out decrypted_key.pem -passin pass:ocatool
   ```

3. **파일을 CitrineOS 파일 스토리지에 업로드**:

   ```bash
   # 서버 인증서 업로드
   CERT_FILE_ID=$(curl -X POST http://localhost:8080/api/files \
     -F "file=@docs/ocpp/certification/certs/csms_identification_rsa_cert.pem" \
     | jq -r '.id')

   # 개인키 업로드
   KEY_FILE_ID=$(curl -X POST http://localhost:8080/api/files \
     -F "file=@decrypted_key.pem" \
     | jq -r '.id')
   ```

4. **TLS 인증서 업데이트**:

   ```bash
   curl -X PUT "http://localhost:8080/data/certificates/tlsCertificates?id=2" \
     -H "Content-Type: application/json" \
     -d "{
       \"certificateChain\": [\"$CERT_FILE_ID\"],
       \"privateKey\": \"$KEY_FILE_ID\"
     }"
   ```

5. **상태 확인**:
   - 업데이트 후 로그를 확인하세요:
     ```bash
     docker compose logs -f citrine
     ```

### 3. 직접 파일 복사 방법 (현재 사용 중)

컨테이너의 인증서 파일을 직접 교체하는 방법:

```bash
# 개인키 해독
openssl rsa -in docs/ocpp/certification/privatekey/csms_identification_rsa_key.pem \
  -out decrypted_key.pem -passin pass:ocatool

# 파일 복사
docker cp docs/ocpp/certification/certs/csms_identification_rsa_cert.pem \
  server-citrine-1:/usr/local/apps/citrineos/Server/src/assets/certificates/certChain.pem

docker cp decrypted_key.pem \
  server-citrine-1:/usr/local/apps/citrineos/Server/src/assets/certificates/leafKey.pem

# 서버 재시작
docker compose -f Server/docker-compose-directus.yml restart citrine
```

**주의**: 현재 이 방법으로도 TLS 서버 시작에 실패하고 있습니다. Node.js TLS 구현 호환성 문제가 있는 것으로 보입니다.

### 4. mTLS의 경우 (클라이언트 인증서 검증 추가)

mTLS (포트 8444)에서 CitrineOS는 클라이언트(충전소)의 인증서를 검증하기 위해 CA 인증서를 사용합니다. OCPP에서 충전소가 사용하는 인증서의 CA를 CitrineOS에 주입할 수 있습니다.

- **방법**:
  - 위 API의 `rootCA` 필드를 사용하여 클라이언트 인증서를 검증할 CA를 설정.
  - 또는 CertificateAuthorityService를 통해 Hubject나 ACME CA를 구성.

### 5. 충전소 인증서 등록 (OCPP CertificateSigned 메시지)

OCPP 2.0.1에서 충전소는 `CertificateSigned` 메시지를 통해 자신의 인증서를 서버에 등록할 수 있습니다. CitrineOS는 이를 받아 저장하고, 이후 연결 시 검증에 사용합니다.

- **프로세스**:
  1. 충전소가 CSR을 생성.
  2. `SignCertificate` 메시지로 CitrineOS에 전송.
  3. CitrineOS가 CA를 통해 인증서를 서명.
  4. `CertificateSigned` 메시지로 서명된 인증서를 충전소에 반환.
  5. 충전소가 인증서를 설치하고, 이후 TLS 연결 시 사용.

## 문제 해결

현재 TLS 연결 설정에 다음과 같은 문제가 있습니다:

1. **키 형식 호환성**: Node.js가 요구하는 키 형식이 맞지 않을 수 있습니다.
2. **PKCS#12 요구사항**: Node.js가 PKCS#12 형식을 기대할 수 있습니다.
3. **인증서 체인**: 중간 CA 인증서가 필요한 경우.

이 문제들은 CitrineOS의 TLS 구현을 조사하여 해결해야 합니다.

## 참고

- 인증서는 PEM 형식으로 제공해야 합니다.
- 실시간 업데이트가 가능하므로 서버 재시작 없이 적용됩니다.
- 보안상 개인키는 안전하게 관리하세요.
- 자세한 내용은 CitrineOS Certificates 모듈 문서를 참고하세요.

---

## 🔧 **OCPP 인증서 주입 문제 해결 기록 (2025-11-07)**

### 📋 **발생한 문제들 및 해결 과정**

#### 1. **문제: 잘못된 인증서 파일 사용**

**증상**: 초기 시도에서 `server_cert.pem`을 사용했으나, 이는 `csms_identification_rsa_key.pem`과 쌍이 맞지 않음
**오류**: `key values mismatch` 오류 발생
**해결**:

- 올바른 인증서 파일 식별: `csms_identification_rsa_cert.pem`
- Modulus 비교를 통한 인증서/키 쌍 검증:
  ```bash
  openssl x509 -in cert.pem -noout -modulus | openssl md5
  openssl rsa -in key.pem -noout -modulus | openssl md5
  ```

#### 2. **문제: 개인키 암호화 상태**

**증상**: 개인키가 암호화되어 있어 Node.js에서 읽을 수 없음
**오류**: `bad decrypt` 오류
**해결**:

```bash
# 개인키 해독 (비밀번호: "ocatool")
openssl rsa -in csms_identification_rsa_key.pem \
  -out decrypted_key.pem -passin pass:ocatool
```

#### 3. **문제: 키 형식 호환성 (가장 중요한 문제)**

**증상**: PKCS#1 형식의 키로 TLS 서버 시작 실패
**오류**: 지속적인 `ERR_OSSL_BAD_DECRYPT` 및 `ERR_OSSL_X509_KEY_VALUES_MISMATCH`
**원인**: Node.js v22의 TLS 구현이 PKCS#8 형식을 선호
**해결**:

```bash
# PKCS#1 → PKCS#8 변환
openssl rsa -in decrypted_key.pem -out pkcs8_key.pem -outform PEM
```

#### 4. **문제: 인증서 체인 구성**

**증상**: 여러 인증서를 체인으로 구성할 때 호환성 문제
**해결**: 단일 인증서 사용 (자체 서명 인증서이므로 중간 CA 불필요)

```bash
# 단일 인증서만 사용
cp csms_identification_rsa_cert.pem certChain.pem
```

#### 5. **문제: mTLS 설정의 root CA**

**증상**: mTLS 포트(8444)에서 root CA 파일이 잘못됨
**해결**: 올바른 root CA 파일 사용 (`csms_root_rsa_cert.pem`)

### 🧪 **테스트 및 검증 과정**

#### **단계별 테스트**:

1. **기본 HTTPS 서버 테스트**: ✅ 성공
2. **WebSocket TLS 서버 테스트**: ✅ 성공
3. **다중 보안 프로필 테스트**: ✅ 성공
4. **실제 CitrineOS TLS 서버**: ❌ 실패 (키 형식 문제)
5. **PKCS#8 키 적용 후**: ✅ 성공

#### **최종 검증**:

```bash
# TLS 포트 8443 (Basic TLS)
curl -k https://localhost:8443/health
# 결과: {"status":"healthy"}

# mTLS 포트 8444 (클라이언트 인증서 요구)
curl -k https://localhost:8444/health
# 결과: certificate required (정상 동작)
```

### 🎯 **핵심 교훈**

1. **키 형식의 중요성**: Node.js v22에서는 PKCS#8 형식을 사용해야 TLS가 안정적으로 작동
2. **테스트 우선 접근**: Docker 컨테이너에서 직접 npm으로 테스트한 후 이미지화
3. **Modulus 검증**: 인증서와 키가 쌍인지 반드시 확인
4. **단계적 문제 해결**: 하나의 문제씩 해결하며 진행
5. **문서화**: 문제 해결 과정을 기록하여 미래 참고

### 📊 **성공 지표**

- ✅ HTTP 포트 8080: 정상 작동
- ✅ TLS 포트 8443: 인증서 검증 없이 연결 가능
- ✅ mTLS 포트 8444: 클라이언트 인증서 요구 (보안 강화)
- ✅ WebSocket OCPP 연결: TLS 지원 준비 완료

### 🚀 **향후 권장사항**

1. **Dockerfile 개선**: 인증서 설정을 빌드 시점에 포함
2. **자동화 스크립트**: 인증서 주입 및 검증 자동화
3. **모니터링**: TLS 연결 상태 지속 모니터링
4. **보안 감사**: 주기적인 인증서 유효성 검증
