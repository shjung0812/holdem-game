import test from 'node:test';
import assert from 'node:assert/strict';
import { buildInvitation } from '../src/invitationUrl.js';

const gameId = 'a'.repeat(32);

test('configured public IP is used instead of the browser address', () => {
  const result = buildInvitation(gameId, 'http://203.0.113.20:5173', 'http://localhost:5173');
  assert.equal(result.link, `http://203.0.113.20:5173/?invite=${gameId}`);
});

test('a future HTTPS domain can replace the public IP', () => {
  const result = buildInvitation(gameId, 'https://poker.example.test', 'http://localhost:5173');
  assert.equal(result.link, `https://poker.example.test/?invite=${gameId}`);
});

test('empty setting uses the browser origin', () => {
  assert.equal(buildInvitation(gameId, '', 'http://localhost:5173').hostname, 'localhost');
});

test('invalid settings are rejected instead of generating a misleading link', () => {
  for (const origin of ['1.2.3.4:5173', 'javascript:alert(1)', 'https://user:pass@example.test', 'https://example.test/path', 'https://example.test/?x=1']) {
    assert.ok(buildInvitation(gameId, origin, 'http://localhost').error, origin);
  }
});
