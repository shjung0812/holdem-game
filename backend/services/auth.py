"""Account workflows; persistence and email delivery live in infra."""
import hashlib
import re
import secrets
import time
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from backend.infra import auth_repository as repo
from backend.infra.mail import send_code

PASSWORD = PasswordHasher()
DUMMY_HASH = PASSWORD.hash(secrets.token_urlsafe(16))
SESSION_SECONDS = 7 * 24 * 60 * 60
TOKEN_SECONDS = 15 * 60

class AuthError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def normalize_email(email):
    email = email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        raise AuthError('이메일 주소를 확인해 주세요.')
    return email

def validate_password(password):
    if len(password) < 4 or len(password) > 128:
        raise AuthError('비밀번호는 4~128자로 입력해 주세요.')

def issue_email(user, purpose):
    code = secrets.token_urlsafe(24)
    repo.issue_token(digest(code), user['id'], purpose, time.time() + TOKEN_SECONDS)
    send_code(user['email'], purpose, code)

def register(email, password, nickname):
    email = normalize_email(email)
    validate_password(password)
    nickname = nickname.strip()
    if not nickname or len(nickname) > 18:
        raise AuthError('닉네임은 1~18자로 입력해 주세요.')
    created = repo.create_user(secrets.token_hex(16), email, nickname, PASSWORD.hash(password))
    if created:
        issue_email(repo.get_user(email), 'verify')
    # Duplicate addresses get the same response; resend is a separate operation.

def resend(email, purpose):
    user = repo.get_user(normalize_email(email))
    if user and ((purpose == 'verify' and not user['verified']) or (purpose == 'reset' and user['verified'])):
        issue_email(user, purpose)

def verify(email, password, code):
    user = repo.get_user(normalize_email(email))
    try:
        valid = bool(user and PASSWORD.verify(user['password_hash'], password))
    except (VerificationError, InvalidHashError):
        valid = False
    if not valid or not repo.consume_token(digest(code.strip()), 'verify', user_id=user['id']):
        raise AuthError('인증 코드가 올바르지 않거나 만료되었습니다.')

def reset_password(code, password):
    validate_password(password)
    if not repo.consume_token(digest(code.strip()), 'reset', PASSWORD.hash(password)):
        raise AuthError('재설정 코드가 올바르지 않거나 만료되었습니다.')

def login(email, password):
    try:
        email = normalize_email(email)
    except AuthError:
        email = ''
    user = repo.get_user(email)
    try:
        PASSWORD.verify(user['password_hash'] if user else DUMMY_HASH, password)
        valid = bool(user and user['verified'])
    except (VerificationError, InvalidHashError):
        valid = False
    if not valid:
        raise AuthError('이메일, 비밀번호 또는 이메일 인증 상태를 확인해 주세요.', 401)
    token = secrets.token_urlsafe(32)
    repo.create_session(digest(token), user['id'], time.time() + SESSION_SECONDS)
    return token, {'id':user['id'], 'nickname':user['nickname']}

def current_user(token):
    return repo.session_user(digest(token)) if token else None
