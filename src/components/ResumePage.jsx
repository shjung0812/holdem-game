import './invitation-page.css';

export default function ResumePage({ code, resuming, error, onResume, onDismiss }) {
  return (
    <main className="invitation-page">
      <section className="invitation-page-card" aria-labelledby="resume-page-title">
        <div className="brand"><span className="brand-mark">R</span><span>RIVER<span className="brand-dot">.</span></span></div>
        <p className="invitation-page-eyebrow">PRIVATE TABLE · TEXAS HOLD’EM</p>
        <h1 id="resume-page-title">이전 게임에 다시 참가할까요?</h1>
        <p>방 코드 {code}</p>
        {error && <p className="invitation-page-error" role="alert">{error}</p>}
        <div className="invitation-page-actions">
          <button className="primary" type="button" onClick={onResume} disabled={resuming}>
            {resuming ? '참가 중…' : '다시 참가'}
          </button>
          <button className="secondary" type="button" onClick={onDismiss} disabled={resuming}>나중에</button>
        </div>
      </section>
    </main>
  );
}
