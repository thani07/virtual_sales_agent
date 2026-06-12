from enum import Enum

class VendorName(str, Enum):
    adobe = "adobe"
    microsoft = "microsoft"

class AdobePlanType(str, Enum):
    individual = "individual"
    teams = "teams"
    enterprise_etla = "enterprise_etla"
    unsure = "unsure"

class AdobeSkuType(str, Enum):
    all_apps = "all_apps"
    single_app = "single_app"
    acrobat = "acrobat"

class PrimaryUseCase(str, Enum):
    graphic = 'graphic'
    video_editing = 'video_editing'
    marketing = 'marketing'
    pdf_editing_only = 'pdf_editing_only'
    esign_workflows = 'esign_workflows'
    light_use = 'light_use'

class M365PlanType(str, Enum):
    business_basic = "microsoft_365_business_basic"
    business_standard = "microsoft_365_business_standard"
    business_premium = "microsoft_365_business_premium"

class SubscriptionTerm(str, Enum):
    monthly = "monthly"
    annual_paid_monthly = "annual_paid_monthly"
    annual_prepaid = "annual_prepaid"
    multi_year = "multi_year"

class SubscriptionStatus(str, Enum):
    active = "active"
    inactive = "inactive"
    cancelled = "cancelled"
    past_due = "past_due"
    trialing = "trialing"

class BillingCycle(str, Enum):
    monthly = "monthly"
    annual = "annual"

class ConversationStatus(str, Enum):
    in_progress = "in_progress"       # FIXED: was "in_progess"
    completed = "completed"
    recommended = "recommended"
    archived = "archived"

class MigrationPath(str, Enum):
    none = "none"
    individual_to_teams_vip  = "individual_to_teams_vip"
    individual_to_enterprise = "individual_to_enterprise"
    teams_to_enterprise      = "teams_to_enterprise"
    consolidate_renewals     = "consolidate_renewals"
    m365_basic_to_standard   = "m365_basic_to_standard"
    m365_standard_to_premium = "m365_standard_to_premium"
    other                    = "other"

class OrderType(str, Enum):
    new = "new"
    upgrade = "upgrade"
    downgrade = "downgrade"           # FIXED: was "downfrade"
    renewal = "renewal"
    cancellation = "cancellation"

class OrderStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"

class PaymentStatus(str, Enum):
    pending = "pending"
    paid = "paid"
    failed = "failed"
    refunded = "refunded"

class ToolCallStatus(str, Enum):
    success = "success"
    failed = "failed"
    pending = "pending"

class UserRole(str, Enum):
    customer = "customer"
    admin = "admin"