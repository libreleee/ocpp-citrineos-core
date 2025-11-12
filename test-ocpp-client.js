#!/usr/bin/env node

/**
 * OCPP 2.0.1 클라이언트 테스트 스크립트
 * WebSocket 연결 및 BootNotification 메시지 전송
 */

const https = require('https');
const fs = require('fs');
const WebSocket = require('ws');

const STATION_ID = process.argv[2] || 'CP_201';
const SERVER_HOST = 'localhost';
const SERVER_PORT = parseInt(process.argv[3]) || 8081;
const protocol = SERVER_PORT === 8443 || SERVER_PORT === 8444 ? 'wss' : 'ws';
const WS_URL = `${protocol}://${SERVER_HOST}:${SERVER_PORT}/${STATION_ID}`;

// 보안 프로필 정의
const securityProfiles = {
  8081: { name: 'No Security', auth: false },
  8082: { name: 'Basic Auth (no TLS)', auth: true },
  8443: { name: 'TLS + Basic Auth', auth: true },
  8444: { name: 'mTLS', auth: true },
};

const profile = securityProfiles[SERVER_PORT] || { name: 'Unknown', auth: false };

console.log(`[*] OCPP 클라이언트 테스트 시작`);
console.log(`[*] 충전소 ID: ${STATION_ID}`);
console.log(`[*] WebSocket URL: ${WS_URL}`);
console.log(`[*] 보안 프로필: ${profile.name}`);

// TLS 인증서 검증 무시 (자체 서명된 인증서용)
const agent =
  SERVER_PORT === 8443 || SERVER_PORT === 8444
    ? new https.Agent({
        rejectUnauthorized: false,
      })
    : null;

// WebSocket 옵션 (Basic Auth 헤더 포함)
const username = 'CP_201';
const password = 'ocatool';
const credentials = Buffer.from(`${username}:${password}`).toString('base64');

const wsOptions = {
  rejectUnauthorized: false,
};

if (agent) {
  wsOptions.agent = agent;
}

// securityProfile 1, 2는 Basic Auth 필요
if (SERVER_PORT === 8082 || SERVER_PORT === 8443) {
  wsOptions.headers = {
    Authorization: `Basic ${credentials}`,
  };
}

// OCPP 프로토콜 지정
const wsProtocols = ['ocpp2.0.1', 'ocpp1.6'];

// WebSocket 연결
const ws = new WebSocket(WS_URL, wsProtocols, wsOptions);

ws.on('open', () => {
  console.log('[✓] WebSocket 연결 성공');

  // OCPP 2.0.1 BootNotification 메시지
  // [msgTypeId, uniqueId, action, payload]
  const bootNotification = [
    2,
    '1',
    'BootNotification',
    {
      chargingStation: {
        model: 'Test Model',
        vendorName: 'Test Vendor',
        serialNumber: 'TEST001',
        firmwareVersion: '1.0.0',
      },
      reason: 'PowerUp',
    },
  ];

  console.log('[*] BootNotification 메시지 전송...');
  console.log(JSON.stringify(bootNotification, null, 2));

  ws.send(JSON.stringify(bootNotification));
});

ws.on('message', (data) => {
  console.log('[✓] 서버 응답 수신:');
  console.log(data.toString());

  try {
    const message = JSON.parse(data.toString());
    console.log('[✓] 파싱된 메시지:', JSON.stringify(message, null, 2));

    if (message[0] === 3) {
      // CALL_RESULT
      console.log('[✓] 서버로부터 응답 수신 성공!');
      ws.close();
    }
  } catch (e) {
    console.log('[!] JSON 파싱 실패:', e.message);
  }
});

ws.on('error', (error) => {
  console.error('[✗] WebSocket 에러:', error.message);
  console.error(error);
});

ws.on('close', () => {
  console.log('[*] WebSocket 연결 종료');
  process.exit(0);
});

// 타임아웃 설정 (15초)
setTimeout(() => {
  console.log('[!] 타임아웃: 15초 경과');
  ws.close();
  process.exit(1);
}, 15000);
