import { useState } from 'react';
import { authLogin, authRegister, authVerify, authResend, authResetRequest, authResetConfirm } from '../api/client.js';
import './auth-screen.css';

export default function AuthScreen({ onLogin, initialMessage = '' }) {
  const [mode, setMode] = useState('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [nickname, setNickname] = useState('');
  const [code, setCode] = useState('');
  const [message, setMessage] = useState(initialMessage);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  function navigate(next) { setMode(next); setError(''); setMessage(''); setPassword(''); setCode(''); }
  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setError(''); setMessage('');
    try {
      if (mode === 'login') { const result = await authLogin(email, password); onLogin(result.user); }
      if (mode === 'register') { const result = await authRegister(email, password, nickname); setMode('verify'); setMessage(result.message); setPassword(''); }
      if (mode === 'verify') { const result = await authVerify(email, password, code); setMode('login'); setMessage(result.message); setCode(''); setPassword(''); }
      if (mode === 'reset-request') { const result = await authResetRequest(email); setMode('reset-confirm'); setMessage(result.message); }
      if (mode === 'reset-confirm') { const result = await authResetConfirm(code, password); setMode('login'); setMessage(result.message); setCode(''); setPassword(''); }
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  async function resend() {
    setBusy(true); setError('');
    try { const result = await authResend(email); setMessage(result.message); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  const titles = {login:'다시 만나요.',register:'테이블에 오신 걸 환영해요.',verify:'이메일을 확인해 주세요.', 'reset-request':'비밀번호를 잊으셨나요?', 'reset-confirm':'새 비밀번호를 정해 주세요.'};
  const labels = {login:'로그인',register:'회원가입',verify:'이메일 확인', 'reset-request':'재설정 코드 받기', 'reset-confirm':'비밀번호 변경'};
  return <main className="auth-page"><section className="auth-shell">
    <div className="auth-intro"><div className="brand"><span className="brand-mark">R</span><span>RIVER<span className="brand-dot">.</span></span></div><p className="auth-eyebrow">PRIVATE TABLE · TEXAS HOLD’EM</p><h1>좋은 게임은<br/><em>좋은 만남</em>에서.</h1><p>나만의 자리에 앉아, 새로운 판을 시작해 보세요.</p></div>
    <form className="auth-card" onSubmit={submit}><span className="auth-kicker">WELCOME TO RIVER</span><h2>{titles[mode]}</h2>
      {(mode === 'login' || mode === 'register' || mode === 'reset-request' || mode === 'verify') && <label>이메일<input type="email" required maxLength={254} autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="name@example.com" /></label>}
      {mode === 'register' && <label>닉네임<input required maxLength={18} autoComplete="nickname" value={nickname} onChange={e=>setNickname(e.target.value)} placeholder="테이블에서 쓸 이름" /></label>}
      {(mode === 'login' || mode === 'register' || mode === 'reset-confirm' || mode === 'verify') && <label>비밀번호<input type="password" required minLength={mode === 'login' || mode === 'verify' ? undefined : 4} maxLength={128} autoComplete={mode === 'login' || mode === 'verify' ? 'current-password' : 'new-password'} value={password} onChange={e=>setPassword(e.target.value)} placeholder={mode === 'login' || mode === 'verify' ? '비밀번호' : '4자 이상'} /></label>}
      {(mode === 'verify' || mode === 'reset-confirm') && <label>확인 코드<input required maxLength={128} value={code} onChange={e=>setCode(e.target.value)} placeholder="받은 코드를 입력해 주세요" /></label>}
      {message && <p className="auth-message" role="status">{message}</p>}{error && <p className="auth-error" role="alert">{error}</p>}
      <button className="auth-submit" disabled={busy} type="submit">{busy ? '처리 중…' : labels[mode]} <span aria-hidden="true">→</span></button>
      <div className="auth-links">{mode === 'login' ? <><button type="button" onClick={()=>navigate('register')}>회원가입</button><button type="button" onClick={()=>navigate('verify')}>이메일 확인</button><button type="button" onClick={()=>navigate('reset-request')}>비밀번호 찾기</button></> : <button type="button" onClick={()=>navigate('login')}>로그인으로 돌아가기</button>}</div>
      {mode === 'verify' && <div className="auth-resend"><button type="button" disabled={busy || !email.trim()} onClick={resend}>인증 코드 다시 받기</button></div>}
    </form>
  </section></main>;
}
