from datetime import datetime, date
from typing import Optional, Any
from pydantic import BaseModel, EmailStr, Field, ConfigDict


# --- Auth & Users ---
class UserRegister(BaseModel):
    email: Optional[EmailStr] = None
    full_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=1, max_length=20)
    country_code: str = Field(default="+91", max_length=8)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(default=None, max_length=128)
    role: str = Field(default="buyer")  # buyer, owner, agent, builder, tenant
    terms_accepted: bool = True
    terms_version: str = Field(default="2026.1", max_length=30)


class RegisterInitiateResponse(BaseModel):
    otp_required: bool = True
    account_activated: bool = False
    registration_token: Optional[str] = None
    masked_email: Optional[str] = None
    masked_mobile: str
    email_verified: bool = False
    mobile_verified: bool = False
    cooldown_seconds: int = 60
    expires_in_seconds: int = 300
    message: str


class RegisterOtpVerifyRequest(BaseModel):
    registration_token: str
    otp_code: str = Field(min_length=6, max_length=10)


class RegisterOtpResendRequest(BaseModel):
    registration_token: str
    channel: str = Field(pattern="^(email|sms)$")


class RegisterContactUpdateRequest(BaseModel):
    registration_token: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    country_code: str = Field(default="+91", max_length=8)


class LoginChallengeResponse(BaseModel):
    otp_required: bool = True
    challenge_token: Optional[str] = None
    channel: Optional[str] = None
    masked_email: Optional[str] = None
    masked_mobile: Optional[str] = None
    email_verified: bool = False
    mobile_verified: bool = False
    cooldown_seconds: int = 60
    expires_in_seconds: int = 300
    message: str
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    user: Optional[Any] = None


class LoginOtpVerifyRequest(BaseModel):
    challenge_token: str
    otp_code: str = Field(min_length=6, max_length=10)
    channel: str = Field(default="sms", pattern="^(email|sms)$")


class LoginOtpResendRequest(BaseModel):
    challenge_token: str
    channel: str = Field(default="sms", pattern="^(email|sms)$")


class UserLogin(BaseModel):
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    identifier: Optional[str] = None
    country_code: str = Field(default="+91", max_length=8)
    password: str


class MobileOtpSendRequest(BaseModel):
    phone: str = Field(min_length=1, max_length=20)
    country_code: str = Field(default="+91", max_length=8)


class MobileOtpVerifyRequest(BaseModel):
    phone: str = Field(min_length=1, max_length=20)
    country_code: str = Field(default="+91", max_length=8)
    otp_code: str = Field(min_length=4, max_length=10)


class OtpOnlySendRequest(BaseModel):
    phone: str = Field(min_length=1, max_length=20)
    country_code: str = Field(default="+91", max_length=8)


class OtpOnlySendResponse(BaseModel):
    sent: bool = True
    masked_mobile: str
    is_existing_user: bool
    cooldown_seconds: int = 60
    expires_in_seconds: int = 300
    message: str


class OtpOnlyVerifyRequest(BaseModel):
    phone: str = Field(min_length=1, max_length=20)
    country_code: str = Field(default="+91", max_length=8)
    otp_code: str = Field(min_length=6, max_length=10)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    role: str = Field(default="buyer", max_length=30)
    terms_accepted: bool = False
    terms_version: str = Field(default="2026.1", max_length=30)


class RecoveryOtpSendRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=255)
    channel: str = Field(default="email", pattern="^(email|sms)$")
    country_code: str = Field(default="+91", max_length=8)


class RecoveryOtpVerifyRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=255)
    channel: str = Field(default="email", pattern="^(email|sms)$")
    country_code: str = Field(default="+91", max_length=8)
    otp_code: str = Field(min_length=6, max_length=10)


class MobilePasswordResetConfirm(BaseModel):
    reset_token: str
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class OtpSendRequest(BaseModel):
    purpose: str = Field(default="login", pattern="^(login|register|change_mobile)$")
    mobile: str = Field(min_length=1, max_length=25)
    country_code: str = Field(default="+91", max_length=8)
    full_name: Optional[str] = Field(default=None, max_length=150)
    email: Optional[EmailStr] = None
    role: str = Field(default="buyer", max_length=30)
    terms_accepted: bool = False
    terms_version: str = Field(default="2026.1", max_length=30)


class OtpSendResponse(BaseModel):
    request_id: str
    purpose: str
    masked_mobile: str
    expires_in_seconds: int
    resend_available_in_seconds: int
    message: str


class OtpResendRequest(BaseModel):
    request_id: str = Field(min_length=8, max_length=64)


class OtpVerifyRequest(BaseModel):
    request_id: str = Field(min_length=8, max_length=64)
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class AdminMobileRecoveryRequest(BaseModel):
    mobile: str = Field(min_length=1, max_length=25)
    country_code: str = Field(default="+91", max_length=8)
    reason: str = Field(min_length=10, max_length=500)


class PasswordRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    mobile: str = Field(min_length=1, max_length=25)
    country_code: str = Field(default="+91", max_length=8)
    email: Optional[EmailStr] = None
    password: str = Field(min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(default=None, max_length=128)
    role: str = Field(default="buyer", max_length=30)
    terms_accepted: bool = False
    terms_version: str = Field(default="2026.1", max_length=30)


class PasswordLoginRequest(BaseModel):
    mobile: str = Field(min_length=1, max_length=25)
    country_code: str = Field(default="+91", max_length=8)
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: Optional[str] = None


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=20)
    bio: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    preferred_cities: Optional[str] = None
    min_budget_inr: Optional[float] = None
    max_budget_inr: Optional[float] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: Optional[str] = None
    full_name: str
    phone: Optional[str] = None
    role: str
    role_display: str
    is_active: bool
    is_verified: bool
    email_verified: bool = False
    mobile_verified: bool = False
    account_status: str = "active"
    is_suspended: bool
    is_demo: bool = False
    terms_version: Optional[str] = None
    terms_accepted_at: Optional[datetime] = None
    preferred_language: str = "en-IN"
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Properties ---
class PropertyCreate(BaseModel):
    title: str = Field(default="", max_length=255)
    description: str = Field(default="")
    listing_type: str = Field(default="buy", pattern="^(buy|rent|pg|flatmate)$")
    category: str = Field(default="apartment", pattern="^(apartment|villa|independent_house|plot|commercial|penthouse|pg_coliving|flatmate)$")
    posted_by_type: str = Field(default="owner", pattern="^(owner|agent|builder|tenant|buyer)$")
    is_zero_brokerage: bool = False
    is_new_project: bool = False
    is_recently_launched: bool = False
    is_company_managed: bool = False
    is_resale: bool = False
    property_subtype: Optional[str] = None
    post_category: Optional[str] = Field(default=None, max_length=60)
    project_name: Optional[str] = Field(default=None, max_length=150)
    bachelors_allowed: Optional[bool] = None
    meals_included: Optional[bool] = None
    plot_length_ft: Optional[float] = Field(default=None, gt=0)
    plot_breadth_ft: Optional[float] = Field(default=None, gt=0)
    washrooms: Optional[int] = Field(default=None, ge=0, le=50)
    extra_specs: Optional[dict] = None
    preferred_tenants: Optional[str] = None
    owner_contact_name: Optional[str] = None
    owner_contact_phone: Optional[str] = None
    owner_contact_email: Optional[str] = None
    preferred_contact_method: Optional[str] = "phone_whatsapp"
    state_name: str = Field(default="Karnataka", max_length=100)
    city_name: str = Field(default="Bengaluru", max_length=100)
    region_id: Optional[int] = None
    region_name: Optional[str] = None
    location_id: Optional[int] = None
    locality: str = Field(default="", max_length=150)
    address: Optional[str] = None
    pincode: str = Field(default="", max_length=12)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    price_inr: float = Field(default=5000000, ge=0)
    maintenance_monthly_inr: Optional[float] = Field(default=None, ge=0)
    security_deposit_inr: Optional[float] = Field(default=None, ge=0)
    bedrooms: int = Field(default=0, ge=0, le=20)
    room_configuration: Optional[str] = Field(default=None, max_length=20)
    bathrooms: int = Field(default=0, ge=0, le=20)
    balconies: int = Field(default=0, ge=0, le=10)
    built_up_area_sqft: float = Field(default=1200, ge=0)
    carpet_area_sqft: Optional[float] = Field(default=None, gt=0)
    plot_area_sqft: Optional[float] = Field(default=None, gt=0)
    furnishing_status: str = Field(default="semi_furnished", pattern="^(unfurnished|semi_furnished|fully_furnished)$")
    parking_count: int = Field(default=1, ge=0, le=20)
    parking_type: Optional[str] = "Covered"
    facing: Optional[str] = "East"
    floor_number: Optional[int] = None
    total_floors: Optional[int] = None
    property_age_years: int = Field(default=0, ge=0, le=100)
    building_age: Optional[str] = Field(default=None, max_length=40)
    possession_status: str = Field(default="ready_to_move", pattern="^(ready_to_move|under_construction|new_launch)$")
    rera_registered: bool = False
    rera_number: Optional[str] = None
    nearby_schools: Optional[str] = None
    nearby_hospitals: Optional[str] = None
    nearby_shopping: Optional[str] = None
    nearby_transport: Optional[str] = None
    video_url: Optional[str] = None
    amenity_names: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list)
    agent_id: Optional[int] = None
    builder_id: Optional[int] = None
    status: str = Field(default="pending_approval")


class PropertyUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, min_length=5)
    listing_type: Optional[str] = Field(default=None, pattern="^(buy|rent|pg|flatmate)$")
    category: Optional[str] = Field(default=None, pattern="^(apartment|villa|independent_house|plot|commercial|penthouse|pg_coliving|pg|flatmate)$")
    post_category: Optional[str] = Field(default=None, max_length=60)
    property_subtype: Optional[str] = None
    project_name: Optional[str] = Field(default=None, max_length=150)
    bachelors_allowed: Optional[bool] = None
    meals_included: Optional[bool] = None
    plot_length_ft: Optional[float] = Field(default=None, gt=0)
    plot_breadth_ft: Optional[float] = Field(default=None, gt=0)
    plot_area_sqft: Optional[float] = Field(default=None, gt=0)
    washrooms: Optional[int] = Field(default=None, ge=0, le=50)
    maintenance_monthly_inr: Optional[float] = Field(default=None, ge=0)
    facing: Optional[str] = None
    extra_specs: Optional[dict] = None
    price_inr: Optional[float] = Field(default=None, gt=0)
    status: Optional[str] = None
    bedrooms: Optional[int] = Field(default=None, ge=0, le=20)
    room_configuration: Optional[str] = Field(default=None, max_length=20)
    bathrooms: Optional[int] = Field(default=None, ge=0, le=20)
    balconies: Optional[int] = Field(default=None, ge=0, le=20)
    built_up_area_sqft: Optional[float] = Field(default=None, gt=0)
    carpet_area_sqft: Optional[float] = Field(default=None, gt=0)
    furnishing_status: Optional[str] = None
    parking_count: Optional[int] = Field(default=None, ge=0, le=20)
    parking_type: Optional[str] = None
    floor_number: Optional[int] = None
    total_floors: Optional[int] = None
    property_age_years: Optional[int] = Field(default=None, ge=0, le=100)
    building_age: Optional[str] = Field(default=None, max_length=40)
    possession_status: Optional[str] = None
    rera_registered: Optional[bool] = None
    rera_number: Optional[str] = None
    is_featured: Optional[bool] = None
    is_company_managed: Optional[bool] = None
    is_resale: Optional[bool] = None
    agent_id: Optional[int] = None
    region_id: Optional[int] = None
    location_id: Optional[int] = None
    locality: Optional[str] = None
    pincode: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    video_url: Optional[str] = None
    amenity_names: Optional[list[str]] = None


class PropertyModeration(BaseModel):
    action: str = Field(pattern="^(approve|reject|request_corrections|verify|publish|unpublish|hide|suspend|toggle_zero_brokerage|toggle_recently_launched|toggle_company_managed|toggle_resale)$")
    reason: Optional[str] = None


class PropertyImageReorderRequest(BaseModel):
    image_ids: list[int] = Field(min_length=1)


class PropertyReportCreate(BaseModel):
    reason: str = Field(min_length=3, max_length=80)
    details: Optional[str] = None


class OwnerPropertyStatusUpdate(BaseModel):
    action: str = Field(pattern="^(mark_sold|mark_rented|renew|archive)$")


class AdminAssignAgentRequest(BaseModel):
    agent_id: Optional[int] = None
    reason: Optional[str] = None


class AdminCreateAgentRequest(BaseModel):
    user_id: int
    agency_name: Optional[str] = Field(default="Indian Homes Properties", max_length=200)
    rera_license_no: Optional[str] = Field(default=None, max_length=100)
    experience_years: int = Field(default=1, ge=0, le=60)
    is_verified: bool = True


class ReviewCreate(BaseModel):
    property_id: Optional[int] = None
    agent_id: Optional[int] = None
    rating: int = Field(ge=1, le=5)
    title: Optional[str] = Field(default=None, max_length=200)
    comment: str = Field(min_length=5, max_length=2000)


# --- CRM & Site Visits ---
class EnquiryCreate(BaseModel):
    property_id: Optional[int] = None
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=25)
    enquiry_type: str = Field(default="general")
    message: str = Field(min_length=5, max_length=2000)


class LeadCreate(BaseModel):
    property_id: Optional[int] = None
    assigned_agent_id: Optional[int] = None
    customer_name: str = Field(min_length=2, max_length=150)
    customer_email: EmailStr
    customer_phone: str = Field(min_length=7, max_length=25)
    source: str = "website"
    status: str = "new"
    priority: str = "medium"
    budget_inr: Optional[float] = None
    preferred_city: Optional[str] = None
    next_followup_at: Optional[datetime] = None
    notes: Optional[str] = None


class LeadUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_agent_id: Optional[int] = None
    next_followup_at: Optional[datetime] = None
    lost_reason: Optional[str] = None
    notes: Optional[str] = None


class LeadActivityCreate(BaseModel):
    activity_type: str = "note"
    content: str = Field(min_length=2, max_length=2000)


class SiteVisitCreate(BaseModel):
    property_id: int
    visitor_name: str = Field(min_length=2, max_length=150)
    visitor_email: EmailStr
    visitor_phone: str = Field(min_length=7, max_length=25)
    visit_date: date
    time_slot: str = Field(min_length=3, max_length=40)
    notes: Optional[str] = None


class SiteVisitUpdate(BaseModel):
    status: Optional[str] = None
    visit_date: Optional[date] = None
    time_slot: Optional[str] = None
    agent_id: Optional[int] = None
    feedback: Optional[str] = None
    rating: Optional[int] = Field(default=None, ge=1, le=5)


# --- Bookings, Payments & Rentals ---
class BookingCreate(BaseModel):
    property_id: int
    customer_name: str = Field(min_length=2, max_length=150)
    customer_email: EmailStr
    customer_phone: str = Field(min_length=7, max_length=25)
    booking_amount_inr: float = Field(gt=0)
    notes: Optional[str] = None


class BookingStatusUpdate(BaseModel):
    status: str = Field(pattern="^(requested|reserved|confirmed|agreement_signed|completed|cancelled|refunded)$")
    cancellation_reason: Optional[str] = None
    refund_amount_inr: Optional[float] = Field(default=None, ge=0)


class PaymentOrderCreate(BaseModel):
    booking_id: Optional[int] = None
    rental_agreement_id: Optional[int] = None
    payment_category: str = Field(default="booking")
    amount_inr: float = Field(gt=0)
    payment_method: str = Field(default="upi")


class PaymentVerifyRequest(BaseModel):
    payment_id: int
    provider_order_id: str
    provider_payment_id: str
    signature: str


class PaymentRefundRequest(BaseModel):
    refund_amount_inr: float = Field(gt=0)
    reason: Optional[str] = None


class RentalAgreementCreate(BaseModel):
    property_id: int
    tenant_user_id: int
    monthly_rent_inr: float = Field(gt=0)
    security_deposit_inr: float = Field(ge=0)
    rent_due_day: int = Field(default=5, ge=1, le=28)
    start_date: date
    end_date: date
    terms_notes: Optional[str] = None


class MaintenanceCreate(BaseModel):
    rental_agreement_id: int
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5)
    priority: str = Field(default="medium", pattern="^(low|medium|high|urgent)$")


class ExpenseCreate(BaseModel):
    property_id: Optional[int] = None
    category: str
    title: str
    amount_inr: float = Field(gt=0)
    expense_date: date
    notes: Optional[str] = None


class AdminUserUpdate(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None
    is_suspended: Optional[bool] = None
    is_verified: Optional[bool] = None


class SettingUpdate(BaseModel):
    value: str
    description: Optional[str] = None


class LocalityCreate(BaseModel):
    region_id: int
    locality: str = Field(min_length=2, max_length=150)
    pincode: str = Field(min_length=6, max_length=12)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_peripheral: bool = False
    is_popular: bool = False


class LocalityUpdate(BaseModel):
    region_id: Optional[int] = None
    locality: Optional[str] = Field(default=None, min_length=2, max_length=150)
    pincode: Optional[str] = Field(default=None, min_length=6, max_length=12)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_peripheral: Optional[bool] = None
    is_popular: Optional[bool] = None
    is_active: Optional[bool] = None
    reassign_to_locality_id: Optional[int] = None
