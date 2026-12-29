import { useEffect, useRef, useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { buildInvitation } from '../invitationUrl.js';
import { copyText } from '../copyText.js';
import './invite-dialog.css';

export default function InviteDialog({ gameId, onClose }) {
  const dialog = useRef(null);
  const linkInput = useRef(null);
  const [message, setMessage] = useState('');
  const { link, hostname, error } = buildInvitation(gameId, import.meta.env.VITE_PUBLIC_APP_ORIGIN, window.location.origin);
  const localAddress = ['localhost', '127.0.0.1', '0.0.0.0', '[::1]'].includes(hostname);

  useEffect(() => {
    if (dialog.current && !dialog.current.open) dialog.current.showModal();
  }, []);

  async function copyLink() {
    if (await copyText(link, linkInput.current)) {
      setMessage('초대 링크를 복사했어요.');
    } else {
      setMessage('주소를 길게 눌러 복사해 주세요.');
    }
  }

  return (
    <dialog ref={dialog} className="invite-dialog" aria-labelledby="invite-title" onClose={onClose}>
      <div className="invite-dialog-heading">
        <h2 id="invite-title">친구 초대</h2>
        <button type="button" onClick={() => dialog.current?.close()} aria-label="닫기">✕</button>
      </div>
      <p>링크를 보내거나 친구에게 QR 코드를 보여 주세요.</p>
      {error ? <p className="invite-warning" role="alert">{error}</p> : <>
      <QRCodeSVG value={link} size={200} marginSize={4} level="M" title="게임 초대 QR 코드" />
      <label htmlFor="invitation-link">초대 링크</label>
      <input ref={linkInput} id="invitation-link" readOnly value={link} onFocus={event => event.target.select()} />
      <button className="invite-copy" type="button" onClick={copyLink}>링크 복사</button>
      <p className="invite-feedback" role="status">{message}</p>
      {localAddress && <p className="invite-warning">이 주소는 현재 기기에서만 열 수 있어요. 다른 기기에 보내려면 같은 네트워크의 접근 가능한 주소로 접속해 주세요.</p>}
      </>}
    </dialog>
  );
}
