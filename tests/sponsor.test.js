import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizeSponsor } from '../src/sponsor.js';

test('sponsor information can be changed, disabled, or shown without an image', () => {
  assert.deepEqual(normalizeSponsor({name:' 숙명여자대학교 ',logo:'/school.png',label:'테스트 스폰서'}),
    {name:'숙명여자대학교',logo:'/school.png',label:'테스트 스폰서'});
  assert.deepEqual(normalizeSponsor({name:'새 스폰서',logo:'/new-logo.svg'}),
    {name:'새 스폰서',logo:'/new-logo.svg',label:''});
  assert.deepEqual(normalizeSponsor({name:'이름만'}), {name:'이름만',logo:'',label:''});
  assert.equal(normalizeSponsor(null), null);
  assert.equal(normalizeSponsor({name:'   ',logo:'/logo.png'}), null);
});
