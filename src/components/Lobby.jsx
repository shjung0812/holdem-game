import { useState } from 'react';
import './hand-guide.css';

export default function Lobby({ error, onEnter, user, onLogout }) {
  const [name] = useState(user.nickname);
  const [code, setCode] = useState('');
  const [showHandProbabilities, setShowHandProbabilities] = useState(false);

  function submit(event, kind) {
    event.preventDefault();
    onEnter(kind, name.trim(), code, showHandProbabilities);
  }

  return (
    <section className="entry">
      <div className="brand"><span className="brand-mark">R</span><span>RIVER<span className="brand-dot">.</span></span></div>
      <button className="lobby-logout" type="button" onClick={onLogout}>로그아웃</button>
      <div className="entry-copy">
        <p className="eyebrow">PRIVATE TABLE · TEXAS HOLD’EM</p>
        <h1>좋은 패는<br /><em>함께할 때</em> 완성돼요.</h1>
        <p className="sub">친구와 방 코드를 나누고, 테이블에 앉아보세요.</p>
      </div>
      <form className="entry-card" onSubmit={event => submit(event, 'create')}>
        <label htmlFor="name">닉네임</label>
        <input id="name" maxLength="18" placeholder="테이블에서 쓸 이름" autoComplete="nickname" value={name} readOnly />
        <label className="probability-setting">
          <input type="checkbox" checked={showHandProbabilities} onChange={event => setShowHandProbabilities(event.target.checked)} />
          <span><strong>족보 확률 보기</strong><small>새로 만드는 방의 모든 참가자에게 적용돼요.</small></span>
        </label>
        <div className="entry-actions">
          <button className="primary" type="button" onClick={event => submit(event, 'ai')}>AI와 대전 <span>✦</span></button>
          <button className="secondary create-human" type="submit">새 테이블 만들기 <span>↗</span></button>
          <div className="join-row">
            <input
              aria-label="4자리 방 코드"
              inputMode="numeric"
              maxLength="4"
              pattern="[0-9]{4}"
              placeholder="4자리 방 코드"
              value={code}
              onChange={event => setCode(event.target.value.replace(/\D/g, '').slice(0, 4))}
            />
            <button className="secondary" type="button" onClick={event => submit(event, 'join')}>참가하기</button>
          </div>
        </div>
        <p className="error" role="alert">{error}</p>
      </form>
      <div className="entry-foot"><span>2–9 PLAYERS</span><span>PLAY WITH FRIENDS</span></div>
    </section>
  );
}
