import { useEffect, useRef, useState } from 'react';
import './table-chat.css';

export default function TableChat({ messages, onSend }) {
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [open, setOpen] = useState(() => window.matchMedia('(min-width: 761px)').matches);
  const messagesRef = useRef(null);
  const nearBottom = useRef(true);
  const latestMessage = messages[messages.length - 1];

  useEffect(() => {
    const container = messagesRef.current;
    if (container && nearBottom.current) container.scrollTop = container.scrollHeight;
  }, [open, messages.length, latestMessage?.name, latestMessage?.text]);

  function trackScroll(event) {
    const container = event.currentTarget;
    nearBottom.current = container.scrollHeight - container.scrollTop - container.clientHeight < 32;
  }

  async function submit(event) {
    event.preventDefault();
    const message = text.trim();
    if (!message || sending) return;
    setSending(true);
    try {
      const sent = await onSend(message);
      if (sent) {
        setText('');
        nearBottom.current = true;
        if (messagesRef.current) messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
      }
    } finally {
      setSending(false);
    }
  }

  return (
    <section className={`table-chat ${open ? 'is-open' : ''}`} aria-label="테이블 채팅">
      <div className="chat-header">
        <div><strong>테이블 대화</strong><span>참가자 모두에게 공개됩니다</span></div>
        <button className="chat-toggle" type="button" aria-expanded={open} aria-controls="chat-panel" onClick={() => setOpen(!open)}>{open ? '접기' : '대화 열기'}</button>
      </div>
      <div className="chat-content" id="chat-panel" hidden={!open}>
        <div className="chat-mobile-header"><strong>테이블 대화</strong><button type="button" onClick={() => setOpen(false)} aria-label="채팅 닫기">닫기</button></div>
        <div className="chat-messages" aria-live="polite" ref={messagesRef} onScroll={trackScroll} tabIndex={0} aria-label="채팅 내역">
          {messages.length === 0 && <span className="chat-empty">첫 메시지를 보내보세요.</span>}
          {messages.map((message, index) => (
            <div className="chat-message" key={index}>
              <span className={`chat-avatar ${message.ai ? 'ai' : ''}`} aria-hidden="true">{Array.from(message.name)[0]}</span>
              <p><b>{message.name}{message.ai && !/\bAI\s*$/i.test(message.name) && <small>AI</small>}</b><span>{message.text}</span></p>
            </div>
          ))}
        </div>
        <form className="chat-form" onSubmit={submit}>
          <input aria-label="채팅 메시지" placeholder="메시지 입력" maxLength={240} value={text} onChange={event => setText(event.target.value)} />
          <button type="submit" disabled={sending || !text.trim()}>보내기</button>
        </form>
      </div>
    </section>
  );
}
