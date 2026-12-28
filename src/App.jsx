import { useEffect, useState } from 'react';
import GameTable from './components/GameTable.jsx';
import Lobby from './components/Lobby.jsx';
import AuthScreen from './components/AuthScreen.jsx';
import { authMe, authLogout } from './api/client.js';
import { useGame } from './hooks/useGame.js';

export default function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [authMessage, setAuthMessage] = useState('');
  const game = useGame(user);
  useEffect(() => { authMe().then(result => setUser(result.user)).catch(() => {}).finally(() => setLoading(false)); }, []);
  useEffect(() => {
    function expire() { game.leaveRoom(); setUser(null); setAuthMessage('로그인이 만료되었습니다. 다시 로그인해 주세요.'); }
    window.addEventListener('river-session-expired', expire);
    return () => window.removeEventListener('river-session-expired', expire);
  }, [game.leaveRoom]);
  async function logout() { try { await authLogout(); } catch { return; } game.leaveRoom(); setUser(null); }
  if (loading) return <main className="shell loading">로그인 상태를 확인하는 중…</main>;
  if (!user) return <AuthScreen initialMessage={authMessage} onLogin={value => { setAuthMessage(''); setUser(value); }} />;
  if (!game.session) return <main className="shell"><Lobby error={game.error} onEnter={game.enterRoom} user={user} onLogout={logout} /></main>;
  if (!game.snapshot) return <main className="shell loading">테이블에 연결하는 중…</main>;
  return <main className="shell"><GameTable notice={game.notice} onAction={game.act} onMessage={game.message} onInviteAI={game.inviteAI} onAutoStart={game.setAutoStart} onDismissNotice={game.dismissNotice} onLeave={game.leaveRoom} session={game.session} snapshot={game.snapshot} /></main>;
}
