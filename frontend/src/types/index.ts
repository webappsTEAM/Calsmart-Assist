// CALDIM IntelliSolve AI — Core TypeScript Types

export interface Visitor {
  id: string;
  full_name: string;
  company_name: string;
  industry: string;
  designation: string;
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
  mobile: string;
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
  started_at: string;
  is_active: boolean;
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
  error_message?: string;
  created_at: string;
  processed_at?: string;
  download_url: string;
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

export interface ConversationMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  created_at: string;
  diagram?: DiagramSpec;
  chart?: ChartSpec;
  recommendations?: ProductRecommendation[];
  cost_comparison?: CostComparison;
  quick_replies?: string[];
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
}

export interface DiagnosticFinding {
  id: string;
  finding_type: 'fact' | 'hypothesis' | 'unknown' | 'pain_point';
  title: string;
  description: string;
  confidence: number;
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
  created_at: string;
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
