"""Import every table model so SQLModel.metadata is complete."""

from app.core.admin_config import LfdConfig, LfdConfigHistory
from app.core.analytics import LfdEvents
from app.features.accounts.models import User
from app.features.content.models import KnowledgeBit, QuizBitFeedback
from app.features.knowledge_graph.node_models import (
    KnowledgeEdge,
    KnowledgeNode,
    KnowledgeRequest,
    KnowledgeRequestNode,
)
from app.features.node_image.pack_models import KnowledgePackImage
from app.features.platform.models import (
    GenerationJobWatcher,
    LfdJobs,
    WorkerHeartbeat,
)
from app.features.ranking.models import CronRun, RankingConfig
from app.features.reviews.models import UserPackReview
from app.features.user_events.models import UserTopicEvent


def register_models() -> None:
    _ = (
        User,
        GenerationJobWatcher,
        LfdJobs,
        WorkerHeartbeat,
        KnowledgeNode,
        KnowledgeEdge,
        KnowledgeRequest,
        KnowledgeRequestNode,
        KnowledgeBit,
        QuizBitFeedback,
        KnowledgePackImage,
        UserTopicEvent,
        UserPackReview,
        CronRun,
        RankingConfig,
        LfdConfig,
        LfdConfigHistory,
        LfdEvents,
    )
