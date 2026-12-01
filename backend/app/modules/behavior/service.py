from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.behavior.models import BehaviorAnomaly, BehaviorBaseline
from app.modules.events.models import SecurityEvent


class BehaviorService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def evaluate_event(self, event: SecurityEvent) -> list[BehaviorAnomaly]:
        anomalies: list[BehaviorAnomaly] = []

        # 1. Track known source IPs per actor (with cold-start protection)
        if event.actor and event.source_ip and event.event_category == "authentication":
            baseline = (
                await self.db.execute(
                    select(BehaviorBaseline).where(
                        BehaviorBaseline.organization_id == event.organization_id,
                        BehaviorBaseline.entity_type == "user",
                        BehaviorBaseline.entity_id == event.actor,
                        BehaviorBaseline.metric_name == "known_source_ips",
                    )
                )
            ).scalar_one_or_none()

            if baseline is None:
                baseline = BehaviorBaseline(
                    organization_id=event.organization_id,
                    entity_type="user",
                    entity_id=event.actor,
                    metric_name="known_source_ips",
                    sample_count=1,
                    known_values={"ips": [event.source_ip]},
                )
                self.db.add(baseline)
                await self.db.flush()
            else:
                ips: list[str] = list((baseline.known_values or {}).get("ips", []))
                baseline.sample_count += 1
                if event.source_ip not in ips:
                    if baseline.sample_count >= 4:
                        anomaly = BehaviorAnomaly(
                            organization_id=event.organization_id,
                            entity_type="user",
                            entity_id=event.actor,
                            anomaly_type="new_source_ip",
                            score=0.72,
                            observed_value=event.source_ip,
                            expected_range=", ".join(ips[:5]),
                            explanation=(
                                f"Actor '{event.actor}' authenticated from previously unseen IP "
                                f"{event.source_ip} after {baseline.sample_count - 1} baseline events."
                            ),
                            event_id=event.id,
                        )
                        self.db.add(anomaly)
                        anomalies.append(anomaly)
                    ips.append(event.source_ip)
                    baseline.known_values = {"ips": ips[-20:]}

        return anomalies
