"""Email transport: explicit local outbox or configured SMTP."""
import os
import secrets
import smtplib
from email.message import EmailMessage
from pathlib import Path


def send_code(email, purpose, code):
    mode = os.environ.get('RIVER_MAIL_MODE', 'outbox')
    env = os.environ.get('RIVER_APP_ENV', 'development')
    subject = 'RIVER 이메일 확인' if purpose == 'verify' else 'RIVER 비밀번호 재설정'
    body = f'{subject}\n\n확인 코드: {code}\n\n15분 안에 RIVER 화면에서 입력해 주세요.\n'
    if mode == 'outbox' and env == 'development':
        directory = Path(os.environ.get('RIVER_OUTBOX_DIR', '.local-data/outbox'))
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = directory / f'{secrets.token_hex(12)}.txt'
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(f'받는 사람: {email}\n{body}')
        return
    if mode != 'smtp':
        raise RuntimeError('메일 발송 설정을 확인해 주세요.')
    host, sender = os.environ.get('RIVER_SMTP_HOST'), os.environ.get('RIVER_SMTP_FROM')
    if not host or not sender:
        raise RuntimeError('SMTP 설정을 확인해 주세요.')
    message = EmailMessage()
    message['From'], message['To'], message['Subject'] = sender, email, subject
    message.set_content(body)
    with smtplib.SMTP(host, int(os.environ.get('RIVER_SMTP_PORT', '587')), timeout=10) as smtp:
        smtp.starttls()
        if os.environ.get('RIVER_SMTP_USER'):
            smtp.login(os.environ['RIVER_SMTP_USER'], os.environ.get('RIVER_SMTP_PASSWORD', ''))
        smtp.send_message(message)
