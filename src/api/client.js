async function request(url, payload) {
  const response = await fetch(url, {
    method: payload ? 'POST' : 'GET',
    headers: payload ? { 'content-type': 'application/json', 'x-river-request': '1' } : undefined,
    body: payload ? JSON.stringify(payload) : undefined,
  });
  const result = await response.json();
  if (response.status === 401 && !url.startsWith('/api/auth/')) window.dispatchEvent(new Event('river-session-expired'));
  if (!response.ok) {
    const error = new Error(result.error || '요청을 처리하지 못했습니다.');
    error.status = response.status;
    throw error;
  }
  return result;
}

export const createRoom = (name, ai = false, showHandProbabilities = false) => request('/api/create', { name, ai, showHandProbabilities });
export const joinRoom = (name, code) => request('/api/join', { name, code });
export const joinInvitation = gameId => request('/api/games/join-invitation', { gameId });
export const lastGame = () => request('/api/games/last');
export const resumeGame = gameId => request('/api/games/resume', { gameId });
export const leaveGame = session => request('/api/games/leave', session);
export const closeGame = session => request('/api/games/close', session);
export const getRoomState = ({ code, id }) =>
  request(`/api/state?code=${encodeURIComponent(code)}&id=${encodeURIComponent(id)}`);
export const sendAction = (session, action, extra = {}) =>
  request('/api/action', { ...session, action, ...extra });

export const sendMessage = (session, text) => request('/api/chat', { ...session, text });
export const inviteAI = session => request('/api/ai/invite', session);
export const setAutoStart = (session, enabled) => request('/api/settings/auto-start', { ...session, enabled });

export const authMe = () => request('/api/auth/me');
export const authLogin = (email, password) => request('/api/auth/login', { email, password });
export const authRegister = (email, password, nickname) => request('/api/auth/register', { email, password, nickname });
export const authResetRequest = email => request('/api/auth/password-reset/request', { email });
export const authResetConfirm = (code, password) => request('/api/auth/password-reset/confirm', { code, password });
export const authLogout = () => request('/api/auth/logout', {});
