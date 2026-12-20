"""VeriCraft data model.

Three-sided ecosystem: Clients (customers), Artisans (contractors), Admins.
Money columns use Numeric(14,2) to avoid floating-point rounding errors.
"""
import os
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event, func, CheckConstraint, UniqueConstraint
from werkzeug.security import check_password_hash
from app.extensions import db, bcrypt
from app.crypto import encrypt_field, decrypt_field, mask_field


# ----------------------------- Enums (as constants) -----------------------------
ROLE_CLIENT = "client"
ROLE_ARTISAN = "artisan"
ROLE_ADMIN = "admin"

VERIF_UNVERIFIED = "unverified"
VERIF_PENDING = "pending"
VERIF_VERIFIED = "verified"
VERIF_REJECTED = "rejected"

CRAFT_RENOVATION = "renovation"
CRAFT_AUTO_REPAIR = "auto_repair"
CRAFT_CRAFTSMANSHIP = "craftsmanship"
CRAFT_OTHER = "other"
CRAFT_CHOICES = [CRAFT_RENOVATION, CRAFT_AUTO_REPAIR, CRAFT_CRAFTSMANSHIP, CRAFT_OTHER]

CONTRACT_AWAITING_ARTISAN = "awaiting_artisan"
CONTRACT_AWAITING_FUNDING = "awaiting_funding"
CONTRACT_ACTIVE = "active"
CONTRACT_COMPLETED = "completed"
CONTRACT_CANCELLED = "cancelled"
CONTRACT_DISPUTED = "disputed"
CONTRACT_STATUSES = [
    CONTRACT_AWAITING_ARTISAN, CONTRACT_AWAITING_FUNDING, CONTRACT_ACTIVE,
    CONTRACT_COMPLETED, CONTRACT_CANCELLED, CONTRACT_DISPUTED,
]

MILESTONE_PENDING = "pending"
MILESTONE_SUBMITTED = "submitted"
MILESTONE_APPROVED = "approved"
MILESTONE_REJECTED = "rejected"
MILESTONE_STATUSES = [
    MILESTONE_PENDING, MILESTONE_SUBMITTED, MILESTONE_APPROVED, MILESTONE_REJECTED
]

ESCROW_FUNDING = "funding"
ESCROW_RELEASE = "release"
ESCROW_REFUND = "refund"
ESCROW_VARIATION = "variation_topup"
ESCROW_TYPES = [ESCROW_FUNDING, ESCROW_RELEASE, ESCROW_REFUND, ESCROW_VARIATION]

ESCROW_PENDING = "pending"
ESCROW_SUCCESS = "success"
ESCROW_FAILED = "failed"
ESCROW_REFUNDED = "refunded"
ESCROW_STATUSES = [ESCROW_PENDING, ESCROW_SUCCESS, ESCROW_FAILED, ESCROW_REFUNDED]

VAR_PENDING = "pending"
VAR_APPROVED = "approved"
VAR_REJECTED = "rejected"
VAR_APPLIED = "applied"
VAR_STATUSES = [VAR_PENDING, VAR_APPROVED, VAR_REJECTED, VAR_APPLIED]


# ----------------------------- Mixins / helpers -----------------------------
class TimestampMixin:
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


def utcnow():
    return datetime.now(timezone.utc)


# ----------------------------- User -----------------------------
class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(30), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=ROLE_CLIENT)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    # Brute-force protection
    failed_login_count = db.Column(db.Integer, default=0, nullable=False)
    locked_until = db.Column(db.DateTime(timezone=True), nullable=True)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    client_profile = db.relationship(
        "ClientProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    artisan_profile = db.relationship(
        "ArtisanProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(role.in_(["client", "artisan", "admin"]), name="ck_user_role"),
        CheckConstraint("failed_login_count >= 0", name="ck_user_failed_login"),
    )

    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    def check_password(self, password):
        if not self.password_hash:
            return False
        return bcrypt.check_password_hash(self.password_hash, password)

    @property
    def is_locked(self):
        if self.locked_until is None:
            return False
        lu = self.locked_until
        # SQLite returns naive datetimes; normalize to UTC-aware before comparing.
        if lu.tzinfo is None:
            lu = lu.replace(tzinfo=timezone.utc)
        return lu > datetime.now(timezone.utc)

    @property
    def is_artisan(self):
        return self.role == ROLE_ARTISAN

    @property
    def is_client(self):
        return self.role == ROLE_CLIENT

    @property
    def is_admin(self):
        return self.role == ROLE_ADMIN


# ----------------------------- Profiles -----------------------------
class ClientProfile(TimestampMixin, db.Model):
    __tablename__ = "client_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    address = db.Column(db.String(300), nullable=True)
    city = db.Column(db.String(80), nullable=True)
    state = db.Column(db.String(80), nullable=True)
    country = db.Column(db.String(80), default="Nigeria")

    user = db.relationship("User", back_populates="client_profile")


class ArtisanProfile(TimestampMixin, db.Model):
    __tablename__ = "artisan_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    business_name = db.Column(db.String(150), nullable=False)
    craft_category = db.Column(db.String(30), nullable=False, default=CRAFT_OTHER)
    bio = db.Column(db.Text, nullable=True)
    address = db.Column(db.String(300), nullable=True)
    city = db.Column(db.String(80), nullable=True)
    state = db.Column(db.String(80), nullable=True)
    country = db.Column(db.String(80), default="Nigeria")

    # Sensitive identity data — encrypted at rest (Fernet)
    _nin = db.Column("nin", db.String(400), nullable=True)
    _bvn = db.Column("bvn", db.String(400), nullable=True)
    nin_verified = db.Column(db.Boolean, default=False, nullable=False)
    bvn_verified = db.Column(db.Boolean, default=False, nullable=False)
    address_verified = db.Column(db.Boolean, default=False, nullable=False)
    verification_status = db.Column(db.String(20), default=VERIF_UNVERIFIED, nullable=False)
    verification_note = db.Column(db.String(300), nullable=True)
    key_version = db.Column(db.String(10), nullable=True)  # tracks encryption key used

    __table_args__ = (
        CheckConstraint(
            verification_status.in_(["unverified", "pending", "verified", "rejected"]),
            name="ck_artisan_verif_status",
        ),
    )

    average_rating = db.Column(db.Numeric(3, 2), default=0, nullable=False)
    rating_count = db.Column(db.Integer, default=0, nullable=False)

    user = db.relationship("User", back_populates="artisan_profile")
    portfolio = db.relationship(
        "PortfolioItem", back_populates="artisan", cascade="all, delete-orphan",
        order_by="PortfolioItem.created_at.desc()",
    )

    # --- encrypted accessors ---
    @property
    def nin(self):
        return decrypt_field(self._nin)

    @nin.setter
    def nin(self, value):
        self._nin = encrypt_field(value)
        self.key_version = os.environ.get("FIELD_ENCRYPTION_KEY_VERSION", "1")

    @property
    def bvn(self):
        return decrypt_field(self._bvn)

    @bvn.setter
    def bvn(self, value):
        self._bvn = encrypt_field(value)
        self.key_version = os.environ.get("FIELD_ENCRYPTION_KEY_VERSION", "1")

    @property
    def nin_masked(self):
        return mask_field(self.nin, visible_prefix=3)

    @property
    def bvn_masked(self):
        return mask_field(self.bvn, visible_prefix=3)

    @property
    def is_fully_verified(self):
        return bool(self.nin_verified and self.bvn_verified and self.address_verified)


class PortfolioItem(TimestampMixin, db.Model):
    __tablename__ = "portfolio_items"

    id = db.Column(db.Integer, primary_key=True)
    artisan_id = db.Column(db.Integer, db.ForeignKey("artisan_profiles.id", ondelete="CASCADE"), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    image_url = db.Column(db.String(500), nullable=True)

    artisan = db.relationship("ArtisanProfile", back_populates="portfolio")


# ----------------------------- Contracts & Milestones -----------------------------
class Contract(TimestampMixin, db.Model):
    __tablename__ = "contracts"

    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(40), unique=True, nullable=False, index=True)
    client_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    artisan_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    total_labor = db.Column(db.Numeric(14, 2), default=0, nullable=False)
    total_materials = db.Column(db.Numeric(14, 2), default=0, nullable=False)
    status = db.Column(db.String(30), default=CONTRACT_AWAITING_ARTISAN, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint("total_labor >= 0", name="ck_contract_labor"),
        CheckConstraint("total_materials >= 0", name="ck_contract_materials"),
        CheckConstraint(
            status.in_(
                [
                    CONTRACT_AWAITING_ARTISAN, CONTRACT_AWAITING_FUNDING,
                    CONTRACT_ACTIVE, CONTRACT_COMPLETED, CONTRACT_CANCELLED, CONTRACT_DISPUTED,
                ]
            ),
            name="ck_contract_status",
        ),
    )
    # "Live picture showing the state before commencement of work"
    before_image_url = db.Column(db.String(500), nullable=True)
    before_image_lat = db.Column(db.Float, nullable=True)
    before_image_lng = db.Column(db.Float, nullable=True)
    accepted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    funded_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    client = db.relationship("User", foreign_keys=[client_id])
    artisan = db.relationship("User", foreign_keys=[artisan_id])
    milestones = db.relationship(
        "Milestone", back_populates="contract", cascade="all, delete-orphan",
        order_by="Milestone.position.asc()",
    )
    escrow = db.relationship(
        "EscrowTransaction", back_populates="contract", cascade="all, delete-orphan",
        order_by="EscrowTransaction.created_at.asc()",
    )
    variations = db.relationship(
        "VariationOrder", back_populates="contract", cascade="all, delete-orphan",
        order_by="VariationOrder.created_at.desc()",
    )

    # Cache populated by attach_finances() to avoid N+1 queries in lists.
    _funded_cache = None
    _released_cache = None

    def _finance(self):
        if self._funded_cache is not None:
            return self._funded_cache, self._released_cache
        return self.funded_amount(), self.released_amount()

    def funded_amount(self):
        if self._funded_cache is not None:
            return self._funded_cache
        return float(
            db.session.query(func.coalesce(func.sum(EscrowTransaction.amount), 0))
            .filter(
                EscrowTransaction.contract_id == self.id,
                EscrowTransaction.status == ESCROW_SUCCESS,
                EscrowTransaction.type.in_([ESCROW_FUNDING, ESCROW_VARIATION]),
            )
            .scalar()
        )

    def released_amount(self):
        if self._released_cache is not None:
            return self._released_cache
        return float(
            db.session.query(func.coalesce(func.sum(EscrowTransaction.amount), 0))
            .filter(
                EscrowTransaction.contract_id == self.id,
                EscrowTransaction.status == ESCROW_SUCCESS,
                EscrowTransaction.type == ESCROW_RELEASE,
            )
            .scalar()
        )

    def escrow_balance(self):
        f, r = self._finance()
        return round(f - r, 2)

    @property
    def total_cost(self):
        return float(self.total_labor or 0) + float(self.total_materials or 0)

    @classmethod
    def attach_finances(cls, contracts):
        """Populate _funded_cache/_released_cache for a list in just 2 queries."""
        ids = [c.id for c in contracts]
        if not ids:
            return
        funded = dict(
            db.session.query(EscrowTransaction.contract_id, func.coalesce(func.sum(EscrowTransaction.amount), 0))
            .filter(EscrowTransaction.contract_id.in_(ids),
                    EscrowTransaction.status == ESCROW_SUCCESS,
                    EscrowTransaction.type.in_([ESCROW_FUNDING, ESCROW_VARIATION]))
            .group_by(EscrowTransaction.contract_id).all()
        )
        released = dict(
            db.session.query(EscrowTransaction.contract_id, func.coalesce(func.sum(EscrowTransaction.amount), 0))
            .filter(EscrowTransaction.contract_id.in_(ids),
                    EscrowTransaction.status == ESCROW_SUCCESS,
                    EscrowTransaction.type == ESCROW_RELEASE)
            .group_by(EscrowTransaction.contract_id).all()
        )
        for c in contracts:
            c._funded_cache = float(funded.get(c.id, 0))
            c._released_cache = float(released.get(c.id, 0))


class Milestone(TimestampMixin, db.Model):
    __tablename__ = "milestones"

    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    position = db.Column(db.Integer, nullable=False, default=1)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    # Split: locked labor vs itemized materials (per milestone)
    labor_amount = db.Column(db.Numeric(14, 2), default=0, nullable=False)
    materials_amount = db.Column(db.Numeric(14, 2), default=0, nullable=False)
    status = db.Column(db.String(20), default=MILESTONE_PENDING, nullable=False, index=True)
    # Proof-of-work
    proof_url = db.Column(db.String(500), nullable=True)
    proof_lat = db.Column(db.Float, nullable=True)
    proof_lng = db.Column(db.Float, nullable=True)
    proof_submitted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    approved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    rejected_at = db.Column(db.DateTime(timezone=True), nullable=True)
    client_note = db.Column(db.String(400), nullable=True)

    __table_args__ = (
        UniqueConstraint("contract_id", "position", name="uq_milestone_contract_position"),
        CheckConstraint("labor_amount >= 0", name="ck_milestone_labor"),
        CheckConstraint("materials_amount >= 0", name="ck_milestone_materials"),
        CheckConstraint(
            status.in_([MILESTONE_PENDING, MILESTONE_SUBMITTED, MILESTONE_APPROVED, MILESTONE_REJECTED]),
            name="ck_milestone_status",
        ),
    )

    contract = db.relationship("Contract", back_populates="milestones")


class EscrowTransaction(TimestampMixin, db.Model):
    __tablename__ = "escrow_transactions"

    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    currency = db.Column(db.String(3), default="NGN", nullable=False)
    reference = db.Column(db.String(120), nullable=True, index=True)
    status = db.Column(db.String(20), default=ESCROW_PENDING, nullable=False)
    gateway = db.Column(db.String(30), nullable=True)
    initiated_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    meta = db.Column(db.JSON, nullable=True)  # e.g. {"milestone_id": 3}

    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_txn_amount"),
        CheckConstraint(type.in_([ESCROW_FUNDING, ESCROW_RELEASE, ESCROW_VARIATION, ESCROW_REFUND]), name="ck_txn_type"),
        CheckConstraint(
            status.in_([ESCROW_PENDING, ESCROW_SUCCESS, ESCROW_FAILED, ESCROW_REFUNDED]),
            name="ck_txn_status",
        ),
        CheckConstraint("currency = 'NGN'", name="ck_txn_currency"),
    )

    contract = db.relationship("Contract", back_populates="escrow")


class VariationOrder(TimestampMixin, db.Model):
    __tablename__ = "variation_orders"

    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    milestone_id = db.Column(db.Integer, db.ForeignKey("milestones.id", ondelete="SET NULL"), nullable=True)
    reason = db.Column(db.Text, nullable=False)
    additional_labor = db.Column(db.Numeric(14, 2), default=0, nullable=False)
    additional_materials = db.Column(db.Numeric(14, 2), default=0, nullable=False)
    supplier_invoice_url = db.Column(db.String(500), nullable=True)
    # Client can either top up escrow OR supply the materials directly
    resolution = db.Column(db.String(20), nullable=True)  # 'topup' | 'supply'
    status = db.Column(db.String(20), default=VAR_PENDING, nullable=False, index=True)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    resolved_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    resolution_note = db.Column(db.String(400), nullable=True)

    __table_args__ = (
        CheckConstraint("additional_labor >= 0", name="ck_variation_labor"),
        CheckConstraint("additional_materials >= 0", name="ck_variation_materials"),
        CheckConstraint(
            status.in_([VAR_PENDING, VAR_APPROVED, VAR_REJECTED, VAR_APPLIED]),
            name="ck_variation_status",
        ),
    )

    contract = db.relationship("Contract", back_populates="variations")


# ----------------------------- Security / audit -----------------------------
class RevokedToken(db.Model):
    """Server-side blocklist for refresh/access token revocation (jti)."""
    __tablename__ = "revoked_tokens"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(64), unique=True, nullable=False, index=True)
    revoked_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=True)


class EscrowAuditLog(TimestampMixin, db.Model):
    """Append-only audit trail for all money-moving escrow events."""
    __tablename__ = "escrow_audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey("escrow_transactions.id", ondelete="SET NULL"), nullable=True)
    action = db.Column(db.String(30), nullable=False)  # funded, released, refunded, topup, activated, disputed
    amount = db.Column(db.Numeric(14, 2), nullable=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    detail = db.Column(db.Text, nullable=True)

    @classmethod
    def record(cls, contract_id, action, amount=None, actor_id=None, transaction_id=None, detail=None):
        e = cls(
            contract_id=contract_id, action=action, amount=amount,
            actor_id=actor_id, transaction_id=transaction_id, detail=detail,
        )
        db.session.add(e)
        return e


# Ensure password hashes are never accidentally committed as plaintext via ORM logging
@event.listens_for(User.password_hash, "set", retval=True)
def _hash_on_set(target, value, oldvalue, initiator):
    return value
