export function buildInvitation(gameId, currentOrigin) {
  try {
    const origin = new URL(currentOrigin);
    if (!['http:', 'https:'].includes(origin.protocol) || origin.username || origin.password ||
        origin.pathname !== '/' || origin.search || origin.hash) {
      throw new Error('Invalid public origin');
    }
    const invitation = new URL('/', origin.origin);
    invitation.searchParams.set('invite', gameId);
    return { link: invitation.href, hostname: invitation.hostname };
  } catch {
    return { error: '현재 접속 주소로 초대 링크를 만들 수 없어요. HTTP 또는 HTTPS 주소로 접속해 주세요.' };
  }
}
