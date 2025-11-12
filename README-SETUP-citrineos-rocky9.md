## CitrineOS — 설치 및 실행 가이드 (Rocky Linux 9)

이 문서는 Rocky Linux 9 환경에서 CitrineOS를 체크아웃하고 개발/도커 환경으로 실행하는 단계별 안내서입니다.

목표

- CitrineOS 소스 코드를 빌드하고 Docker Compose 기반 서버 스택을 띄우기
- MinIO, RabbitMQ, Postgres 등 의존 서비스와 citrine 서버가 정상적으로 초기화되어 OCPP WebSocket 포트(예: 8081, 8092)가 리슨되는 상태를 만드는 것

요구사항(사전)

- Rocky Linux 9 (SELinux 기본: enforcing)
- root 권한 또는 sudo 권한
- 네트워크(외부에서 접속하려면 방화벽 규칙/호스트 IP 허용 필요)

필수 패키지

- Docker Engine (리눅스용 최신 안정화 버전)
- Docker Compose(Compose V2 - `docker compose` 명령)
- Node.js 18+ (LTS 권장)
- npm 또는 yarn
- git

간단 설치 (요약)

1. 시스템 업데이트

```bash
sudo dnf update -y
sudo dnf install -y epel-release
```

2. Docker 설치 (간단한 방법)

```bash
# Docker 설치 (Docker 공식 설치 스크립트 사용 예)
sudo dnf config-manager --add-repo=https://download.docker.com/linux/centos/docker-ce.repo
sudo dnf install -y docker-ce docker-ce-cli containerd.io
sudo systemctl enable --now docker

# docker-compose plugin (Compose V2)
sudo dnf install -y docker-compose-plugin
```

3. Node.js 설치 (NodeSource 예)

```bash
curl -fsSL https://rpm.nodesource.com/setup_18.x | sudo bash -
sudo dnf install -y nodejs
```

4. 계정 권한 (선택)

```bash
# 현재 사용자로 docker 명령을 사용하려면 (로그아웃/로그인 필요)
sudo usermod -aG docker $USER
```

SELinux 및 방화벽 노트

- Rocky9은 SELinux가 기본적으로 enforcing입니다. Docker와 SELinux에서 문제(포트/볼륨 접근)가 발생하면 우선 비영구적으로 permissive로 전환해 테스트하세요:

```bash
sudo setenforce 0   # 일시적으로 permissive로 전환 (재부팅 시 복원)
```

- 운영 환경에서는 audit2allow로 필요한 권한을 생성하거나, 컨테이너별로 적절한 보안 정책을 적용하세요.

- 방화벽: 외부에서 접속하려면 아래 포트를 허용하세요(필요한 서비스에 따라 조정)

```bash
sudo firewall-cmd --permanent --add-port=8080/tcp   # swagger/http
sudo firewall-cmd --permanent --add-port=8081/tcp   # OCPP2 (non-TLS)
sudo firewall-cmd --permanent --add-port=8082/tcp   # OCPP2 (auth)
sudo firewall-cmd --permanent --add-port=8092/tcp   # OCPP1.6
sudo firewall-cmd --permanent --add-port=9000/tcp   # MinIO S3 (host mapping)
sudo firewall-cmd --permanent --add-port=9001/tcp   # MinIO console (if mapped)
sudo firewall-cmd --permanent --add-port=5672/tcp   # RabbitMQ
sudo firewall-cmd --permanent --add-port=15672/tcp  # RabbitMQ management
sudo firewall-cmd --permanent --add-port=5432/tcp   # Postgres
sudo firewall-cmd --reload
```

소스 코드 준비

```bash
# 워크스페이스를 원하는 위치에 복제
git clone https://github.com/citrineos/citrineos-core.git
cd citrineos-core

# 루트 패키지 의존성 설치 (프로젝트 루트에 package.json이 있음)
npm ci

# 프로젝트 전체 의존성을 설치하는 스크립트가 프로젝트에 있을 수 있습니다
npm run install-all || true

# TypeScript 빌드
npm run build
```

서버(도커) 실행

- 서버 구성은 `Server/docker-compose.yml`에 있습니다. 도커 컴포즈로 전체 스택을 올립니다.

```bash
cd Server
docker compose pull   # 이미 빌드된 이미지를 내려받을 필요가 있으면
docker compose up -d --build
```

핵심 환경 변수 (유의)

- citrine 컨테이너는 MinIO(S3 호환)를 사용하도록 구성되어 있고, AWS SDK는 `AWS_REGION` 환경 변수를 요구합니다. `Server/docker-compose.yml`의 `citrine` 서비스 환경에서 아래 항목들이 존재하는지 확인하세요:

- AWS_REGION (예: us-east-1)
- AWS_ACCESS_KEY_ID (MinIO access key)
- AWS_SECRET_ACCESS_KEY (MinIO secret key)
- MINIO endpoint는 compose 파일에서 `minio:9000`로 되어 있어야 컨테이너 네트워크에서 접근 가능합니다.

만약 MinIO 호스트 포트(예: 9000)가 이미 사용 중이라면 `Server/docker-compose.yml`에서 host:container 포트 매핑을 변경하거나 충돌 프로세스를 정리하세요.

검증 단계

1. 컨테이너 상태 확인

```bash
docker compose ps
```

2. citrine 로그 실시간 확인

```bash
docker compose logs -f server-citrine  # 서비스 이름은 compose 파일에 정의된 서비스명 확인
# 또는
docker logs -f server-citrine-1
```

3. MinIO 헬스체크 (호스트에서 직접 확인)

```bash
curl -fsS http://localhost:9000/minio/health/ready
curl -fsS http://localhost:9000/minio/health/live
```

4. WebSocket 포트 리슨 확인 (호스트에서)

```bash
ss -tlnp | grep -E "8081|8082|8092"
```

OCPP 클라이언트 연결 팁

- Windows 클라이언트나 외부 장치에서 접속할 때는 `127.0.0.1` 대신 서버 호스트의 LAN IP(예: `192.168.1.100`)를 사용하세요. 예:

- OCPP 2.0.1 (비-TLS, no auth):

```
ws://<HOST_IP>:8081/CP_201
```

- OCPP 1.6 (비-TLS):

```
ws://<HOST_IP>:8092/CP_101
```

일반적 문제 및 해결법

- citrine가 시작 후 곧바로 종료(또는 초기화 실패)

  - 로그에서 "connect ETIMEDOUT ... minio:9000" 메시지가 보이면 citrine 컨테이너에서 MinIO 컨테이너로 네트워크 연결이 안 되는 상태입니다. 다음을 확인하세요:
    - `docker compose ps`로 minio가 Up인지 확인
    - `docker compose logs minio`로 MinIO 로그 확인
    - `docker exec -it server-citrine-1 curl -v http://minio:9000/minio/health/ready`로 컨테이너 내부에서 연결 테스트
  - 또한 `AWS_REGION`이 빠져서 "Region is missing" 에러가 나는 경우가 있으니 `Server/docker-compose.yml`의 `citrine` 환경에 추가하세요.

- 포트 충돌

  - 호스트의 9000 포트가 이미 사용 중이면 MinIO가 바인드 실패로 시작하지 못합니다. 충돌 프로세스를 제거하거나 compose 파일에서 호스트 포트 매핑을 변경하세요.

- SELinux 관련 권한 문제

  - 컨테이너가 바인드한 볼륨 경로나 포트 접근이 SELinux에서 차단되면 동작하지 않습니다. 임시로 `setenforce 0`로 전환하여 동작 확인 후, 필요한 정책을 생성하세요.

- WebSocket 핸드셰이크 에러 (클라이언트 측 `InvalidMessage` 또는 `ConnectionRefused`)
  - 서버가 정상적으로 기동했고 포트가 리슨중인지 확인하세요 (`ss -tlnp`).
  - 클라이언트에서 사용하는 URL 경로(`/CP_201` 등)가 서버와 일치하는지 확인하세요.
  - 외부에서 접속시 방화벽과 호스트 IP/포트가 올바른지 확인하세요.

개발 편의 팁

- 로컬에서 도커 없이 개발하려면 MinIO, RabbitMQ, Postgres를 개별적으로 설치하거나 별도의 docker-compose-local 파일을 만들어 사용하세요.
- 디버깅: citrine은 Node Inspector(9229 포트)를 켜고 실행될 수 있습니다. 필요시 attach해서 디버깅하세요.

추가 리소스

- `Server/docker-compose.yml` — Docker 기반 전체 스택 구성 파일
- `Server/src/config/envs/docker.ts` — Docker 환경에서의 런타임 설정 (websocket 포트 등)

마무리 점검

1. `docker compose ps`에서 모든 필수 컨테이너가 Up(healthy)인지 확인
2. `docker compose logs -f server-citrine` 로 citrine 초기화 로그를 확인하여 "listening" 또는 WebSocket 포트 관련 메시지를 찾기
3. 외부 클라이언트(예: Windows 테스트 클라이언트)는 서버 호스트 IP와 포트를 사용하여 접속 시도

문제가 계속되면, `docker compose logs server-citrine`와 `docker compose logs minio`의 최근 200줄을 첨부해 주세요. 추가로 `/etc/selinux/config`의 현재 모드와 `ss -tlnp` 출력도 있으면 빠르게 진단 가능합니다.

---

파일 생성: README-SETUP-citrineos-rocky9.md
