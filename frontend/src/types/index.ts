// CAL SmartAssist — Core TypeScript Types

export interface Visitor {
  id: string;
  full_name: string;
  company_name: string;
  industry: string;
  designation: string;
  company_size?: string;
  operational_scale?: string;
  preferred_contact_method?: string;
  visitor_mode?: 'anonymous' | 'registered';
  visitor_category?: 'general_visitor' | 'student_academic' | 'business_prospect' | 'returning_business';
  business_intent?: string;
  email_verification_status?: 'NOT_PROVIDED' | 'PENDING_VERIFICATION' | 'VERIFIED' | 'INVALID';
  email_masked?: string;
  has_email_summary_consent?: boolean;
  consents?: Record<string, boolean>;
  is_anonymized?: boolean;
  mobile?: string;
  email?: string;
  primary_mobile?: string;
  primary_email?: string;
  created_at: string;
}

export interface VisitorRegistrationData {
  full_name: string;
  company_name: string;
  industry: string;
  designation: string;
  mobile?: string;
  email: string;
  consent_storage: boolean;
  consent_email: boolean;
  consent_marketing?: boolean;
}

export interface VisitorSession {
  id: string;
  visitor_id: string;
  expo_day_number: number;
  expo_event_name: string;
  access_mode?: RegistrationMode;
  started_at: string;
  is_active: boolean;
  session_token?: string;
}

export interface ProductCapability {
  id: string;
  name: string;
  description: string;
  is_verified: boolean;
  limitations?: string;
  source_reference?: string;
}

export interface ProductMedia {
  id: string;
  media_type: 'image' | 'video' | 'demo' | 'brochure';
  title: string;
  url: string;
  thumbnail_url?: string;
  is_approved: boolean;
}

export interface Product {
  id: string;
  name: string;
  slug: string;
  category: string;
  tagline: string;
  description: string;
  status: 'draft' | 'approved' | 'archived';
  maturity: 'ga' | 'beta' | 'planned';
  industries: string[];
  client_references?: string[];
  website_url?: string;
  demo_url?: string;
  capabilities: ProductCapability[];
  media: ProductMedia[];
}

export type FitClassification = 
  | 'direct_fit'
  | 'fit_with_customization'
  | 'partial_fit'
  | 'supporting_product'
  | 'not_suitable'
  | 'insufficient_documentation'
  | 'future_planned'
  | 'no_appropriate_fit';

export interface ProductRecommendation {
  id: string;
  product_id?: string;
  product_name: string;
  fit_classification: FitClassification;
  fit_label: string;
  rationale: string;
  evidence_points: string[];
  gaps: string[];
  requires_staff_review: boolean;
  confidence_score: number;
}

export interface DiagramNode {
  id: string;
  label: string;
  sublabel?: string;
  type?: 'source' | 'process' | 'decision' | 'output' | 'system';
  color?: string;
}

export interface DiagramEdge {
  from: string;
  to: string;
  label?: string;
  style?: 'solid' | 'dashed';
}

export interface DiagramSpec {
  id?: string;
  title: string;
  diagram_type: 'flowchart' | 'architecture' | 'process' | 'timeline' | 'comparison';
  nodes: DiagramNode[];
  edges?: DiagramEdge[];
  summary?: string;
}

export interface ChartDataPoint {
  label: string;
  value: number;
  secondary_value?: number;
  unit?: string;
}

export interface ChartSpec {
  title: string;
  chart_type: 'bar' | 'line' | 'pie';
  data: ChartDataPoint[];
  primary_label?: string;
  secondary_label?: string;
  unit?: string;
}

export interface CostComparison {
  traditional_cost: number;
  caldim_solution_cost: number;
  annual_savings: number;
  estimated_roi_months: number;
  tco_breakdown: {
    setup: number;
    licensing: number;
    hosting: number;
    integration: number;
    support: number;
    training: number;
  };
  assumptions: string[];
}

export interface UploadedDocument {
  id: string;
  original_filename: string;
  file_type: string;
  file_extension: string;
  file_size: number;
  file_size_formatted: string;
  is_image?: boolean;
  validation_status: 'validating' | 'valid' | 'rejected';
  processing_status: 'pending' | 'processing' | 'ready' | 'failed';
  text_summary: string;
  extracted_text?: string;
  error_message?: string;
  created_at: string;
  processed_at?: string;
  expires_at?: string | null;
  remaining_seconds?: number | null;
  status?: 'active' | 'expired' | 'deleted';
  deleted_at?: string | null;
  retention_policy_version?: string;
  download_url: string;
}

export interface MessageAttachment {
  id: string;
  original_filename: string;
  file_type: string;
  file_extension?: string;
  file_size?: number;
  file_size_formatted: string;
  download_url: string;
  is_image?: boolean;
  text_summary?: string;
  extracted_text?: string;
  validation_status?: 'validating' | 'valid' | 'rejected';
  processing_status?: 'pending' | 'processing' | 'ready' | 'failed';
  expires_at?: string | null;
  remaining_seconds?: number | null;
  status?: 'active' | 'expired' | 'deleted';
  created_at?: string;
}

export interface MobileUploadSession {
  id: string;
  status: 'created' | 'connected' | 'uploading' | 'completed' | 'expired' | 'revoked';
  expires_at: string;
  is_active: boolean;
  visitor_name: string;
  company_name: string;
  documents: UploadedDocument[];
  remaining_seconds?: number;
}

export interface VisualInspectionTag {
  label: string;
  severity?: 'warning' | 'info' | 'danger';
  top_percent?: number;
  left_percent?: number;
}

export interface VisualInspection {
  image_url?: string;
  tags?: (string | VisualInspectionTag)[];
  observations?: string[];
  recommended_solution?: string;
  solution_architecture_summary?: string;
  estimated_benefits?: string[];
}

export interface VisualNode {
  id: string;
  label: string;
  sublabel?: string;
  type?: string;
  operation?: string;
  inputs?: string[];
  outputs?: string[];
  condition?: string;
  dependencies?: string[];
}

export interface ArchitectureLayer {
  name: string;
  badge?: string;
  description?: string;
  items: string[];
  responsibilities?: Record<string, string>;
  protocols?: Record<string, string>;
}

export interface ModulePillar {
  id: string;
  name: string;
  badge?: string;
  description?: string;
  submodules: Array<{
    name: string;
    details: string;
    standalone?: boolean;
    dependencies?: string[];
  }>;
}

export interface FeatureItem {
  name: string;
  purpose: string;
  module: string;
  inputs?: string[];
  outputs?: string[];
  dependencies?: string[];
  supported_operations?: string[];
}

export interface FeatureGroup {
  category: string;
  features: FeatureItem[];
}

export interface UseCaseScenario {
  actor: string;
  role_badge?: string;
  existing_problem: string;
  proposed_process: string;
  system_interaction: string;
  expected_outcome: string;
}

export interface WorkflowStage {
  id: string;
  title: string;
  color?: 'blue' | 'green' | 'yellow' | 'purple' | 'teal' | string;
  items: string[];
}

export interface RecommendedApproach {
  product_name: string;
  extension_label?: string;
}

export interface SolutionPresentationTabSpec {
  type: 'workflow' | 'architecture' | 'modules' | 'features' | 'use_cases' | 'roadmap' | 'comparison' | 'er_diagram';
  title: string;
  subtitle?: string;
  description?: string;
  format?: 'mermaid' | 'layers' | 'tree' | 'cards' | 'scenarios' | 'roadmap' | 'comparison_matrix';
  mermaid_code?: string;
  nodes?: VisualNode[];
  stages?: WorkflowStage[];
  closed_loop_label?: string;
  layers?: ArchitectureLayer[];
  pillars?: ModulePillar[];
  feature_groups?: FeatureGroup[];
  scenarios?: UseCaseScenario[];
  phases?: RoadmapPhase[];
  comparison_data?: Array<{ parameter: string; current_manual: string; caldim_proposed: string; impact: string }>;
  key_takeaways?: string[];
  evidence_badge?: string;
  grounding_source?: string;
  is_verified?: boolean;
}

export interface VisualRepresentationSpec {
  should_generate?: boolean;
  type: 'workflow' | 'architecture' | 'roadmap' | 'feature_breakdown' | 'modules' | 'features' | 'use_case' | 'use_cases' | 'er_diagram' | 'comparison';
  title: string;
  subtitle?: string;
  description?: string;
  format?: 'mermaid' | 'comparison_matrix' | 'layers' | 'tree' | 'cards' | 'scenarios' | 'roadmap';
  mermaid_code?: string;
  nodes?: VisualNode[];
  stages?: WorkflowStage[];
  closed_loop_label?: string;
  edges?: Array<{ from: string; to: string; label?: string }>;
  metrics?: Array<{
    label: string;
    value: string;
    change?: string;
    source?: string;
    evidence_type?: 'verified_actual' | 'source_supported_benchmark' | 'estimated_projection' | 'illustrative_example' | 'unknown' | string;
    evidence_label?: string;
  }>;
  key_highlights?: string[];
  recommended_approach?: RecommendedApproach;
  key_takeaways?: string[];
  comparison_data?: Array<{ parameter: string; current_manual: string; caldim_proposed: string; impact: string }>;
  follow_up_questions?: string[];

  // Multi-tab presentation enhancements
  active_tab?: 'workflow' | 'architecture' | 'modules' | 'features' | 'use_cases' | 'roadmap' | string;
  available_tabs?: string[];
  tabs_data?: Record<string, SolutionPresentationTabSpec>;
  ai_introduction?: string;
  outcomes_label?: string;
  evidence_badge?: string;
  grounding_source?: string;
  is_verified?: boolean;
}

export interface RoadmapPhase {
  phase_number: number;
  name: string;
  duration: string;
  description: string;
  status?: 'completed' | 'in_progress' | 'upcoming';
  activities?: string[];
  deliverables?: string[];
  dependencies?: string[];
  risks?: string[];
}

export interface ConversationListItem {
  id: string;
  title: string;
  status: 'active' | 'completed' | 'archived';
  topic_summary: string;
  created_at: string;
  updated_at: string;
  last_message_preview: string;
  last_message_time: string;
  message_count: number;
  industry?: string;
  has_attachments?: boolean;
  product?: ProductScope | null;
}

export interface ProductIntroductionSection {
  key: string;
  title: string;
  summary: string;
  detail?: string;
  sources?: string[];
}

export interface ProductIntroductionSpec {
  title: string;
  header?: string;
  sections: ProductIntroductionSection[];
  note?: string;
}

export type SolutionSuitability = 'confirmed_fit' | 'partial_fit' | 'candidate' | 'no_supported_fit' | 'custom_development';

/** Evidence-based product card for a general consultation (built by the server, never by the model). */
export interface SolutionRecommendation {
  product_id: string;
  product_name: string;
  slug: string;
  category: string;
  overview: string;
  designed_for?: string;
  why?: string;
  limitation?: string;
  suitability: SolutionSuitability;
  suitability_label: string;
  is_custom_development?: boolean;
  requirements: { id: string; label: string; level: string; level_label: string }[];
  features: { title: string; level: string; description?: string }[];
  additional_features?: { title: string; level: string; description?: string }[];
  missing: string[];
  approved_evidence: unknown;
  automation_opportunities?: string[];
  potential_integrations?: string[];
  expected_benefits?: string[];
  feasibility_considerations?: string[];
  action_label?: string;
}

export interface ConversationMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  created_at: string;
  sequence_number?: number;
  user_message_id?: string;
  queue_status?: 'pending' | 'queued' | 'processing' | 'completed' | 'failed';
  queued_id?: string;
  is_fallback?: boolean;
  diagram?: DiagramSpec;
  chart?: ChartSpec;
  recommendations?: ProductRecommendation[];
  cost_comparison?: CostComparison;
  quick_replies?: string[];
  visual_inspection?: VisualInspection;
  visual_representation?: VisualRepresentationSpec;
  /** Structured, document-derived product introduction (product chats only). */
  product_introduction?: ProductIntroductionSpec;
  /** Concise plain-text narration for speech; the full answer stays in `content`. */
  speech_text?: string;
  /** Documents the answer is based on, shown once at the end of a product-chat reply. */
  supporting_sources?: string[];
  solution_recommendations?: SolutionRecommendation[];
  solution_plan?: Record<string, unknown> | null;
  /** Closing question of a consultation answer; shown after the product cards. */
  follow_up_question?: string | null;
  intent?: 'general_knowledge' | 'business_consultation' | 'caldim_product_inquiry' | 'product_comparison' | 'product_recommendation' | string;
  knowledge_sources?: string[];
  feedback?: 'helpful' | 'not_helpful' | null;
  regenerated_at?: string | null;
  regenerate_count?: number;
  attachments?: MessageAttachment[];
  user_attachments?: MessageAttachment[];
  context_state?: {
    industry?: string;
    current_focus?: string;
    known_so_far?: string;
    still_to_clarify?: string;
    stage?: string;
    product_fit_status?: string;
    product_fit_title?: string;
    product_fit_message?: string;
  };
  metadata?: Record<string, any>;
  is_initial_greeting?: boolean;
  is_error?: boolean;
  /** Deterministic introduction of a product-specific chat. */
  is_product_introduction?: boolean;
  /** Product a product-specific chat message belongs to (authoritative backend id). */
  product_scope?: ProductScope | null;
  /** Offered when a product chat is asked about a different product; never switched silently. */
  product_switch?: ProductScope | null;
}

export interface ProductScope {
  id: string;
  name: string;
  slug: string;
  category: string;
}

export interface ProductChatOpenResult {
  conversation_id: string;
  title: string;
  product: ProductScope;
  resumed: boolean;
  greeting: string;
  initial_message: ConversationMessage | null;
}

export interface QueuedMessageItem {
  id: string;
  sequence_number: number;
  content: string;
  status: 'pending' | 'queued' | 'processing' | 'completed' | 'failed' | 'cancelled';
  retry_count: number;
  user_message_id?: string | null;
  assistant_message_id?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface ConversationQueueStatus {
  conversation_id: string;
  total_queued: number;
  pending_count: number;
  is_processing: boolean;
  processing_item_id?: string | null;
  items: QueuedMessageItem[];
}

export interface DiagnosticFinding {
  id: string;
  finding_type: 'fact' | 'hypothesis' | 'unknown' | 'pain_point';
  title: string;
  description: string;
  confidence: number;
}

export interface ExtractedBusinessFieldItem {
  field_name: string;
  field_value: string;
  provenance: 'CONFIRMED' | 'INFERRED' | 'UNKNOWN' | 'DECLINED';
  confidence: number;
  verified_status: string;
  version: number;
  updated_at: string;
}

export interface VisitorIntentSummary {
  visitor_intent: string;
  visitor_role_hypothesis: string;
  confidence_score: number;
  confidence_band: 'LOW' | 'MEDIUM' | 'HIGH';
  supporting_evidence: string[];
  business_relevance_score: number;
  needs_clarification: boolean;
  clarification_question: string;
}

export interface ConversationCompletionResult {
  success: boolean;
  conversation_id: string;
  completion_state:
    | 'active'
    | 'completed_anonymous'
    | 'completed_academic'
    | 'completed_business_no_followup'
    | 'completed_business_verified';
  completion_title: string;
  completion_message: string;
  next_steps: string[];
  visitor_category: string;
  email_verification_status: string;
  follow_up_offer_state: 'not_offered' | 'offered' | 'accepted' | 'declined';
}

export interface ConsultationState {
  id: string;
  conversation_id: string;
  current_phase: 'discovery' | 'diagnosis' | 'recommendation' | 'proposal_ready';
  discovered_industry?: string;
  current_focus?: string;
  known_so_far?: string;
  still_to_clarify?: string;
  product_fit_status?: 'pending' | 'evaluating' | 'fit_found' | 'no_fit';
  product_fit_title?: string;
  product_fit_message?: string;
  core_pain_point?: string;
  root_cause?: string;
  facts: string[];
  hypotheses: string[];
  unknowns: string[];
  pending_questions: string[];
  implementation_roadmap?: RoadmapPhase[];
  status_label?: string;
  visitor_category?: string;
  visitor_mode?: 'anonymous' | 'registered';
  email_verification_status?: 'NOT_PROVIDED' | 'PENDING_VERIFICATION' | 'VERIFIED' | 'INVALID';
  follow_up_offer_state?: 'not_offered' | 'offered' | 'accepted' | 'declined';
  completion_state?: string;
  visitor_intent?: VisitorIntentSummary | null;
  extracted_fields?: ExtractedBusinessFieldItem[];
}

export interface GeneratedProposal {
  id: string;
  conversation_id: string;
  visitor_id: string;
  title: string;
  executive_summary: string;
  business_problem: string;
  proposed_solution: string;
  caldim_fit_summary: string;
  implementation_timeline_weeks: number;
  estimated_tco?: string;
  estimated_roi?: string;
  access_token: string;
  created_at: string;
}

export interface LeadItem {
  id: string;
  visitor_name: string;
  company_name: string;
  industry: string;
  designation: string;
  mobile: string;
  email: string;
  status: 'new' | 'contacted' | 'demo_scheduled' | 'qualified' | 'converted';
  priority: 'high' | 'medium' | 'low';
  last_visited_day: number;
  visits_count: number;
  recommended_products: string[];
  assigned_to?: string;
  notes?: string;
  created_at: string;
}

export interface CommandCenterMetrics {
  expo_name: string;
  current_day_number: number;
  registration_mode?: RegistrationMode;
  registration_analytics?: RegistrationAnalyticsData;
  days: {
    day_number: number;
    date: string;
    theme: string;
    is_current: boolean;
  }[];
  kpis: {
    total_users: { value: number; change_label: string; trend: 'up' | 'down' | 'neutral' };
    new_users: { value: number; change_label: string; trend: 'up' | 'down' | 'neutral' };
    returning_users: { value: number; change_label: string; trend: 'up' | 'down' | 'neutral' };
    unique_users: { value: number; change_label: string; trend: 'up' | 'down' | 'neutral' };
    total_sessions: { value: number; change_label: string; trend: 'up' | 'down' | 'neutral' };
    emails_sent: { value: number; change_label: string; trend: 'up' | 'down' | 'neutral' };
    api_usage: {
      used: number;
      total_quota: number;
      remaining: number;
      usage_pct: number;
      label: string;
    };
  };
  user_trend: {
    day: string;
    day_number: number;
    date: string;
    new_users: number;
    returning_users: number;
    unique_users: number;
  }[];
  user_composition: {
    unique_users: number;
    new_users?: number;
    returning_users?: number;
    new_users_pct: number;
    returning_users_pct: number;
    others_pct: number;
  };
  industry_distribution: {
    industry: string;
    pct: number;
    count: number;
  }[];
  api_usage_trend: {
    day: string;
    requests: number;
    formatted: string;
  }[];
  api_limits: {
    total_quota: number;
    used: number;
    remaining: number;
    usage_pct: number;
  };
  email_communication: {
    total_sent: number;
    delivered: number;
    delivered_pct: number;
    failed: number;
    failed_pct: number;
    pending: number;
  };
  recent_emails: {
    id: string;
    subject: string;
    category?: string;
    recipient?: string;
    status: string;
    time: string;
  }[];
  live_activity: {
    id: string;
    time: string;
    type: string;
    title: string;
    icon: string;
  }[];
  refreshed_at: string;
}

export interface CommandCenterVisitor {
  id: string;
  full_name: string;
  company_name: string;
  industry: string;
  designation: string;
  primary_mobile: string;
  primary_email: string;
  visits_count: number;
  conversations_count: number;
  first_visit: string;
  last_visit: string;
  lead_status: string;
  priority: string;
  notes?: string;
}

export interface CommandCenterEmail {
  id: string;
  subject: string;
  category: string;
  recipient: string;
  visitor_name: string;
  status: string;
  body_preview: string;
  created_at: string;
}

export interface ApiLimitDetails {
  provider: string;
  total_quota: number;
  used_requests: number;
  remaining: number;
  usage_pct: number;
  warning_threshold_pct: number;
  critical_threshold_pct: number;
  per_visitor_limit: number;
  per_session_limit: number;
  token_quota?: number;
  daily_budget_usd?: number;
  alerts_enabled: boolean;
  avg_latency_ms?: number;
  total_tokens?: number;
  status?: string;
}

export type RegistrationMode = 'registered' | 'walk_in';

export interface ExpoEventDayConfig {
  id?: string;
  day_number: number;
  date: string;
  theme: string;
  is_current: boolean;
  registered_count?: number;
}

export interface RegistrationFieldConfig {
  id?: string;
  field_key: string;
  label: string;
  field_type: 'text' | 'email' | 'tel' | 'select' | 'textarea';
  placeholder: string;
  options: string[];
  is_enabled: boolean;
  is_required: boolean;
  is_system: boolean;
  display_order: number;
}

export interface VisitorRegistrationItem {
  id: string;
  visitor_id: string;
  visitor_name: string;
  company_name: string;
  industry: string;
  designation: string;
  email: string;
  mobile: string;
  business_interest?: string;
  event_id: string;
  event_name: string;
  day_number?: number | null;
  session_id?: string | null;
  registration_mode: RegistrationMode;
  status: 'confirmed' | 'checked_in' | 'cancelled';
  entry_channel: 'kiosk' | 'qr_mobile' | 'staff';
  field_values: Record<string, string>;
  registered_at: string;
  cancelled_at?: string | null;
  cancellation_reason?: string;
}

export interface RegistrationAnalyticsData {
  registration_mode: RegistrationMode;
  selected_scope: string;
  total_registered_visitors: number;
  total_active_registrations: number;
  cancelled_registrations: number;
  walk_in_visitor_count: number;
  walk_in_session_count: number;
  engaged_registered_visitors: number;
  registration_conversion_pct: number;
  per_day: {
    day_number: number;
    date: string | null;
    theme: string;
    is_current: boolean;
    registered_count: number;
    cancelled: number;
    walk_in_visitors: number;
  }[];
}

export interface PublicAccessConfigData {
  event: {
    id: string;
    name: string;
    slug: string;
    description: string;
    start_date: string | null;
    end_date: string | null;
    timezone: string;
    current_day_number: number | null;
  };
  kiosk?: {
    brand_name: string;
    support_email: string;
    idle_timeout_seconds: number;
    idle_countdown_seconds: number;
    qr_upload_enabled: boolean;
    auto_cleanup_visitor: boolean;
  };
  retention_policy?: {
    retention_hours: number;
    retention_days: number;
    notice_text: string;
  };
  registration_mode: RegistrationMode;
  require_otp_verification: boolean;
  qr_entry_enabled: boolean;
  registered_instructions: string;
  walk_in_instructions: string;
  updated_at?: string | null;
  days: ExpoEventDayConfig[];
  registration_fields: RegistrationFieldConfig[];
  enabled_fields?: RegistrationFieldConfig[];
}

export interface ExpoConfigData {
  event_id?: string;
  event_name: string;
  event_slug?: string;
  description: string;
  start_date?: string;
  end_date?: string;
  timezone?: string;
  current_day_number: number;
  current_date: string;
  brand_name?: string;
  support_email?: string;
  kiosk_inactivity_seconds: number;
  idle_countdown_seconds?: number;
  session_reset_seconds?: number;
  kiosk_identifier?: string;
  auto_cleanup_visitor?: boolean;
  qr_upload_enabled?: boolean;
  active_gemini_model?: string;
  multimodal_vision_enabled?: boolean;
  image_analysis_enabled?: boolean;
  api_warning_threshold: number;
  registration_mode?: RegistrationMode;
  require_otp_verification?: boolean;
  qr_entry_enabled?: boolean;
  registered_instructions?: string;
  walk_in_instructions?: string;
  days: ExpoEventDayConfig[];
  registration_fields?: RegistrationFieldConfig[];
}

export interface ExpoMetrics {
  total_unique_visitors: number;
  total_visits: number;
  returning_visitors_count: number;
  active_sessions_count: number;
  completed_consultations_count: number;
  proposals_generated_count: number;
  emails_sent_count: number;
  current_day_number: number;
  industry_distribution: Record<string, number>;
  product_interest: Record<string, number>;
}
