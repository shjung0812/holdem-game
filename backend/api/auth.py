"""HTTP interface for account workflows."""
import os
import time
from collections import defaultdict, deque
from threading import Lock
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from backend.services import auth
from backend.infra import auth_repository as repo

router = APIRouter(prefix='/api/auth', tags=['authentication'])
COOKIE = 'river_session'
_attempts = defaultdict(deque)
_attempts_lock = Lock()

class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)

class Registration(Credentials):
    nickname: str = Field(max_length=18)

class Email(BaseModel):
    email: str = Field(max_length=254)

class Code(BaseModel):
    code: str = Field(min_length=1, max_length=128)

class Verification(Credentials):
    code: str = Field(min_length=1, max_length=128)

class Reset(Code):
    password: str = Field(max_length=128)

def rate_limit(request: Request):
    key = request.client.host if request.client else 'unknown'
    now = time.monotonic()
    with _attempts_lock:
        # Prune idle entries so unauthenticated traffic cannot grow this indefinitely.
        for name in list(_attempts):
            if not _attempts[name] or now - _attempts[name][-1] > 300:
                del _attempts[name]
        bucket = _attempts[key]
        while bucket and now - bucket[0] > 60:
            bucket.popleft()
        if len(bucket) >= 15:
            raise HTTPException(429, '요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.')
        bucket.append(now)

def current_user(request: Request):
    user = auth.current_user(request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(401, '로그인이 필요합니다.')
    return user

def mail_action(callback, *args):
    try:
        callback(*args)
    except (OSError, RuntimeError) as exc:
        raise HTTPException(503, '메일 발송에 실패했습니다. 잠시 후 다시 시도해 주세요.') from exc

@router.post('/register', dependencies=[Depends(rate_limit)])
def register(body: Registration):
    mail_action(auth.register, body.email, body.password, body.nickname)
    return {'message':'가입 요청을 처리했습니다. 이메일 확인 코드를 확인해 주세요.'}

@router.post('/verify-email', dependencies=[Depends(rate_limit)])
def verify_email(body: Verification):
    auth.verify(body.email, body.password, body.code)
    return {'message':'이메일 확인이 완료되었습니다. 로그인해 주세요.'}

@router.post('/resend-verification', dependencies=[Depends(rate_limit)])
def resend_verification(body: Email):
    mail_action(auth.resend, body.email, 'verify')
    return {'message':'확인이 필요한 계정이라면 인증 코드를 발송했습니다.'}

@router.post('/login', dependencies=[Depends(rate_limit)])
def login(body: Credentials, response: Response):
    token, user = auth.login(body.email, body.password)
    response.set_cookie(COOKIE, token, max_age=auth.SESSION_SECONDS, httponly=True,
                        secure=os.environ.get('RIVER_APP_ENV') == 'production', samesite='lax', path='/')
    return {'user':user}

@router.get('/me')
def me(user=Depends(current_user)):
    return {'user':user}

@router.post('/logout')
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        repo.delete_session(auth.digest(token))
    response.delete_cookie(COOKIE, path='/')
    return {'ok':True}

@router.post('/password-reset/request', dependencies=[Depends(rate_limit)])
def request_reset(body: Email):
    mail_action(auth.resend, body.email, 'reset')
    return {'message':'등록된 계정이라면 비밀번호 재설정 코드를 발송했습니다.'}

@router.post('/password-reset/confirm', dependencies=[Depends(rate_limit)])
def confirm_reset(body: Reset):
    auth.reset_password(body.code, body.password)
    return {'message':'비밀번호를 변경했습니다. 다시 로그인해 주세요.'}
