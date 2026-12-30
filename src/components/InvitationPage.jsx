import './invitation-page.css';

export default function InvitationPage({ valid, joining, error, onJoin, onDecline }) {
  return (
    <main className="invitation-page">
      <section className="invitation-page-card" aria-labelledby="invitation-page-title">
        <div className="brand"><span className="brand-mark">R</span><span>RIVER<span className="brand-dot">.</span></span></div>
        <p className="invitation-page-eyebrow">PRIVATE TABLE · TEXAS HOLD’EM</p>
        <h1 id="invitation-page-title">{valid ? '게임에 초대받았어요' : '초대 링크를 확인해 주세요'}</h1>
        <p>{valid ? '이 방에 참가하시겠습니까?' : '올바르지 않은 초대 링크예요.'}</p>
        {error && <p className="invitation-page-error" role="alert">{error}</p>}
        <div className="invitation-page-actions">
          {valid && <button className="primary" type="button" onClick={onJoin} disabled={joining}>
            {joining ? '참가 중…' : '참가하기'}
          </button>}
          <button className="secondary" type="button" onClick={onDecline} disabled={joining}>
            {valid ? '참가하지 않기' : '돌아가기'}
          </button>
        </div>
      </section>
    </main>
  );
}
