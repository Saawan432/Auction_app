from __future__ import annotations

import json
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.governance import AuditLog


class AuditService:
    @staticmethod
    def log(
        db: Session,
        actor_id: Optional[str],
        action: str,
        target_type: str,
        target_id: str,
        metadata: Optional[Dict[str, Any]] = None,
        ip_address: str = "",
        commit: bool = False,
    ) -> AuditLog:
        entry = AuditLog(
            actor_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            metadata_json=json.dumps(metadata or {}),
            ip_address=ip_address[:64],
        )
        db.add(entry)
        if commit:
            db.commit()
            db.refresh(entry)
        return entry
