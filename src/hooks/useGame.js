import { useCallback, useEffect, useRef, useState } from 'react';
import { closeGame, createRoom as createRoomRequest, getRoomState, inviteAI as inviteAIRequest, joinInvitation as joinInvitationRequest, joinRoom as joinRoomRequest, lastGame, leaveGame, resumeGame, sendAction, sendMessage, setAutoStart as setAutoStartRequest } from '../api/client.js';

export function useGame(user) {
  const [session, setSession] = useState(null);
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [reconnecting, setReconnecting] = useState(false);
  const [resumeCandidate, setResumeCandidate] = useState(null);
  const [resumeCheckedFor, setResumeCheckedFor] = useState(null);
  const requestSequence = useRef(0);
  const resumeQuerySequence = useRef(0);

  useEffect(() => {
    if (!user) { setResumeCandidate(null); setResumeCheckedFor(null); return undefined; }
    let active = true;
    const sequence = ++resumeQuerySequence.current;
    if (new URLSearchParams(window.location.search).has('invite')) {
      setResumeCandidate(null);
      setResumeCheckedFor(user.id);
      return () => { active = false; };
    }
    const restoreLocalSession = () => {
      try {
        const saved = JSON.parse(sessionStorage.getItem('river-room') || 'null');
        if (saved?.owner === user.id) setSession(saved.session);
        else if (saved) sessionStorage.removeItem('river-room');
      } catch { sessionStorage.removeItem('river-room'); }
    };
    lastGame().then(result => {
      if (!active || sequence !== resumeQuerySequence.current) return;
      setResumeCheckedFor(user.id);
      if (result.enabled) {
        sessionStorage.removeItem('river-room');
        setResumeCandidate(result.game);
        return;
      }
      restoreLocalSession();
    }).catch(requestError => {
      if (active && sequence === resumeQuerySequence.current) {
        setResumeCheckedFor(user.id);
        restoreLocalSession();
        if (requestError.status !== 404) setError(requestError.message);
      }
    });
    return () => { active = false; };
  }, [user?.id]);

  const handleMissingRoom = useCallback(async message => {
    const sequence = ++resumeQuerySequence.current;
    requestSequence.current += 1;
    sessionStorage.removeItem('river-room');
    setSession(null);
    setSnapshot(null);
    setReconnecting(false);
    setError(message);
    setResumeCheckedFor(null);
    try {
      const result = await lastGame();
      if (sequence === resumeQuerySequence.current && result.enabled && result.game) {
        setResumeCandidate(result.game);
        setError('');
      }
    } catch {
      // Keep the original room error and allow the user to return to the lobby.
    } finally {
      if (sequence === resumeQuerySequence.current) setResumeCheckedFor(user?.id || null);
    }
  }, [user?.id]);

  const refresh = useCallback(async () => {
    if (!session) return;
    const sequence = ++requestSequence.current;
    try {
      const nextSnapshot = await getRoomState(session);
      if (sequence === requestSequence.current) {
        setSnapshot({ ...nextSnapshot, receivedAt: Date.now() });
        setReconnecting(false);
      }
    } catch (requestError) {
      if (sequence !== requestSequence.current) return;
      if (requestError.status === 404) {
        await handleMissingRoom(requestError.message);
      } else {
        setReconnecting(true);
      }
    }
  }, [session, handleMissingRoom]);

  useEffect(() => {
    if (!session) return undefined;
    let current = true;
    let timer;
    const update = async () => {
      const sequence = ++requestSequence.current;
      try {
        const nextSnapshot = await getRoomState(session);
        if (!current) return;
        if (sequence === requestSequence.current) {
          setSnapshot({ ...nextSnapshot, receivedAt: Date.now() });
          setReconnecting(false);
        }
        timer = window.setTimeout(update, nextSnapshot.phase === 'revealing' ? 85 : 650);
      } catch (requestError) {
        if (!current) return;
        if (sequence !== requestSequence.current) {
          timer = window.setTimeout(update, 650);
          return;
        }
        if (requestError.status === 404) {
          await handleMissingRoom(requestError.message);
        } else {
          setReconnecting(true);
          timer = window.setTimeout(update, 2000);
        }
      }
    };
    update();

    return () => {
      current = false;
      requestSequence.current += 1;
      window.clearTimeout(timer);
    };
  }, [session, handleMissingRoom]);

  useEffect(() => {
    if (!session) return undefined;
    const onVisibilityChange = () => {
      setReconnecting(true);
      if (document.visibilityState === 'visible') refresh();
    };
    document.addEventListener('visibilitychange', onVisibilityChange);
    return () => document.removeEventListener('visibilitychange', onVisibilityChange);
  }, [session, refresh]);

  const enterRoom = useCallback(async (kind, name, code, showHandProbabilities = false) => {
    resumeQuerySequence.current += 1;
    setError('');
    setNotice('');
    try {
      const nextSession = kind === 'create' || kind === 'ai'
        ? await createRoomRequest(name, kind === 'ai', showHandProbabilities)
        : await joinRoomRequest(name, code);
      const roomSession = { ...nextSession, name };
      sessionStorage.setItem('river-room', JSON.stringify({ owner: user.id, session: roomSession }));
      setSession(roomSession);
      setResumeCandidate(null);
      return true;
    } catch (requestError) {
      setError(requestError.message);
      return false;
    }
  }, [user]);

  const joinInvitation = useCallback(async gameId => {
    if (!user) return false;
    resumeQuerySequence.current += 1;
    setError('');
    try {
      const nextSession = await joinInvitationRequest(gameId);
      const roomSession = { ...nextSession, name: user.nickname };
      sessionStorage.setItem('river-room', JSON.stringify({ owner: user.id, session: roomSession }));
      setResumeCandidate(null);
      setSession(roomSession);
      return true;
    } catch (requestError) {
      setError(requestError.message);
      return false;
    }
  }, [user]);

  const resume = useCallback(async () => {
    if (!resumeCandidate || !user) return;
    try {
      const nextSession = await resumeGame(resumeCandidate.gameId);
      const roomSession = { ...nextSession, name: user.nickname };
      sessionStorage.setItem('river-room', JSON.stringify({ owner: user.id, session: roomSession }));
      setResumeCandidate(null);
      setSession(roomSession);
      setError('');
    } catch (requestError) {
      setError(requestError.message);
    }
  }, [resumeCandidate, user]);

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
    resumeQuerySequence.current += 1;
    requestSequence.current += 1;
    sessionStorage.removeItem('river-room');
    setSession(null);
    setSnapshot(null);
    setError('');
    setReconnecting(false);
  }, []);

  const leave = useCallback(async () => {
    if (!session) return;
    try {
      await leaveGame(session);
      leaveRoom();
    } catch (requestError) {
      if (requestError.status === 404) leaveRoom();
      else setNotice(requestError.message);
    }
  }, [session, leaveRoom]);

  const close = useCallback(async () => {
    if (!session) return;
    try {
      await closeGame(session);
      await refresh();
    } catch (requestError) {
      setNotice(requestError.message);
    }
  }, [session, refresh]);

  const dismissNotice = useCallback(message => setNotice(typeof message === 'string' ? message : ''), []);

  return { session, snapshot, error, clearError: () => setError(''), notice, reconnecting, resumeCandidate, checkingResume: Boolean(user && !session && resumeCheckedFor !== user.id), resume, dismissResume: () => setResumeCandidate(null), joinInvitation, enterRoom, act, message, inviteAI, setAutoStart, leaveRoom, leave, close, dismissNotice };
}
