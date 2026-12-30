import { useEffect, useState } from 'react';
import GameTable from './components/GameTable.jsx';
import Lobby from './components/Lobby.jsx';
import AuthScreen from './components/AuthScreen.jsx';
import InvitationPage from './components/InvitationPage.jsx';
import ResumePage from './components/ResumePage.jsx';
import { authMe, authLogout } from './api/client.js';
import { useGame } from './hooks/useGame.js';

export default function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [authMessage, setAuthMessage] = useState('');
  const [invitation, setInvitation] = useState(() => new URLSearchParams(window.location.search).get('invite'));
  const [joiningInvitation, setJoiningInvitation] = useState(false);
  const [resuming, setResuming] = useState(false);
  const game = useGame(user);
  useEffect(() => { authMe().then(result => setUser(result.user)).catch(() => {}).finally(() => setLoading(false)); }, []);
  useEffect(() => {
    function expire() { game.leaveRoom(); setUser(null); setAuthMessage('로그인이 만료되었습니다. 다시 로그인해 주세요.'); }
    window.addEventListener('river-session-expired', expire);
    return () => window.removeEventListener('river-session-expired', expire);
  }, [game.leaveRoom]);
  async function logout() { try { await authLogout(); } catch { return; } game.leaveRoom(); setUser(null); }
  function clearInvitation() {
    const url = new URL(window.location.href);
    url.searchParams.delete('invite');
    window.history.replaceState(window.history.state, '', url);
    setInvitation(null);
  }
  async function joinInvitation() {
    if (joiningInvitation || !/^[0-9a-f]{32}$/.test(invitation || '')) return;
    setJoiningInvitation(true);
    try {
      if (await game.joinInvitation(invitation)) clearInvitation();
    } finally {
      setJoiningInvitation(false);
    }
  }
  async function resumeGame() {
    if (resuming) return;
    setResuming(true);
    game.clearError();
    try { await game.resume(); } finally { setResuming(false); }
  }
  if (loading) return <main className="shell loading">로그인 상태를 확인하는 중…</main>;
  if (!user) return <AuthScreen initialMessage={authMessage} onLogin={value => { setAuthMessage(''); setUser(value); }} />;
  if (!game.session && invitation !== null) return <InvitationPage
    valid={/^[0-9a-f]{32}$/.test(invitation)} joining={joiningInvitation} error={game.error}
    onJoin={joinInvitation} onDecline={() => { game.clearError(); clearInvitation(); }} />;
  if (!game.session && game.checkingResume) return <main className="shell loading" role="status">이전 게임을 확인하는 중…</main>;
  if (!game.session && game.resumeCandidate) return <ResumePage
    code={game.resumeCandidate.code} resuming={resuming} error={game.error} onResume={resumeGame}
    onDismiss={() => { game.clearError(); game.dismissResume(); }} />;
  if (!game.session) return <main className="shell">
    <Lobby error={invitation === null ? game.error : ''} onEnter={async (...args) => { if (await game.enterRoom(...args)) clearInvitation(); }} user={user} onLogout={logout} />
  </main>;
  if (!game.snapshot) return <main className="shell loading" role="status">{game.reconnecting ? '서버에 다시 연결하고 있습니다…' : '테이블에 연결하는 중…'}</main>;
  return <main className="shell"><GameTable notice={game.notice} reconnecting={game.reconnecting} onAction={game.act} onMessage={game.message} onInviteAI={game.inviteAI} onAutoStart={game.setAutoStart} onDismissNotice={game.dismissNotice} onLeave={game.leave} onClose={game.close} session={game.session} snapshot={game.snapshot} /></main>;
}
