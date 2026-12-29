export function buildInvitation(gameId, configuredOrigin, currentOrigin) {
  const configured = (configuredOrigin || '').trim();
  try {
    const origin = new URL(configured || currentOrigin);
    if (!['http:', 'https:'].includes(origin.protocol) || origin.username || origin.password ||
        origin.pathname !== '/' || origin.search || origin.hash) {
      throw new Error('Invalid public origin');
    }
    const invitation = new URL('/', origin.origin);
    invitation.searchParams.set('invite', gameId);
    return { link: invitation.href, hostname: invitation.hostname };
  } catch {
    return { error: '초대 주소 설정을 확인해 주세요. HTTP 또는 HTTPS 주소와 포트를 입력해야 해요.' };
  }
}
