import { useCallback, useEffect, useRef, useState } from 'react';
import { createRoom as createRoomRequest, getRoomState, inviteAI as inviteAIRequest, joinRoom as joinRoomRequest, sendAction, sendMessage, setAutoStart as setAutoStartRequest } from '../api/client.js';

export function useGame(user) {
  const [session, setSession] = useState(null);
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const requestSequence = useRef(0);

  useEffect(() => {
    if (!user) return;
    try {
      const saved = JSON.parse(sessionStorage.getItem('river-room') || 'null');
      if (saved?.owner === user.id) setSession(saved.session);
      else if (saved) sessionStorage.removeItem('river-room');
    } catch { sessionStorage.removeItem('river-room'); }
  }, [user?.id]);

  const refresh = useCallback(async () => {
    if (!session) return;
    const sequence = ++requestSequence.current;
    try {
      const nextSnapshot = await getRoomState(session);
      if (sequence === requestSequence.current) setSnapshot({ ...nextSnapshot, receivedAt: Date.now() });
    } catch (requestError) {
      if (sequence !== requestSequence.current) return;
      setNotice(requestError.message);
      sessionStorage.removeItem('river-room');
      setSession(null);
      setSnapshot(null);
    }
  }, [session]);

  useEffect(() => {
    if (!session) return undefined;
    let current = true;
    let timer;
    const update = async () => {
      const sequence = ++requestSequence.current;
      try {
        const nextSnapshot = await getRoomState(session);
        if (!current) return;
        if (sequence === requestSequence.current) setSnapshot({ ...nextSnapshot, receivedAt: Date.now() });
        timer = window.setTimeout(update, nextSnapshot.phase === 'revealing' ? 85 : 650);
      } catch (requestError) {
        if (!current) return;
        if (sequence !== requestSequence.current) {
          timer = window.setTimeout(update, 650);
          return;
        }
        setNotice(requestError.message);
        sessionStorage.removeItem('river-room');
        setSession(null);
        setSnapshot(null);
      }
    };
    update();

    return () => {
      current = false;
      requestSequence.current += 1;
      window.clearTimeout(timer);
    };
  }, [session]);

  const enterRoom = useCallback(async (kind, name, code) => {
    setError('');
    setNotice('');
    try {
      const nextSession = kind === 'create' || kind === 'ai'
        ? await createRoomRequest(name, kind === 'ai')
        : await joinRoomRequest(name, code);
      const roomSession = { ...nextSession, name };
      sessionStorage.setItem('river-room', JSON.stringify({ owner: user.id, session: roomSession }));
      setSession(roomSession);
    } catch (requestError) {
      setError(requestError.message);
    }
  }, [user]);

  const act = useCallback(async (action, extra) => {
    if (!session) return;
    try {
      await sendAction(session, action, extra);
      await refresh();
    } catch (requestError) {
      setNotice(requestError.message);
    }
  }, [refresh, session]);

  const message = useCallback(async text => {
    if (!session) return;
    try {
      await sendMessage(session, text);
      await refresh();
      return true;
    } catch (requestError) {
      setNotice(requestError.message);
      return false;
    }
  }, [refresh, session]);

  const inviteAI = useCallback(async () => {
    if (!session) return;
    try {
      await inviteAIRequest(session);
      await refresh();
    } catch (requestError) {
      setNotice(requestError.message);
    }
  }, [refresh, session]);

  const setAutoStart = useCallback(async enabled => {
    if (!session) return;
    try {
      await setAutoStartRequest(session, enabled);
      await refresh();
    } catch (requestError) {
      setNotice(requestError.message);
    }
  }, [refresh, session]);

  const leaveRoom = useCallback(() => {
    sessionStorage.removeItem('river-room');
    setSession(null);
    setSnapshot(null);
    setError('');
  }, []);

  const dismissNotice = useCallback(message => setNotice(typeof message === 'string' ? message : ''), []);

  return { session, snapshot, error, notice, enterRoom, act, message, inviteAI, setAutoStart, leaveRoom, dismissNotice };
}
