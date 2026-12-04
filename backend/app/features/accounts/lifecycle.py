"""Delete a user's data or the whole account (shared account spec, Backend).

The knowledge graph is shared, so nodes, edges, bits and images stay. What the
user made for themselves goes: reviews, topic events, quiz feedback, job
watches and focus requests. Generation jobs and LLM usage are kept for cost
accounting but no longer point at the user once the account is gone.
"""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import delete, update
from sqlmodel import Session, select

from app.features.accounts.models import User
from app.features.content.models import QuizBitFeedback
from app.features.knowledge_graph.node_models import KnowledgeRequest, KnowledgeRequestNode
from app.features.platform.models import GenerationJob, GenerationJobWatcher, LlmUsage
from app.features.reviews.models import UserPackReview
from app.features.user_events.models import UserTopicEvent

logger = logging.getLogger(__name__)


def delete_user_data(session: Session, user_id: UUID) -> None:
    """Remove everything the user created for themselves; keep the account."""
    request_ids = select(KnowledgeRequest.id).where(KnowledgeRequest.user_id == user_id)
    session.exec(delete(KnowledgeRequestNode).where(KnowledgeRequestNode.request_id.in_(request_ids)))
    session.exec(delete(KnowledgeRequest).where(KnowledgeRequest.user_id == user_id))
    for model in (UserPackReview, UserTopicEvent, QuizBitFeedback, GenerationJobWatcher):
        session.exec(delete(model).where(model.user_id == user_id))


def delete_account(session: Session, user: User) -> None:
    """Delete the user's rows and the user; the caller then deletes the Firebase user."""
    delete_user_data(session, user.id)
    # The idempotency key is per user; clearing it keeps the system-wide unique index valid.
    session.exec(
        update(GenerationJob)
        .where(GenerationJob.user_id == user.id)
        .values(user_id=None, idempotency_key=None)
    )
    session.exec(update(LlmUsage).where(LlmUsage.user_id == user.id).values(user_id=None))
    session.delete(user)


def delete_firebase_user(uid: str) -> None:
    """Best effort: the app rows are already gone, so a failure is only logged."""
    from app.features.accounts.firebase_auth import firebase_admin_auth

    try:
        firebase_admin_auth().delete_user(uid)
    except Exception as exc:  # noqa: BLE001 - already-deleted users are fine too
        if type(exc).__name__ != "UserNotFoundError":
            logger.warning("Could not delete Firebase user %s: %s", uid, exc)
