export type MembershipRole = 'admin' | 'editor' | 'viewer';
export type RegistrationType = 'individual' | 'business';
export type CampaignGoal =
  | 'maximize_profit'
  | 'clear_stock'
  | 'increase_sales'
  | 'balanced';
export type DiscountType = 'percentage' | 'fixed_amount';
export type AnalysisMode = 'fast' | 'detailed';
export type JsonNumber = number | string;

export interface Workspace {
  id: string;
  name: string;
  role: MembershipRole;
  plan_code: string;
  subscription_status: string;
}

export interface Account {
  id: string;
  email: string;
  display_name: string;
  email_verified: boolean;
  phone_verified: boolean;
  workspaces: Workspace[];
  is_customer?: boolean;
  customerProfile?: CustomerProfile;
}

export interface AuthResponse {
  access_token: string;
  token_type: 'bearer';
  account: Account;
}

export interface RegistrationPayload {
  email: string;
  password: string;
  display_name: string;
  registration_type: RegistrationType;
  business_name?: string;
  business_sector?: string;
  business_city?: string;
  phone_number?: string;
  captcha_token?: string;
}

export interface Product {
  id: string;
  business_id: string;
  name: string;
  category: string;
  price: JsonNumber;
  cost: JsonNumber;
  stock: number;
  profit_target_percentage: JsonNumber | null;
  max_automatic_discount_percentage: JsonNumber | null;
  image_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProductPayload {
  name: string;
  category: string;
  price: number;
  cost: number;
  stock: number;
  profit_target_percentage?: number | null;
  max_automatic_discount_percentage?: number | null;
}

export type ProductUpdatePayload = Partial<ProductPayload>;

export interface ProductImageVersion {
  id: string;
  product_id: string;
  version_number: number;
  change_number: number;
  source_type: string;
  original_filename: string | null;
  content_type: string | null;
  file_size_bytes: number | null;
  width_pixels: number | null;
  height_pixels: number | null;
  is_current: boolean;
  credit_due: boolean;
  created_at: string;
}

export interface ProductAnalysis {
  analysis_run_id: string;
  product_id: string;
  image_version_id: string;
  image_version_number: number;
  image_change_number: number;
  image_is_current: boolean;
  analysis_mode: AnalysisMode;
  status: string;
  source: string;
  image_analysis: CampaignImageAnalysisInput | null;
  warnings: string[];
  charged_quantity: number;
  credit_due: boolean;
  created_at: string;
}

export interface ModelTrainingConsent {
  granted: boolean;
  renewal_required: boolean;
  policy_version: string;
  notice_sha256: string;
  scopes: string[];
  notice: string;
  decided_at: string | null;
  decided_by_user_id: string | null;
}

export interface BusinessSettings {
  business_id: string;
  default_profit_target_percentage: JsonNumber;
  max_automatic_discount_percentage: JsonNumber;
}

export interface BusinessSettingsPayload {
  default_profit_target_percentage?: number;
  max_automatic_discount_percentage?: number;
}

export interface UsageCounter {
  used: number;
  limit: number;
}

export interface AccountUsage {
  plan_code: string;
  subscription_status: string;
  ai_features_enabled: boolean;
  products: UsageCounter;
  campaign_recommendations: UsageCounter;
  image_analyses: UsageCounter;
  active_qr_campaigns: UsageCounter;
  team_members: UsageCounter;
}

export interface Plan {
  code: string;
  name: string;
  is_premium: boolean;
  product_limit: number;
  monthly_campaign_recommendation_limit: number;
  monthly_image_analysis_limit: number;
  active_qr_campaign_limit: number;
  team_member_limit: number;
  history_days: number | null;
}

export interface Activity {
  id: string;
  actor_user_id: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface TeamMember {
  user_id: string;
  email: string;
  display_name: string;
  role: MembershipRole;
  joined_at: string;
}

export interface TeamInvitation {
  id: string;
  email: string;
  role: 'editor' | 'viewer';
  expires_at: string;
  invite_token: string;
  invite_link: string;
}

export interface TeamInvitationSummary {
  id: string;
  email: string;
  role: 'editor' | 'viewer';
  status: 'pending';
  expires_at: string;
  created_at: string;
}

export interface CampaignDecision {
  source: 'system' | 'user_override';
  can_apply: boolean;
  discount: {
    discount_type: DiscountType;
    value: number;
    amount: number;
    percentage: number;
  };
  discounted_price: number;
  unit_gross_profit: number;
  profit_percentage_on_cost: number | null;
  campaign_start: string | null;
  campaign_end: string | null;
  share_time: string | null;
  platform: string | null;
  reasons: string[];
  warnings: string[];
}

export interface CampaignAlternative {
  rank: number;
  decision: CampaignDecision;
  decision_score: number;
  estimated_additional_revenue: number;
}

export interface CampaignImageAnalysisInput {
  photo_quality_score: number;
  light_score: number;
  sharpness_score: number;
  background_score: number;
  product_visibility_score: number;
  framing_score?: number | null;
}

export interface CampaignCandidateInput {
  campaign_start: string;
  campaign_end: string;
  share_time: string;
  platform: string;
  predicted_success_probability: number;
  expected_sales?: number | null;
}

export interface CampaignMLPredictionInput {
  sales_potential: string;
  stock_risk: string;
  campaign_success_probability: number;
  baseline_expected_sales?: number | null;
  campaign_expected_sales?: number | null;
  suggested_goal?: CampaignGoal | null;
  suggested_goal_confidence?: number | null;
  campaign_candidates?: CampaignCandidateInput[] | null;
}

export interface CampaignRecommendation {
  campaign_id?: string;
  demo_mode?: boolean;
  mode: 'ready' | 'preview';
  status: 'recommended' | 'preview' | 'not_recommended';
  applicable: boolean;
  effective_settings: {
    profit_target_percentage: number;
    max_automatic_discount_percentage: number;
    goals: { goal: CampaignGoal; priority: number }[];
  };
  system_recommendation: CampaignDecision | null;
  alternative_recommendations: CampaignAlternative[];
  final_decision: CampaignDecision | null;
  decision_score: number | null;
  estimated_additional_revenue: number | null;
  main_recommendation_metrics?: {
    decision_score: number | null;
    estimated_additional_revenue: number | null;
  };
  warnings: string[];
  selected_decision_rank?: number | null;
  analysis_mode?: AnalysisMode;
  analysis_run_id?: string;
  analysis_sources?: Record<string, string>;
}

export interface CampaignRecommendationResponse
  extends CampaignRecommendation {
  demo_mode: boolean;
  analysis_mode: AnalysisMode;
  analysis_run_id: string;
  analysis_sources: {
    image_analysis: string;
    ml_prediction: string;
  };
  selected_recommendation?: {
    selection: 'main' | 'alternative' | 'user_override';
    alternative_rank: number | null;
  };
}

export interface CampaignRequest {
  product_id: string;
  profit_target_percentage?: number;
  max_automatic_discount_percentage?: number;
  goals: { goal: CampaignGoal; priority: number }[];
  analysis_mode?: AnalysisMode;
  image_analysis?: CampaignImageAnalysisInput;
  ml_prediction?: CampaignMLPredictionInput;
  demo_mode?: boolean;
}

export interface CampaignRecord {
  id: string;
  product_id: string;
  product_name: string;
  status: string;
  discount_type: DiscountType | null;
  discount_value: JsonNumber | null;
  discounted_price: JsonNumber | null;
  owner_override: boolean;
  public_code: string | null;
  published_at: string | null;
  qr_view_count: number;
  redemption_count: number;
  sold_quantity: number;
  realized_revenue: JsonNumber;
  performance_notes: string | null;
  goals: { goal: CampaignGoal; priority: number }[];
  decision_details: CampaignRecommendation;
  created_at: string;
  updated_at: string;
}

export interface CampaignTexts {
  instagram: string;
  whatsapp: string;
  web: string;
}

export interface CampaignPublication {
  campaign_id: string;
  status: 'active' | 'scheduled' | 'ended';
  public_code: string;
  public_link: string;
  qr_image_url: string;
  texts: CampaignTexts;
  published_at: string;
  qr_view_count: number;
  redemption_count: number;
}

export interface CampaignPerformance {
  campaign_id: string;
  qr_view_count: number;
  redemption_count: number;
  sold_quantity: number;
  realized_revenue: JsonNumber;
  estimated_additional_revenue: JsonNumber | null;
  performance_notes: string | null;
  updated_at: string;
}

export interface PublicCoupon {
  public_code: string;
  business_name: string;
  product_name: string;
  status: 'active' | 'scheduled' | 'ended';
  is_redeemable: boolean;
  discount_type: DiscountType;
  discount_value: JsonNumber;
  discount_amount: JsonNumber;
  discount_percentage: JsonNumber;
  original_price: JsonNumber;
  discounted_price: JsonNumber;
  campaign_start: string | null;
  campaign_end: string | null;
  public_link: string;
  qr_image_url: string;
}

export interface VerificationDispatch {
  channel: 'email' | 'phone';
  expires_at: string;
  message: string;
  development_secret: string | null;
}

export interface VerificationStatus {
  email_verified: boolean;
  phone_verified: boolean;
  free_plan_activated: boolean;
}

export type DeviceType = 'SMARTPHONE' | 'LAPTOP';
export type FaultCategory =
  | 'SCREEN_DAMAGE'
  | 'TOUCHSCREEN_FAILURE'
  | 'BATTERY_ISSUE'
  | 'CHARGING_PORT_OR_ADAPTER'
  | 'CAMERA_ISSUE'
  | 'SPEAKER_OR_MICROPHONE'
  | 'LIQUID_CONTACT'
  | 'SOFTWARE_ISSUE'
  | 'DEVICE_NOT_POWERING_ON'
  | 'OVERHEATING'
  | 'SLOW_PERFORMANCE'
  | 'DISK_FAILURE'
  | 'RAM_ISSUE'
  | 'KEYBOARD_OR_TOUCHPAD'
  | 'SOFTWARE_INSTALLATION'
  | 'OTHER';

export type ServiceRequestStatus =
  | 'NEW'
  | 'ANALYZED'
  | 'QUOTATION_CREATED'
  | 'WAITING_CUSTOMER_APPROVAL'
  | 'APPROVED'
  | 'APPOINTMENT_SCHEDULED'
  | 'IN_PROGRESS'
  | 'WAITING_FOR_PART'
  | 'COMPLETED'
  | 'REJECTED'
  | 'CANCELLED';

export interface CustomerPayload {
  full_name: string;
  phone: string;
  email?: string | null;
  notes?: string | null;
  whatsapp_consent?: boolean;
  sms_consent?: boolean;
  preferred_notification_channel?: string;
}

export interface Customer extends CustomerPayload {
  id: string;
  business_id: string;
  email: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ServiceRequestPayload {
  customer_id: string;
  device_type: DeviceType;
  brand?: string | null;
  model?: string | null;
  serial_number?: string | null;
  fault_category: FaultCategory;
  customer_description: string;
  device_operational: boolean;
  touchscreen_operational?: boolean | null;
  charging_operational?: boolean | null;
  data_loss_risk: boolean;
  liquid_contact: boolean;
  battery_swelling: boolean;
  overheating: boolean;
  burning_smell: boolean;
  electrical_hazard: boolean;
  damage_visible_by_user?: boolean | null;
  preferred_date?: string | null;
  preferred_time?: string | null;
  urgent_requested: boolean;
}

export interface ServiceRequest extends ServiceRequestPayload {
  id: string;
  business_id: string;
  tracking_code: string;
  status: ServiceRequestStatus;
  pool_status?: 'OPEN' | 'CLAIMED' | 'CANCELLED';
  assignment_mode?: 'POOL' | 'DIRECT';
  public_token?: string;
  service_request?: any;
  notification_outcome?: any;
  created_at: string;
  updated_at: string;
}

export interface RequestImage {
  id: string;
  business_id: string;
  service_request_id: string;
  version_number: number;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  width_pixels: number;
  height_pixels: number;
  is_current: boolean;
  created_at: string;
}

export interface ImageAssessment {
  id: string;
  business_id: string;
  service_request_id: string;
  request_image_id: string;
  analysis_mode: AnalysisMode;
  status: 'completed' | 'failed';
  contract_version: string;
  algorithm_version: string | null;
  light_score: number | null;
  sharpness_score: number | null;
  resolution_score: number | null;
  total_quality_score: number | null;
  photo_sufficient: boolean | null;
  damage_visibility_summary: string;
  provider_latency_ms: number;
  error_code: string | null;
  error_message: string | null;
  created_at: string;
}

export interface ServiceCatalogPayload {
  device_type: DeviceType | null;
  brand: string | null;
  model: string | null;
  fault_category: FaultCategory;
  service_name: string;
  minimum_price: JsonNumber;
  maximum_price: JsonNumber;
  minimum_duration_minutes: number;
  maximum_duration_minutes: number;
  required_part: string | null;
  is_active: boolean;
}

export interface ServiceCatalogItem extends ServiceCatalogPayload {
  id: string;
  business_id: string;
  created_at: string;
  updated_at: string;
}

export type CatalogMatchLevel = 'model' | 'brand' | 'device' | 'fault' | 'none';
export type SafetyLevel = 'low' | 'medium' | 'high' | 'critical';

export interface Estimation {
  id: string;
  business_id: string;
  service_request_id: string;
  catalog_item_id: string | null;
  photo_assessment_id: string | null;
  rule_version: string;
  catalog_match_level: CatalogMatchLevel;
  minimum_price: JsonNumber | null;
  maximum_price: JsonNumber | null;
  minimum_duration_minutes: number | null;
  maximum_duration_minutes: number | null;
  urgency_score: number;
  urgency_level: 'normal' | 'high' | 'critical';
  safety_score: number;
  safety_level: SafetyLevel;
  difficulty_score: number;
  difficulty_level: 'low' | 'medium' | 'high';
  confidence_score: number;
  requires_manual_review: boolean;
  photo_sufficient: boolean | null;
  reasons: string[];
  warnings: string[];
  created_at: string;
}

export interface Quotation {
  id: string;
  business_id: string;
  service_request_id: string;
  estimation_id: string;
  quotation_number: string;
  status: 'draft' | 'waiting_customer' | 'approved' | 'rejected';
  quoted_price: JsonNumber | null;
  quoted_duration_minutes: number | null;
  message: string;
  created_at: string;
  updated_at: string;
}

export interface QuotationUpdatePayload {
  quoted_price?: number | null;
  quoted_duration_minutes?: number | null;
  message?: string;
}

export interface StatusHistory {
  id: string;
  business_id: string;
  service_request_id: string;
  previous_status: ServiceRequestStatus | null;
  new_status: ServiceRequestStatus;
  changed_by_user_id: string;
  note: string | null;
  created_at: string;
}

export interface AppointmentSuggestion {
  assigned_user_id: string;
  assigned_user_name: string;
  starts_at: string;
  ends_at: string;
  duration_minutes: number;
}

export interface Appointment {
  id: string;
  business_id: string;
  service_request_id: string;
  assigned_user_id: string;
  assigned_user_name: string;
  starts_at: string;
  ends_at: string;
  status: 'scheduled' | 'cancelled' | 'completed';
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkOrder {
  id: string;
  business_id: string;
  service_request_id: string;
  assigned_user_id: string;
  assigned_user_name: string;
  priority: 'normal' | 'urgent';
  status:
    | 'APPROVED'
    | 'APPOINTMENT_SCHEDULED'
    | 'IN_PROGRESS'
    | 'WAITING_FOR_PART'
    | 'COMPLETED'
    | 'CANCELLED';
  notes: string | null;
  actual_price: JsonNumber | null;
  actual_duration_minutes: number | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkOrderUpdatePayload {
  assigned_user_id?: string;
  notes?: string | null;
  actual_price?: number | null;
  actual_duration_minutes?: number | null;
}

export interface DashboardSummary {
  today_appointments: number;
  pending_requests: number;
  quotations_sent: number;
  in_progress_jobs: number;
  completed_jobs: number;
  today_completed_jobs: number;
  revenue_amount: JsonNumber;
  revenue_kind: 'actual' | 'estimated' | 'none';
  today_actual_revenue: JsonNumber;
  today_estimated_revenue: JsonNumber;
}

export interface DashboardAppointment {
  id: string;
  service_request_id: string;
  tracking_code: string;
  customer_name: string;
  device_name: string;
  assigned_user_name: string;
  starts_at: string;
  ends_at: string;
  status: 'scheduled';
}

export interface DashboardToday {
  upcoming_appointments: DashboardAppointment[];
}
export interface CustomerProfile {
  id: string;
  full_name: string;
  phone: string;
  city?: string;
  district?: string;
}
export interface CustomerProfileUpdate {
  full_name?: string;
  phone?: string | null;
  city?: string;
  district?: string;
}
export interface ActiveBusiness {
  id: string;
  name: string;
  city: string;
  district: string;
}
export interface CustomerServiceRequestPayload {
  device_brand: string;
  device_model: string;
  problem_description: string;
  assignment_mode: 'POOL' | 'DIRECT';
  requested_business_id?: string | null;
}
