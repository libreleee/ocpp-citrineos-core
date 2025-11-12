# OCPP 인증서 키 자동 업데이트 가이드

이 문서는 CitrineOS 서버의 OCPP 인증서 키를 자동으로 업데이트하는 방법을 설명합니다.

## 문제 배경

OCPP 문서의 RSA 개인키가 암호로 보호되어 있어서, 매번 서버를 시작할 때마다 암호를 입력해야 하는 문제가 있었습니다.

```bash
# 기존 문제: 암호 프롬프트가 반복됨
Enter pass phrase for /path/to/key.pem:
```

## 해결 방법

제공된 스크립트를 사용하여 **한 번만 암호를 입력**하고, 복호화된 키를 서버에 자동으로 적용할 수 있습니다.

## 사용 방법

### 1. 스크립트 실행

**스크립트 위치**: `/home/i/work/csms/citrineos-core/scripts/update-ocpp-cert.sh`

```bash
cd /home/i/work/csms/citrineos-core

# 암호를 환경 변수로 전달
OCPP_KEY_PASS="ocatool" ./scripts/update-ocpp-cert.sh --force
```

### 2. 실행 결과

스크립트는 다음을 수행합니다:

1. ✅ **복호화**: OCPP RSA 개인키를 암호로 복호화
2. ✅ **검증**: 인증서와 키의 modulus가 일치하는지 확인
3. ✅ **백업**: 기존 서버 키를 타임스탬프와 함께 백업
4. ✅ **교체**: 새 복호화된 키를 서버에 복사
5. ✅ **재시작**: Docker 컨테이너 자동 재시작
6. ✅ **확인**: 서버가 정상 기동되었는지 로그 확인

### 3. 백업 복구

키를 원래대로 되돌려야 하는 경우:

```bash
# 백업된 키 확인
ls -la Server/src/assets/certificates/leafKey.pem.bak.*

# 특정 백업에서 복구
cp Server/src/assets/certificates/leafKey.pem.bak.20251112T082053Z Server/src/assets/certificates/leafKey.pem

# 서버 재시작
docker compose -f Server/docker-compose.yml restart citrine
```

## 스크립트 옵션

```bash
# 강제 실행 (프롬프트 없음)
./scripts/update-ocpp-cert.sh --force

# 암호를 환경 변수로 전달
OCPP_KEY_PASS="your-password" ./scripts/update-ocpp-cert.sh --force

# 암호를 직접 입력 (대화형)
./scripts/update-ocpp-cert.sh
```

## 작동 원리

### 1. 키 파일 위치

- **원본 (암호화됨)**: `docs/ocpp/certification/privatekey/csms_identification_rsa_key.pem`
- **대상 (복호화)**: `Server/src/assets/certificates/leafKey.pem`

### 2. 검증 방식

modulus matching을 사용하여 인증서와 키가 올바르게 쌍을 이루는지 확인합니다:

```bash
# 인증서의 modulus
openssl x509 -in certChain.pem -noout -modulus | md5sum

# 키의 modulus
openssl rsa -in leafKey.pem -noout -modulus | md5sum

# 두 값이 일치해야 함
```

### 3. 컨테이너 검증 실패 시 폴백

컨테이너에 `openssl`이 없으면 자동으로 호스트에서 검증을 수행합니다:

```bash
# 폴백: 호스트에서 검증
docker cp server-citrine-1:/path/to/key.pem /tmp/verify.pem
openssl rsa -in /tmp/verify.pem -noout -modulus | md5sum
```

## 자동화 옵션 (프로덕션)

### Docker Secrets를 사용한 자동화

프로덕션 환경에서는 Docker Secrets를 사용하여 암호를 안전하게 관리할 수 있습니다:

```bash
# Secrets 생성
echo "ocatool" | docker secret create ocpp_key_password -

# 초기 세트업 스크립트에서
export OCPP_KEY_PASS=$(cat /run/secrets/ocpp_key_password)
./scripts/update-ocpp-cert.sh --force
```

### Kubernetes 환경

`secret` 리소스를 사용하여 암호를 관리하고, 초기화 컨테이너에서 실행할 수 있습니다:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: ocpp-credentials
type: Opaque
stringData:
  key_password: 'ocatool'
---
apiVersion: v1
kind: Pod
metadata:
  name: citrineos
spec:
  initContainers:
    - name: setup-keys
      image: citrineos:latest
      env:
        - name: OCPP_KEY_PASS
          valueFrom:
            secretKeyRef:
              name: ocpp-credentials
              key: key_password
      command:
        - sh
        - -c
        - |
          ./scripts/update-ocpp-cert.sh --force
```

## 보안 고려사항

### 암호 관리

- ✅ 환경 변수로 전달 (메모리에만 저장)
- ✅ 파일에 저장하지 않기
- ✅ Docker Secrets 또는 HashiCorp Vault 사용
- ❌ 스크립트에 하드코딩하지 않기

### 키 파일 권한

스크립트는 자동으로 올바른 권한을 설정합니다:

```bash
# 복호화된 키: 600 (소유자만 읽기 가능)
chmod 600 Server/src/assets/certificates/leafKey.pem

# 인증서: 644 (읽기 전용)
chmod 644 Server/src/assets/certificates/certChain.pem
```

### 임시 파일 정리

복호화 중간 파일은 자동으로 삭제됩니다:

```bash
# 임시 파일 (복호화된 키)
# shred 사용 (더 안전함)
shred -vfz -n 3 /tmp/decrypted_key.pem

# 또는 rm (디폴트)
rm -f /tmp/decrypted_key.pem
```

## 로그 확인

### 스크립트 로그

```bash
# 스크립트 출력 직접 확인
OCPP_KEY_PASS="ocatool" ./scripts/update-ocpp-cert.sh --force

# 또는 로그 파일로 저장
OCPP_KEY_PASS="ocatool" ./scripts/update-ocpp-cert.sh --force 2>&1 | tee update.log
```

### 서버 로그

```bash
# 서버 재시작 로그 확인
docker logs --tail 200 server-citrine-1 | grep -E "WebsocketServer|error|Error"

# 특정 모듈 로그
docker logs server-citrine-1 | grep "Configuration\|Transaction"
```

### TLS 검증

```bash
# TLS 헬스 엔드포인트 확인
curl -k https://localhost:8443/health

# 인증서 확인
openssl s_client -connect localhost:8443 -showcerts | head -50
```

## 클라이언트 테스트

스크립트 실행 후, 제공된 테스트 클라이언트로 연결 확인:

**테스트 스크립트 위치**: `/home/i/work/csms/citrineos-core/test-ocpp-client.js`

```bash
# Profile 2: TLS + Basic Auth (8443)
node test-ocpp-client.js CP_201 8443

# 기대 결과:
# [✓] WebSocket 연결 성공
# [✓] BootNotification 응답 수신
# [✓] 서버로부터 응답 수신 성공!
```

## 트러블슈팅

### "암호 해독 실패"

```
Error: bad decrypt
```

**해결**: 암호가 정확한지 확인

```bash
# 올바른 암호: "ocatool"
OCPP_KEY_PASS="ocatool" ./scripts/update-ocpp-cert.sh --force
```

### "Modulus 불일치"

```
Error: Certificate and key modulus do not match
```

**해결**: 올바른 인증서/키 쌍인지 확인

```bash
# 원본 OCPP 파일 위치 확인
ls -la docs/ocpp/certification/

# 모두 최신 상태인지 확인
openssl x509 -in docs/ocpp/certification/certs/csms_identification_rsa_cert.pem -noout -dates
```

### "컨테이너에 openssl 없음"

```
Error: openssl: command not found
```

**해결**: 정상 (폴백 메커니즘 작동)

- 호스트에서 자동으로 검증 수행
- 스크립트가 도움 메시지 제시

### "파일 권한 오류"

```
Error: Permission denied
```

**해결**: 쓰기 권한 확인

```bash
# 권한 확인
ls -la Server/src/assets/certificates/

# 권한 수정
sudo chown $(whoami):$(whoami) Server/src/assets/certificates/
chmod 755 Server/src/assets/certificates/
```

## 참고사항

- 스크립트는 **멱등(idempotent)**입니다: 여러 번 실행해도 안전합니다
- 기존 백업은 자동으로 보관됩니다
- 서버는 자동으로 재시작되므로 수동 재시작 불필요
- 변경 전에 항상 백업이 생성됩니다

---

_이 가이드는 CitrineOS 0.3.0+ 버전에 적용됩니다._
