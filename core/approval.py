"""
Approval Layer - Human-in-the-Loop Governance

This module implements the critical approval gate between Agent planning/creation
and Executor side effects. It ensures:
- Platform ban prevention through human oversight
- User trust via transparent approval workflow
- Legal/ethical safety with audit trails
- Enterprise-grade accountability

Architecture Position: Layer 3 (Command → Agent → **Approval** → Executor)
"""

import json
import psycopg2
from psycopg2 import pool
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict
from enum import Enum
import os
from logger import logger

# Import typed schemas
from core.schemas import Plan, Content, PublishResult


class ApprovalStatus(Enum):
    """Approval decision states"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


@dataclass(frozen=True)
class ApprovalDecision:
    """
    Typed approval decision - returned from approval gates
    
    This is a first-class agent output, not a side-effect.
    """
    approved: bool
    reviewer: str  # 'CLI_USER', 'API_USER', 'AUTO', etc.
    timestamp: datetime
    notes: Optional[str] = None
    approval_id: Optional[int] = None


@dataclass
class ApprovalRecord:
    """Approval record for audit trail"""
    id: Optional[int]
    run_id: str
    content_type: str  # 'plan', 'content', 'publish'
    content_preview: str
    full_content: Dict[str, Any]
    status: ApprovalStatus
    requested_at: datetime
    responded_at: Optional[datetime]
    approver: str  # User identifier or 'AUTO' for policy-based
    notes: Optional[str]
    expires_at: Optional[datetime]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for JSON serialization"""
        data = asdict(self)
        data['status'] = self.status.value
        data['requested_at'] = self.requested_at.isoformat()
        data['responded_at'] = self.responded_at.isoformat() if self.responded_at else None
        data['expires_at'] = self.expires_at.isoformat() if self.expires_at else None
        return data


class ApprovalStorage:
    """PostgreSQL-backed approval persistence with connection pooling"""
    
    def __init__(self, db_config: Optional[Dict[str, str]] = None):
        """
        Initialize PostgreSQL connection pool
        
        Args:
            db_config: Database configuration dict with keys:
                      host, port, database, user, password
                      If None, reads from environment variables
        """
        if db_config is None:
            db_config = {
                'host': os.getenv('PG_HOST', 'localhost'),
                'port': os.getenv('PG_PORT', '5432'),
                'database': os.getenv('PG_DATABASE', 'content_system'),
                'user': os.getenv('PG_USER', 'postgres'),
                'password': os.getenv('PG_PASSWORD', '')
            }
        
        self.config = db_config
        self.pool = None
        self._initialize_pool()
        self._create_schema()
    
    def _initialize_pool(self):
        """Create connection pool for efficient DB access"""
        try:
            self.pool = psycopg2.pool.SimpleConnectionPool(
                minconn=1,
                maxconn=10,
                **self.config
            )
            logger.info("PostgreSQL connection pool initialized", extra={
                'host': self.config['host'],
                'database': self.config['database']
            })
        except Exception as e:
            logger.error(f"Failed to initialize DB pool: {e}")
            raise
    
    def _create_schema(self):
        """Create approvals table if it doesn't exist"""
        schema_sql = """
        CREATE TABLE IF NOT EXISTS approvals (
            id SERIAL PRIMARY KEY,
            run_id VARCHAR(8) NOT NULL,
            content_type VARCHAR(50) NOT NULL,
            content_preview TEXT NOT NULL,
            full_content JSONB NOT NULL,
            status VARCHAR(20) NOT NULL,
            requested_at TIMESTAMP NOT NULL,
            responded_at TIMESTAMP,
            approver VARCHAR(100),
            notes TEXT,
            expires_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_approvals_run_id ON approvals(run_id);
        CREATE INDEX IF NOT EXISTS idx_approvals_status ON approvals(status);
        CREATE INDEX IF NOT EXISTS idx_approvals_requested_at ON approvals(requested_at DESC);
        """
        
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(schema_sql)
                conn.commit()
            logger.info("Approvals schema verified/created")
        except Exception as e:
            conn.rollback()
            logger.error(f"Schema creation failed: {e}")
            raise
        finally:
            self.pool.putconn(conn)
    
    def save(self, record: ApprovalRecord) -> int:
        """
        Save approval record to database
        
        Returns:
            int: Database ID of saved record
        """
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO approvals (
                        run_id, content_type, content_preview, full_content,
                        status, requested_at, responded_at, approver, notes, expires_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                """, (
                    record.run_id,
                    record.content_type,
                    record.content_preview,
                    json.dumps(record.full_content),
                    record.status.value,
                    record.requested_at,
                    record.responded_at,
                    record.approver,
                    record.notes,
                    record.expires_at
                ))
                record_id = cur.fetchone()[0]
                conn.commit()
                logger.info(f"Approval record saved: {record_id}", extra={
                    'run_id': record.run_id,
                    'content_type': record.content_type
                })
                return record_id
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save approval record: {e}")
            raise
        finally:
            self.pool.putconn(conn)
    
    def update_status(self, record_id: int, status: ApprovalStatus, 
                     approver: str, notes: Optional[str] = None):
        """Update approval status and metadata"""
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE approvals 
                    SET status = %s, 
                        responded_at = %s,
                        approver = %s,
                        notes = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                """, (status.value, datetime.utcnow(), approver, notes, record_id))
                conn.commit()
                logger.info(f"Approval {record_id} updated to {status.value}")
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to update approval status: {e}")
            raise
        finally:
            self.pool.putconn(conn)
    
    def get_by_run_id(self, run_id: str) -> List[ApprovalRecord]:
        """Retrieve all approvals for a run"""
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, run_id, content_type, content_preview, full_content,
                           status, requested_at, responded_at, approver, notes, expires_at
                    FROM approvals 
                    WHERE run_id = %s
                    ORDER BY requested_at DESC
                """, (run_id,))
                
                records = []
                for row in cur.fetchall():
                    records.append(ApprovalRecord(
                        id=row[0],
                        run_id=row[1],
                        content_type=row[2],
                        content_preview=row[3],
                        full_content=row[4],
                        status=ApprovalStatus(row[5]),
                        requested_at=row[6],
                        responded_at=row[7],
                        approver=row[8],
                        notes=row[9],
                        expires_at=row[10]
                    ))
                return records
        finally:
            self.pool.putconn(conn)
    
    def cleanup_expired(self) -> int:
        """Mark expired pending approvals as EXPIRED"""
        conn = self.pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE approvals
                    SET status = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE status = %s 
                      AND expires_at IS NOT NULL 
                      AND expires_at < %s
                    RETURNING id
                """, (ApprovalStatus.EXPIRED.value, ApprovalStatus.PENDING.value, datetime.utcnow()))
                expired_ids = [row[0] for row in cur.fetchall()]
                conn.commit()
                
                if expired_ids:
                    logger.info(f"Expired {len(expired_ids)} pending approvals")
                return len(expired_ids)
        except Exception as e:
            conn.rollback()
            logger.error(f"Cleanup failed: {e}")
            return 0
        finally:
            self.pool.putconn(conn)
    
    def close(self):
        """Close all connections in pool"""
        if self.pool:
            self.pool.closeall()
            logger.info("Approval storage closed")


# Global storage instance (lazy-initialized)
_storage: Optional[ApprovalStorage] = None


def get_storage() -> ApprovalStorage:
    """Get or create global approval storage instance"""
    global _storage
    if _storage is None:
        _storage = ApprovalStorage()
    return _storage


def generate_preview_plan(plan: Plan) -> str:
    """Generate preview for Plan object"""
    return f"""
PLAN PREVIEW
Platform: {plan.platform.value}
Content Type: {plan.content_type.value}
Should Post: {plan.should_post}
Reason: {plan.reason or 'N/A'}
Constraints: {plan.constraints}
    """.strip()


def generate_preview_content(content: Content) -> str:
    """Generate preview for Content object"""
    preview_text = content.text[:200] + '...' if len(content.text) > 200 else content.text
    return f"""
CONTENT PREVIEW
Title: {content.title}
Platform: {content.platform.value}
Content Type: {content.content_type.value}
Visual Style: {content.visual_style.value}

Text Preview:
{preview_text}

Tags: {', '.join(content.tags)}
Video Path: {content.video_path or 'N/A'}
Duration: {content.duration or 'N/A'}s
    """.strip()


def generate_preview(content: Any, content_type: str) -> str:
    """
    Generate human-readable preview of typed content for approval UI
    
    Args:
        content: Typed object (Plan, Content, or dict for legacy)
        content_type: 'plan', 'content', or 'publish'
    
    Returns:
        str: Formatted preview text
    """
    # Handle typed objects
    if isinstance(content, Plan):
        return generate_preview_plan(content)
    elif isinstance(content, Content):
        return generate_preview_content(content)
    
    # Legacy dict handling
    if content_type == 'plan':
        return f"""
PLAN PREVIEW
Platform: {content.get('platform', 'unknown')}
Content Type: {content.get('content_type', 'unknown')}
Should Post: {content.get('should_post', False)}
Reason: {content.get('reason', 'N/A')}
        """.strip()
    
    if content_type == 'content':
        preview_text = content.get('text', '')[:200]
        if len(content.get('text', '')) > 200:
            preview_text += '...'
        return f"""
CONTENT PREVIEW
Title: {content.get('title', 'Untitled')}
Platform: {content.get('platform', 'unknown')}

Text Preview:
{preview_text}

Tags: {', '.join(content.get('tags', []))}
        """.strip()
    
    if content_type == 'publish':
        return f"""
PUBLISH PREVIEW
Platform: {content.get('platform', 'unknown')}
Title: {content.get('title', 'Untitled')}
Visibility: {content.get('privacy', 'public')}
Scheduled: {content.get('publish_time', 'immediate')}
        """.strip()
    
    return json.dumps(content, indent=2)[:300]


def request_approval_plan(plan: Plan, run_id: str, mode: str = 'interactive') -> ApprovalDecision:
    """
    Approval gate for Plan objects
    
    Args:
        plan: Typed Plan object from PlannerAgent
        run_id: Unique run identifier
        mode: 'interactive' or 'api'
    
    Returns:
        ApprovalDecision: Typed approval result
    """
    return _request_approval_typed(plan, 'plan', run_id, mode)


def request_approval_content(content: Content, run_id: str, mode: str = 'interactive') -> ApprovalDecision:
    """
    Approval gate for Content objects
    
    Args:
        content: Typed Content object from CreatorAgent
        run_id: Unique run identifier
        mode: 'interactive' or 'api'
    
    Returns:
        ApprovalDecision: Typed approval result
    """
    return _request_approval_typed(content, 'content', run_id, mode)


def _request_approval_typed(
    content: Any,  # Plan or Content
    content_type: str,
    run_id: str,
    mode: str = 'interactive',
    timeout_minutes: int = 60
) -> ApprovalDecision:
    """
    Core approval function for typed objects
    
    Args:
        content: Typed object (Plan or Content)
        content_type: Type identifier for logging
        run_id: Unique run identifier
        mode: 'interactive' or 'api'
        timeout_minutes: Approval expiry time
    
    Returns:
        ApprovalDecision: Typed decision object
    """
    storage = get_storage()
    storage.cleanup_expired()
    
    # Generate preview from typed object
    preview = generate_preview(content, content_type)
    
    # Convert to dict for storage (temporary until we add JSON serialization)
    if isinstance(content, Plan):
        content_dict = {
            'should_post': content.should_post,
            'content_type': content.content_type.value,
            'platform': content.platform.value,
            'reason': content.reason,
            'constraints': content.constraints
        }
    elif isinstance(content, Content):
        content_dict = {
            'title': content.title,
            'text': content.text,
            'platform': content.platform.value,
            'content_type': content.content_type.value,
            'visual_style': content.visual_style.value,
            'tags': content.tags,
            'video_path': content.video_path
        }
    else:
        content_dict = {}
    
    # Create approval record
    record = ApprovalRecord(
        id=None,
        run_id=run_id,
        content_type=content_type,
        content_preview=preview,
        full_content=content_dict,
        status=ApprovalStatus.PENDING,
        requested_at=datetime.utcnow(),
        responded_at=None,
        approver=None,
        notes=None,
        expires_at=datetime.utcnow() + timedelta(minutes=timeout_minutes) if timeout_minutes > 0 else None
    )
    
    record_id = storage.save(record)
    
    logger.info(f"Approval requested for {content_type}", extra={
        'run_id': run_id,
        'approval_id': record_id,
        'mode': mode
    })
    
    if mode == 'interactive':
        # CLI-based approval
        print("\n" + "="*60)
        print(f"APPROVAL REQUIRED (ID: {record_id})")
        print("="*60)
        print(preview)
        print("\n" + "-"*60)
        
        while True:
            response = input("\nApprove? [y/n/v(iew full)]: ").lower().strip()
            
            if response == 'v':
                print("\n" + json.dumps(content_dict, indent=2))
                continue
            elif response == 'y':
                storage.update_status(record_id, ApprovalStatus.APPROVED, 'CLI_USER', 'Approved via interactive prompt')
                print("[APPROVED] Proceeding to execution")
                logger.info(f"Approval {record_id} granted", extra={'run_id': run_id})
                
                return ApprovalDecision(
                    approved=True,
                    reviewer='CLI_USER',
                    timestamp=datetime.utcnow(),
                    notes='Approved via interactive prompt',
                    approval_id=record_id
                )
            elif response == 'n':
                notes = input("Rejection reason (optional): ").strip()
                storage.update_status(record_id, ApprovalStatus.REJECTED, 'CLI_USER', notes or 'Rejected via interactive prompt')
                print("[REJECTED] Execution cancelled")
                logger.warning(f"Approval {record_id} rejected", extra={'run_id': run_id, 'reason': notes})
                
                return ApprovalDecision(
                    approved=False,
                    reviewer='CLI_USER',
                    timestamp=datetime.utcnow(),
                    notes=notes or 'Rejected via interactive prompt',
                    approval_id=record_id
                )
            else:
                print("Invalid input. Please enter 'y', 'n', or 'v'")
    
    elif mode == 'api':
        print(f"\n⏳ Approval pending (ID: {record_id}). Check approval dashboard.")
        print(f"Expires in {timeout_minutes} minutes")
        logger.info(f"Approval {record_id} waiting for external decision")
        
        return ApprovalDecision(
            approved=False,
            reviewer='API_PENDING',
            timestamp=datetime.utcnow(),
            notes=f'Awaiting external approval (expires in {timeout_minutes}min)',
            approval_id=record_id
        )
    
    else:
        raise ValueError(f"Invalid approval mode: {mode}")


def require_approval(
    content: Dict[str, Any],
    content_type: str,
    run_id: str,
    mode: str = 'interactive',
    timeout_minutes: int = 60
) -> bool:
    """
    LEGACY approval function - supports dict-based calls
    
    DEPRECATED: Use request_approval_plan() or request_approval_content() instead
    
    This function exists for backward compatibility with orchestrator.
    It will be removed in Phase 5 when orchestrator is fully typed.
    
    Args:
        content: Full content dict from agent (plan/content/publish data)
        content_type: Type of content ('plan', 'content', 'publish')
        run_id: Unique run identifier for audit trail
        mode: 'interactive' (CLI prompt) or 'api' (external approval needed)
        timeout_minutes: How long approval is valid before expiring
    
    Returns:
        bool: True if approved, False if rejected/expir
        """.strip()
    
    if content_type == 'publish':
        return f"""
PUBLISH PREVIEW
Platform: {content.get('platform', 'unknown')}
Title: {content.get('title', 'Untitled')}
Visibility: {content.get('privacy', 'public')}
Scheduled: {content.get('publish_time', 'immediate')}
        """.strip()
    
    return json.dumps(content, indent=2)[:300]


def require_approval(
    content: Dict[str, Any],
    content_type: str,
    run_id: str,
    mode: str = 'interactive',
    timeout_minutes: int = 60
) -> bool:
    """
    LEGACY approval function - supports dict-based calls
    
    DEPRECATED: Use request_approval_plan() or request_approval_content() instead
    
    This function exists for backward compatibility with orchestrator.
    It will be removed in Phase 5 when orchestrator is fully typed.
    
    Primary approval function - the gate between agents and executors
    
    This is THE critical function that enforces human-in-the-loop control.
    
    Args:
        content: Full content dict from agent (plan/content/publish data)
        content_type: Type of content ('plan', 'content', 'publish')
        run_id: Unique run identifier for audit trail
        mode: 'interactive' (CLI prompt) or 'api' (external approval needed)
        timeout_minutes: How long approval is valid before expiring
    
    Returns:
        bool: True if approved, False if rejected/expired
    
    Raises:
        ValueError: If mode is invalid or content is malformed
    """
    storage = get_storage()
    
    # Cleanup expired approvals first
    storage.cleanup_expired()
    
    # Generate preview
    preview = generate_preview(content, content_type)
    
    # Create approval record
    record = ApprovalRecord(
        id=None,
        run_id=run_id,
        content_type=content_type,
        content_preview=preview,
        full_content=content,
        status=ApprovalStatus.PENDING,
        requested_at=datetime.utcnow(),
        responded_at=None,
        approver=None,
        notes=None,
        expires_at=datetime.utcnow() + timedelta(minutes=timeout_minutes) if timeout_minutes > 0 else None
    )
    
    # Save to database
    record_id = storage.save(record)
    
    logger.info(f"Approval requested for {content_type}", extra={
        'run_id': run_id,
        'approval_id': record_id,
        'mode': mode
    })
    
    if mode == 'interactive':
        # CLI-based approval
        print("\n" + "="*60)
        print(f"APPROVAL REQUIRED (ID: {record_id})")
        print("="*60)
        print(preview)
        print("\n" + "-"*60)
        print("Full content:")
        print(json.dumps(content, indent=2))
        print("-"*60)
        
        while True:
            response = input("\nApprove? [y/n/v(iew full)]: ").lower().strip()
            
            if response == 'v':
                print("\n" + json.dumps(content, indent=2))
                continue
            elif response == 'y':
                storage.update_status(record_id, ApprovalStatus.APPROVED, 'CLI_USER', 'Approved via interactive prompt')
                print("[APPROVED] Proceeding to execution")
                logger.info(f"Approval {record_id} granted", extra={'run_id': run_id})
                return True
            elif response == 'n':
                notes = input("Rejection reason (optional): ").strip()
                storage.update_status(record_id, ApprovalStatus.REJECTED, 'CLI_USER', notes or 'Rejected via interactive prompt')
                print("[REJECTED] Execution cancelled")
                logger.warning(f"Approval {record_id} rejected", extra={'run_id': run_id, 'reason': notes})
                return False
            else:
                print("Invalid input. Please enter 'y', 'n', or 'v'")
    
    elif mode == 'api':
        # External approval needed (e.g., web dashboard, Slack bot)
        print(f"\n⏳ Approval pending (ID: {record_id}). Check approval dashboard.")
        print(f"Expires in {timeout_minutes} minutes")
        logger.info(f"Approval {record_id} waiting for external decision")
        
        # In real implementation, would poll database or use webhooks
        # For now, return False to prevent automatic execution
        return False
    
    else:
        raise ValueError(f"Invalid approval mode: {mode}. Use 'interactive' or 'api'")


def get_approval_history(run_id: str) -> List[Dict[str, Any]]:
    """
    Retrieve approval history for a run
    
    Args:
        run_id: Run identifier
    
    Returns:
        List of approval records as dicts
    """
    storage = get_storage()
    records = storage.get_by_run_id(run_id)
    return [record.to_dict() for record in records]


# Context manager for proper cleanup
class ApprovalContext:
    """Context manager for approval storage lifecycle"""
    
    def __enter__(self):
        return get_storage()
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        global _storage
        if _storage:
            _storage.close()
            _storage = None
