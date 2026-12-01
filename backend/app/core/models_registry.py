"""Import all SQLAlchemy models so Base.metadata registers every table."""

from app.modules.access.models import (  # noqa: F401
    ApiCredential,
    MembershipRole,
    Permission,
    Role,
    RolePermission,
)
from app.modules.analytics.models import ReportArtifact, ReportJob, SavedSearch  # noqa: F401
from app.modules.assets.models import (  # noqa: F401
    Asset,
    AssetTag,
    AssetTagLink,
    IngestionSource,
    SourceCredential,
    SourceHeartbeat,
)
from app.modules.audit.models import AuditLog  # noqa: F401
from app.modules.auth.models import PasswordResetToken, RefreshSession  # noqa: F401
from app.modules.behavior.models import BehaviorAnomaly, BehaviorBaseline  # noqa: F401
from app.modules.detection.models import (  # noqa: F401
    DetectionRule,
    DetectionRuleVersion,
    DetectionSuppression,
    EventMatch,
)
from app.modules.events.models import (  # noqa: F401
    EventDeduplicationKey,
    EventOutbox,
    EventProcessingStatus,
    SecurityEvent,
)
from app.modules.incidents.models import (  # noqa: F401
    Incident,
    IncidentAssignment,
    IncidentEvent,
    IncidentNote,
    IncidentTimeline,
)
from app.modules.intelligence.models import (  # noqa: F401
    IndicatorMatch,
    ThreatIndicator,
    ThreatIndicatorSource,
)
from app.modules.notifications.models import (  # noqa: F401
    Notification,
    NotificationDelivery,
    NotificationPreference,
)
from app.modules.organizations.models import Organization  # noqa: F401
from app.modules.users.models import (  # noqa: F401
    OrganizationMembership,
    User,
    UserInvitation,
)
