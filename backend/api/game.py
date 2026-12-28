from typing import Any
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from backend.services import game
from backend.api.auth import current_user

router = APIRouter(prefix='/api', tags=['game'])


class Create(BaseModel):
    name: str = Field(max_length=100)
    ai: bool = False


class Join(BaseModel):
    name: str = Field(max_length=100)
    code: str


class Action(BaseModel):
    code: str
    id: str
    action: str
    amount: int | None = None
    handNumber: int | None = None
    turnVersion: int | None = None


class Message(BaseModel):
    code: str
    id: str
    text: str = Field(max_length=240)


class InviteAI(BaseModel):
    code: str
    id: str


class AutoStart(BaseModel):
    code: str
    id: str
    enabled: bool = Field(strict=True)


@router.post('/create')
async def create(body: Create, user=Depends(current_user)):
    return await game.create_room(user['nickname'], body.ai, user['id'])


@router.post('/join')
async def join(body: Join, user=Depends(current_user)):
    return await game.join_room(body.code, user['nickname'], user['id'])


@router.post('/ai/invite')
async def invite_ai(body: InviteAI, user=Depends(current_user)):
    return await game.invite_ai(body.code, body.id, user['id'])


@router.post('/settings/auto-start')
async def auto_start(body: AutoStart, user=Depends(current_user)):
    return await game.set_auto_start(body.code, body.id, body.enabled, user['id'])


@router.get('/state')
async def state(code: str, id: str, user=Depends(current_user)) -> dict[str, Any]:
    return await game.get_state(code, id, user['id'])


@router.post('/action')
async def action(body: Action, user=Depends(current_user)):
    return await game.take_action(body.code, body.id, body.action, body.amount, body.handNumber, body.turnVersion, user['id'])


@router.post('/chat')
async def message(body: Message, user=Depends(current_user)):
    return await game.send_message(body.code, body.id, body.text, user['id'])
