"""Marshmallow schemas for (de)serialization and input validation."""
from marshmallow import Schema, fields, validate, validates_schema, ValidationError


# ----------------------------- Output (dump) schemas -----------------------------
class PortfolioItemSchema(Schema):
    id = fields.Integer()
    title = fields.String()
    description = fields.String()
    image_url = fields.String()
    created_at = fields.DateTime()


class ArtisanProfilePublicSchema(Schema):
    id = fields.Integer()  # artisan profile id
    user_id = fields.Integer()  # canonical artisan id used across the API
    role = fields.Constant("artisan")  # every record here is an artisan
    business_name = fields.String()
    craft_category = fields.String()
    bio = fields.String()
    city = fields.String()
    state = fields.String()
    country = fields.String()
    verification_status = fields.String()
    is_fully_verified = fields.Boolean()
    # Identity checks (booleans only — the raw NIN/BVN are never exposed publicly)
    nin_verified = fields.Boolean()
    bvn_verified = fields.Boolean()
    address_verified = fields.Boolean()
    average_rating = fields.Decimal(as_string=True)
    rating_count = fields.Integer()
    portfolio = fields.List(fields.Nested(PortfolioItemSchema))


class ArtisanProfileFullSchema(ArtisanProfilePublicSchema):
    # Sensitive identity is only ever returned masked, and only to the owner/admin
    nin_masked = fields.String(dump_only=True)
    bvn_masked = fields.String(dump_only=True)
    nin_verified = fields.Boolean()
    bvn_verified = fields.Boolean()
    address_verified = fields.Boolean()
    address = fields.String()
    verification_note = fields.String()


class UserBasicSchema(Schema):
    id = fields.Integer()
    email = fields.String()
    phone = fields.String()
    role = fields.String()
    is_active = fields.Boolean()


class ClientProfileSchema(Schema):
    id = fields.Integer()
    full_name = fields.String()
    address = fields.String()
    city = fields.String()
    state = fields.String()
    country = fields.String()


class EscrowTransactionSchema(Schema):
    id = fields.Integer()
    type = fields.String()
    amount = fields.Decimal(as_string=True)
    reference = fields.String()
    status = fields.String()
    gateway = fields.String()
    meta = fields.Raw()
    created_at = fields.DateTime()


class MilestoneSchema(Schema):
    id = fields.Integer()
    position = fields.Integer()
    title = fields.String()
    description = fields.String()
    labor_amount = fields.Decimal(as_string=True)
    materials_amount = fields.Decimal(as_string=True)
    status = fields.String()
    proof_url = fields.String()
    proof_lat = fields.Float()
    proof_lng = fields.Float()
    proof_submitted_at = fields.DateTime()
    approved_at = fields.DateTime()
    rejected_at = fields.DateTime()
    client_note = fields.String()
    created_at = fields.DateTime()


class VariationOrderSchema(Schema):
    id = fields.Integer()
    milestone_id = fields.Integer()
    reason = fields.String()
    additional_labor = fields.Decimal(as_string=True)
    additional_materials = fields.Decimal(as_string=True)
    supplier_invoice_url = fields.String()
    resolution = fields.String()
    status = fields.String()
    resolved_at = fields.DateTime()
    resolution_note = fields.String()
    created_at = fields.DateTime()


class ContractSummarySchema(Schema):
    id = fields.Integer()
    reference = fields.String()
    title = fields.String()
    status = fields.String()
    total_labor = fields.Decimal(as_string=True)
    total_materials = fields.Decimal(as_string=True)
    total_cost = fields.Method("get_total_cost")
    before_image_url = fields.String()
    created_at = fields.DateTime()
    client = fields.Nested(UserBasicSchema)
    artisan = fields.Nested(UserBasicSchema)
    milestones = fields.List(fields.Nested(MilestoneSchema))

    def get_total_cost(self, obj):
        return str(obj.total_cost)


class ContractDetailSchema(ContractSummarySchema):
    description = fields.String()
    before_image_lat = fields.Float()
    before_image_lng = fields.Float()
    accepted_at = fields.DateTime()
    funded_at = fields.DateTime()
    completed_at = fields.DateTime()
    funded_amount = fields.Method("get_funded")
    released_amount = fields.Method("get_released")
    escrow_balance = fields.Method("get_balance")
    escrow = fields.List(fields.Nested(EscrowTransactionSchema))
    variations = fields.List(fields.Nested(VariationOrderSchema))

    def get_funded(self, obj):
        f, _r = obj._finance()
        return str(f)

    def get_released(self, obj):
        _f, r = obj._finance()
        return str(r)

    def get_balance(self, obj):
        f, r = obj._finance()
        return str(round(f - r, 2))


# ----------------------------- Input (load) schemas -----------------------------
PASSWORD_VALIDATOR = validate.Length(min=8, max=128)


class RegisterSchema(Schema):
    email = fields.Email(required=True)
    phone = fields.String(required=True, validate=validate.Length(min=7, max=30))
    password = fields.String(required=True, validate=PASSWORD_VALIDATOR)
    role = fields.String(
        required=True, validate=validate.OneOf(["client", "artisan", "admin"])
    )
    # profile fields (optional at registration, required during verification)
    full_name = fields.String(required=False)
    business_name = fields.String(required=False)
    craft_category = fields.String(
        required=False, validate=validate.OneOf(
            ["renovation", "auto_repair", "craftsmanship", "other"])
    )
    admin_code = fields.String(required=False, load_only=True)


class LoginSchema(Schema):
    identifier = fields.String(required=True,
                               validate=validate.Length(min=3, max=255))  # email or phone
    password = fields.String(required=True)


class RefreshSchema(Schema):
    refresh_token = fields.String(required=True)


class VerificationSubmitSchema(Schema):
    nin = fields.String(required=True, validate=validate.Length(min=11, max=11))
    bvn = fields.String(required=True, validate=validate.Length(min=11, max=11))
    address = fields.String(required=True, validate=validate.Length(min=5, max=300))
    city = fields.String(required=True)
    state = fields.String(required=True)
    business_name = fields.String(required=False)
    craft_category = fields.String(
        required=False, validate=validate.OneOf(
            ["renovation", "auto_repair", "craftsmanship", "other"])
    )
    bio = fields.String(required=False)


class PortfolioItemSchemaInput(Schema):
    title = fields.String(required=True, validate=validate.Length(min=2, max=150))
    description = fields.String(required=False)
    # image_url is filled by the upload endpoint


class MilestoneInputSchema(Schema):
    title = fields.String(required=True, validate=validate.Length(min=2, max=200))
    description = fields.String(required=False)
    labor_amount = fields.Decimal(required=True, places=2, validate=validate.Range(min=0))
    materials_amount = fields.Decimal(required=True, places=2, validate=validate.Range(min=0))


class ContractCreateSchema(Schema):
    artisan_id = fields.Integer(required=True)
    title = fields.String(required=True, validate=validate.Length(min=3, max=200))
    description = fields.String(required=False)
    before_image_url = fields.String(required=False)
    before_image_lat = fields.Float(required=False)
    before_image_lng = fields.Float(required=False)
    milestones = fields.List(fields.Nested(MilestoneInputSchema), required=True,
                             validate=validate.Length(min=1, max=50))

    @validates_schema
    def check_totals(self, data, **kwargs):
        if not data.get("milestones"):
            raise ValidationError("At least one milestone is required.")


class ProofSubmitSchema(Schema):
    proof_url = fields.String(required=True)
    proof_lat = fields.Float(required=False)
    proof_lng = fields.Float(required=False)
    note = fields.String(required=False)


class MilestoneReviewSchema(Schema):
    note = fields.String(required=False, validate=validate.Length(max=400))


class VariationCreateSchema(Schema):
    contract_id = fields.Integer(required=True)
    milestone_id = fields.Integer(required=False, allow_none=True)
    reason = fields.String(required=True, validate=validate.Length(min=5, max=1000))
    additional_labor = fields.Decimal(
        required=True, places=2, validate=validate.Range(min=0)
    )
    additional_materials = fields.Decimal(
        required=True, places=2, validate=validate.Range(min=0)
    )
    supplier_invoice_url = fields.String(required=False)


class VariationResolveSchema(Schema):
    resolution = fields.String(required=True, validate=validate.OneOf(["topup", "supply"]))
    note = fields.String(required=False, validate=validate.Length(max=400))


class FundEscrowSchema(Schema):
    amount = fields.Decimal(required=True, places=2, validate=validate.Range(min=1))
    # Optional: only fund a specific milestone; defaults to full contract total
    milestone_id = fields.Integer(required=False, allow_none=True)
