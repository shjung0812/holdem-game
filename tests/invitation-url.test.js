import test from 'node:test';
import assert from 'node:assert/strict';
import { buildInvitation } from '../src/invitationUrl.js';

const gameId = 'a'.repeat(32);

test('invitation uses the current browser origin, including its port', () => {
  for (const origin of ['http://192.0.2.20:5173', 'https://poker.example.test', 'http://localhost:3000']) {
    const result = buildInvitation(gameId, origin);
    assert.equal(result.link, `${origin}/?invite=${gameId}`);
    assert.equal(result.hostname, new URL(origin).hostname);
  }
});

test('invalid browser origins do not generate a misleading link', () => {
  for (const origin of ['null', 'javascript:alert(1)', 'https://user:pass@example.test', 'https://example.test/path', 'https://example.test/?x=1']) {
    assert.ok(buildInvitation(gameId, origin).error, origin);
  }
});
