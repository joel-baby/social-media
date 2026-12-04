from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.auth_sessions import require_same_origin_header
from app.database import get_session
from app.models import Post, User


router = APIRouter(prefix="/posts", tags=["posts"])
DatabaseSession = Annotated[Session, Depends(get_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]
PostId = Annotated[int, Path(gt=0, le=2_147_483_647)]


class PostCreate(BaseModel):
    content: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=5000, pattern=r"^[^\x00]*$"),
    ]


class PostRead(BaseModel):
    id: int
    content: str
    user_id: int
    username: str
    created_at: datetime

    @classmethod
    def from_post(cls, post: Post, username: str) -> "PostRead":
        return cls(
            id=post.id,
            content=post.content,
            user_id=post.user_id,
            username=username,
            created_at=post.created_at,
        )


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_same_origin_header)])
def create_post(payload: PostCreate, session: DatabaseSession, user: CurrentUser) -> PostRead:
    post = Post(content=payload.content, user_id=user.id)
    session.add(post)
    session.commit()
    session.refresh(post)
    return PostRead.from_post(post, user.username)


@router.get("")
def list_posts(
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
) -> list[PostRead]:
    posts = session.execute(
        select(Post, User.username)
        .join(User, Post.user_id == User.id)
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [PostRead.from_post(post, username) for post, username in posts]


@router.get("/{post_id}")
def read_post(post_id: PostId, session: DatabaseSession) -> PostRead:
    result = session.execute(
        select(Post, User.username).join(User, Post.user_id == User.id).where(Post.id == post_id)
    ).one_or_none()
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    post, username = result
    return PostRead.from_post(post, username)


@router.delete(
    "/{post_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_same_origin_header)]
)
def delete_post(post_id: PostId, session: DatabaseSession, user: CurrentUser) -> None:
    post = session.get(Post, post_id, with_for_update=True)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    if post.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own posts."
        )
    session.delete(post)
    session.commit()
