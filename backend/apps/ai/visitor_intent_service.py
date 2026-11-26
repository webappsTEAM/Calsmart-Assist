import re
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional


class VisitorIntentCategory:
    BUSINESS_ENQUIRY = 'BUSINESS_ENQUIRY'
    PRODUCT_EXPLORATION = 'PRODUCT_EXPLORATION'
    PARTNERSHIP_ENQUIRY = 'PARTNERSHIP_ENQUIRY'
    PRICING_OR_PROPOSAL_ENQUIRY = 'PRICING_OR_PROPOSAL_ENQUIRY'
    DEMO_REQUEST = 'DEMO_REQUEST'
    ACADEMIC_ENQUIRY = 'ACADEMIC_ENQUIRY'
    STUDENT_LEARNING = 'STUDENT_LEARNING'
    GENERAL_EXPLORATION = 'GENERAL_EXPLORATION'
    CAREER_OR_INTERNSHIP_ENQUIRY = 'CAREER_OR_INTERNSHIP_ENQUIRY'
    UNCLEAR_INTENT = 'UNCLEAR_INTENT'

    BUSINESS_CATEGORIES = {
        BUSINESS_ENQUIRY,
        PRODUCT_EXPLORATION,
        PARTNERSHIP_ENQUIRY,
        PRICING_OR_PROPOSAL_ENQUIRY,
        DEMO_REQUEST,
    }
    NON_COMMERCIAL_CATEGORIES = {
        ACADEMIC_ENQUIRY,
        STUDENT_LEARNING,
        GENERAL_EXPLORATION,
        CAREER_OR_INTERNSHIP_ENQUIRY,
    }


class VisitorRoleHypothesis:
    BUSINESS_OWNER = 'BUSINESS_OWNER'
    OPERATIONS_LEADER = 'OPERATIONS_LEADER'
    IT_TECHNICAL = 'IT_TECHNICAL'
    PROCUREMENT = 'PROCUREMENT'
    PARTNER = 'PARTNER'
    ACADEMIC_FACULTY = 'ACADEMIC_FACULTY'
    STUDENT = 'STUDENT'
    JOB_SEEKER = 'JOB_SEEKER'
    GENERAL_VISITOR = 'GENERAL_VISITOR'
    UNKNOWN = 'UNKNOWN'


@dataclass
class VisitorIntentResult:
    visitor_intent: str
    secondary_intent: str
    visitor_role_hypothesis: str
    visitor_category_suggestion: str
    confidence_score: float
    confidence_band: str
    supporting_evidence: List[str]
    business_relevance_score: float
    recommended_next_action: str
    needs_clarification: bool
    clarification_question: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class VisitorIntentClassifier:
    """
    Classifies WHY the visitor is engaging (role, intent, commercial vs academic/general),
    strictly separated from IntentClassifier (which classifies WHAT domain/topic is discussed).
    Never relies on single generic keywords like "ERP" or "automation" alone to create a business lead.
    """

    HIGH_CONFIDENCE_THRESHOLD = 0.75
    MEDIUM_CONFIDENCE_THRESHOLD = 0.45

    STUDENT_SIGNALS = [
        r'\bi am a student\b', r'\bi\'m a student\b', r'\bfinal year\b', r'\bcollege project\b',
        r'\bmini project\b', r'\bsemester project\b', r'\bthesis\b', r'\bdissertation\b',
        r'\bhomework\b', r'\bassignment\b', r'\bexam\b', r'\bsyllabus\b', r'\bcoursework\b',
        r'\bb\.e\b', r'\bb\.tech\b', r'\bm\.e\b', r'\bmba student\b', r'\bbba\b', r'\bbs\.c\b',
        r'\bpsg tech student\b', r'\bpsg student\b', r'\bpsg college\b', r'\bpsg tech\b',
        r'\bpsg itech\b', r'\bpsg cas\b', r'\bstudent at psg\b', r'\bstudying in psg\b',
        r'\blearning purposes\b', r'\bjust studying\b', r'\bengineering student\b',
        r'\bcollege student\b', r'\bstudying in\b', r'\bstudying at\b', r'\bundergraduate\b',
        r'\bpostgraduate\b', r'\bmy studies\b', r'\bfor our class\b', r'\bclass project\b',
        r'\bcollege symposium\b', r'\bfor presentation in college\b',
    ]

    ACADEMIC_SIGNALS = [
        r'\bresearch paper\b', r'\bprofessor\b', r'\bfaculty\b', r'\bacademic research\b',
        r'\buniversity collaboration\b', r'\bcurriculum\b', r'\blab setup\b', r'\bscholar\b',
        r'\bcase study for class\b', r'\bphd\b', r'\bjournal\b',
    ]

    CAREER_SIGNALS = [
        r'\binternship\b', r'\bjob opening\b', r'\bhiring\b', r'\bvacancy\b', r'\bcareers\b',
        r'\bresume\b', r'\bplacement\b', r'\bfresher\b', r'\bapply for a role\b', r'\brecruitment\b',
        r'\bwork at caldim\b', r'\bjoin caldim\b',
    ]

    CONCEPTUAL_ONLY_PATTERNS = [
        r'^(what is|what are|define|explain|meaning of|understand|how does)\b',
        r'\bi want to understand\b',
        r'\bcan you explain\b',
        r'\bfor knowledge\b',
        r'\bjust curious\b',
        r'\bjust browsing\b',
        r'\bjust looking around\b',
        r'\boverview of caldim\b',
    ]

    PARTNERSHIP_SIGNALS = [
        r'\bpartner with\b', r'\bpartnership\b', r'\breseller\b', r'\bsystem integrator\b',
        r'\bchannel partner\b', r'\bcollaborate commercially\b', r'\bco-sell\b', r'\bdistributorship\b',
    ]

    DEMO_SIGNALS = [
        r'\bdemo\b', r'\bwalkthrough\b', r'\blive preview\b', r'\bpoc\b', r'\bpilot\b',
        r'\bshow me your platform\b', r'\bschedule a demonstration\b', r'\btrial\b',
    ]

    PRICING_PROPOSAL_SIGNALS = [
        r'\bpricing\b', r'\bcost\b', r'\bquote\b', r'\bquotation\b', r'\bbudget\b',
        r'\bproposal\b', r'\brfp\b', r'\btender\b', r'\broi estimate\b', r'\blicense fee\b',
        r'\bcommercials\b', r'\bimplementation timeline\b',
    ]

    FIRST_PERSON_BUSINESS_CONTEXT = [
        r'\bour company\b', r'\bmy company\b', r'\bour factory\b', r'\bour plant\b',
        r'\bour warehouse\b', r'\bmy business\b', r'\bour business\b', r'\bour shopfloor\b',
        r'\bour team\b', r'\bour mill\b', r'\bour enterprise\b', r'\bwe manufacture\b',
        r'\bwe run\b', r'\bwe operate\b', r'\bwe manage\b', r'\bwe have \d+\b',
        r'\bour employees\b', r'\bour workers\b', r'\bour shifts\b', r'\bour fleet\b',
        r'\bi own a\b', r'\bour organization\b', r'\bour unit\b',
        r'\bi want to recruit\b', r'\bwe want to recruit\b', r'\bi wanna recruit\b',
        r'\blooking to recruit\b', r'\blooking to hire\b', r'\bfor my company\b',
        r'\bfor our company\b', r'\bfor my business\b', r'\bfor our business\b',
        r'\bmy software company\b', r'\bour software company\b', r'\bfor my firm\b',
        r'\bfor our firm\b', r'\bwe need a solution for\b', r'\bi need a solution for\b',
        r'\bwe are looking for a solution\b', r'\bfor our operations\b',
    ]

    OPERATIONAL_PAIN_EVIDENCE = [
        r'\bstruggling with\b', r'\bbottleneck\b', r'\bmanual\b', r'\bspreadsheet\b', r'\bexcel\b',
        r'\bpaperwork\b', r'\bdelay\b', r'\bdowntime\b', r'\bscrap\b', r'\bdefect\b',
        r'\battendance\b', r'\bpayroll\b', r'\bcompliance\b', r'\binventory\b', r'\bdispatch\b',
        r'\bprocurement\b', r'\bvendor\b', r'\breconcil\b', r'\btracking\b', r'\baudit\b',
        r'\bautomate\b', r'\bdigitize\b', r'\boptimize\b', r'\breplace\b', r'\bmigrate\b',
        r'\bneed a solution\b', r'\blooking for a system\b', r'\blooking to implement\b',
    ]

    CALDIM_PRODUCT_MENTIONS = [
        'cal logistics', 'callogistics', 'calems', 'cal ems', 'caltims', 'cal tims',
        'caltrack', 'cal track', 'calbuy', 'cal buy', 'texora', 'intellisolve',
        'ai beauty consultant', 'beauty consultant', 'calcart', 'cal cart', 'calrims', 'cal rims',
    ]

    def _band(self, score: float) -> str:
        if score >= self.HIGH_CONFIDENCE_THRESHOLD:
            return 'HIGH'
        if score >= self.MEDIUM_CONFIDENCE_THRESHOLD:
            return 'MEDIUM'
        return 'LOW'

    def _match_patterns(self, text: str, patterns: List[str]) -> List[str]:
        hits = []
        for pat in patterns:
            m = re.search(pat, text, flags=re.IGNORECASE)
            if m:
                hits.append(m.group(0).strip())
        return hits

    def classify(
        self,
        user_message: str,
        recent_messages: Optional[List[Any]] = None,
        visitor_profile: Optional[Dict[str, Any]] = None,
        topic_intent_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        msg = (user_message or '').strip()
        msg_lower = msg.lower()
        recent_user_texts = [
            getattr(m, 'content', '') if not isinstance(m, dict) else m.get('content', '')
            for m in (recent_messages or [])
            if (getattr(m, 'role', None) or (m.get('role') if isinstance(m, dict) else None)) == 'user'
        ]
        combined_text = ' '.join(recent_user_texts[-4:] + [msg]).lower().strip()

        profile_company = ((visitor_profile or {}).get('company_name') or '').strip().lower()
        profile_desig = ((visitor_profile or {}).get('designation') or '').strip().lower()
        profile_role_text = f"{profile_company} {profile_desig}".strip()

        evidence: List[str] = []

        # 1. Career / Internship check
        career_hits = self._match_patterns(combined_text, self.CAREER_SIGNALS)
        if career_hits:
            evidence.extend([f"career_signal:{h}" for h in career_hits[:3]])
            conf = 0.88 if len(career_hits) >= 2 else 0.78
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.CAREER_OR_INTERNSHIP_ENQUIRY,
                secondary_intent='',
                visitor_role_hypothesis=VisitorRoleHypothesis.JOB_SEEKER,
                visitor_category_suggestion='student_academic',
                confidence_score=conf,
                confidence_band=self._band(conf),
                supporting_evidence=evidence,
                business_relevance_score=0.05,
                recommended_next_action='share_career_info',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        # 2. Student / Academic signals (check BEFORE product/business fallback so "What is ERP? I am a student" stays academic)
        student_hits = self._match_patterns(combined_text, self.STUDENT_SIGNALS)
        if not student_hits and any(w in profile_role_text for w in ['student', 'intern', 'learner']):
            student_hits.append('profile:student')
        if student_hits:
            evidence.extend([f"student_signal:{h}" for h in student_hits[:3]])
            conf = 0.90 if len(student_hits) >= 2 else 0.82
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.STUDENT_LEARNING,
                secondary_intent=VisitorIntentCategory.ACADEMIC_ENQUIRY,
                visitor_role_hypothesis=VisitorRoleHypothesis.STUDENT,
                visitor_category_suggestion='student_academic',
                confidence_score=conf,
                confidence_band=self._band(conf),
                supporting_evidence=evidence,
                business_relevance_score=0.05,
                recommended_next_action='educate_and_explore',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        academic_hits = self._match_patterns(combined_text, self.ACADEMIC_SIGNALS)
        if not academic_hits and any(w in profile_role_text for w in ['professor', 'faculty', 'university', 'college', 'researcher']):
            academic_hits.append('profile:academic')
        if academic_hits:
            evidence.extend([f"academic_signal:{h}" for h in academic_hits[:3]])
            conf = 0.86 if len(academic_hits) >= 2 else 0.78
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.ACADEMIC_ENQUIRY,
                secondary_intent=VisitorIntentCategory.GENERAL_EXPLORATION,
                visitor_role_hypothesis=VisitorRoleHypothesis.ACADEMIC_FACULTY,
                visitor_category_suggestion='student_academic',
                confidence_score=conf,
                confidence_band=self._band(conf),
                supporting_evidence=evidence,
                business_relevance_score=0.10,
                recommended_next_action='educate_and_explore',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        # Collect multi-signal commercial / product / conceptual evidence
        biz_context_hits = self._match_patterns(combined_text, self.FIRST_PERSON_BUSINESS_CONTEXT)
        pain_hits = self._match_patterns(combined_text, self.OPERATIONAL_PAIN_EVIDENCE)
        pricing_hits = self._match_patterns(msg_lower, self.PRICING_PROPOSAL_SIGNALS)
        demo_hits = self._match_patterns(msg_lower, self.DEMO_SIGNALS)
        partner_hits = self._match_patterns(msg_lower, self.PARTNERSHIP_SIGNALS)
        concept_hits = self._match_patterns(msg_lower, self.CONCEPTUAL_ONLY_PATTERNS)
        caldim_hits = [p for p in self.CALDIM_PRODUCT_MENTIONS if p in combined_text]

        # Infer visitor role hypothesis conservatively
        role = VisitorRoleHypothesis.UNKNOWN
        if partner_hits:
            role = VisitorRoleHypothesis.PARTNER
        elif any(w in profile_desig for w in ['ceo', 'founder', 'director', 'owner', 'md', 'president', 'vp']):
            role = VisitorRoleHypothesis.BUSINESS_OWNER
        elif any(w in combined_text for w in ['i own a', 'my company', 'my business']):
            role = VisitorRoleHypothesis.BUSINESS_OWNER
        elif any(w in combined_text + ' ' + profile_desig for w in ['plant', 'factory', 'operations', 'production', 'warehouse', 'hr', 'attendance']):
            role = VisitorRoleHypothesis.OPERATIONS_LEADER if (biz_context_hits or pain_hits) else VisitorRoleHypothesis.UNKNOWN
        elif any(w in combined_text + ' ' + profile_desig for w in ['procurement', 'vendor', 'rfq', 'supplier', 'sourcing']):
            role = VisitorRoleHypothesis.PROCUREMENT if (biz_context_hits or pain_hits) else VisitorRoleHypothesis.UNKNOWN
        elif any(w in combined_text + ' ' + profile_desig for w in ['erp', 'plc', 'scada', 'api', 'it ', 'architect', 'engineer']):
            role = VisitorRoleHypothesis.IT_TECHNICAL if biz_context_hits else VisitorRoleHypothesis.UNKNOWN

        # 3. Partnership enquiry
        if partner_hits:
            evidence.extend([f"partner_signal:{h}" for h in partner_hits[:3]])
            conf = 0.85 if len(partner_hits) >= 1 else 0.72
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.PARTNERSHIP_ENQUIRY,
                secondary_intent=VisitorIntentCategory.BUSINESS_ENQUIRY,
                visitor_role_hypothesis=VisitorRoleHypothesis.PARTNER,
                visitor_category_suggestion='business_prospect',
                confidence_score=conf,
                confidence_band=self._band(conf),
                supporting_evidence=evidence,
                business_relevance_score=0.80,
                recommended_next_action='partner_handoff',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        # 4. Pricing / Proposal enquiry (requires commercial signal + pricing words)
        if pricing_hits:
            evidence.extend([f"pricing_signal:{h}" for h in pricing_hits[:3]])
            if biz_context_hits or pain_hits or caldim_hits:
                evidence.extend([f"context:{h}" for h in (biz_context_hits + caldim_hits)[:2]])
                conf = 0.88
                return VisitorIntentResult(
                    visitor_intent=VisitorIntentCategory.PRICING_OR_PROPOSAL_ENQUIRY,
                    secondary_intent=VisitorIntentCategory.BUSINESS_ENQUIRY,
                    visitor_role_hypothesis=role if role != VisitorRoleHypothesis.UNKNOWN else VisitorRoleHypothesis.OPERATIONS_LEADER,
                    visitor_category_suggestion='business_prospect',
                    confidence_score=conf,
                    confidence_band=self._band(conf),
                    supporting_evidence=evidence,
                    business_relevance_score=0.92,
                    recommended_next_action='offer_demo_or_followup',
                    needs_clarification=False,
                    clarification_question='',
                ).to_dict()
            # Asking cost/pricing abstractly without domain context yet
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.PRICING_OR_PROPOSAL_ENQUIRY,
                secondary_intent=VisitorIntentCategory.PRODUCT_EXPLORATION,
                visitor_role_hypothesis=role,
                visitor_category_suggestion='business_prospect',
                confidence_score=0.68,
                confidence_band='MEDIUM',
                supporting_evidence=evidence,
                business_relevance_score=0.72,
                recommended_next_action='progressive_discovery',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        # 5. Demo request
        if demo_hits:
            evidence.extend([f"demo_signal:{h}" for h in demo_hits[:3]])
            conf = 0.86 if (caldim_hits or biz_context_hits or pain_hits) else 0.72
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.DEMO_REQUEST,
                secondary_intent=VisitorIntentCategory.PRODUCT_EXPLORATION,
                visitor_role_hypothesis=role,
                visitor_category_suggestion='business_prospect',
                confidence_score=conf,
                confidence_band=self._band(conf),
                supporting_evidence=evidence,
                business_relevance_score=0.88,
                recommended_next_action='offer_demo_or_followup',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        # 6. Conceptual / educational questions WITHOUT first-person business context
        # Critical safeguard: "What is ERP?", "I want to understand ERP", "How does RFID work?"
        if concept_hits and not biz_context_hits:
            evidence.extend([f"conceptual_query:{h}" for h in concept_hits[:2]])
            if caldim_hits or any(k in msg_lower for k in ['caldim', 'your product', 'your solutions', 'platforms']):
                evidence.extend([f"product_ref:{p}" for p in caldim_hits[:2]])
                return VisitorIntentResult(
                    visitor_intent=VisitorIntentCategory.PRODUCT_EXPLORATION,
                    secondary_intent=VisitorIntentCategory.GENERAL_EXPLORATION,
                    visitor_role_hypothesis=VisitorRoleHypothesis.GENERAL_VISITOR,
                    visitor_category_suggestion='general_visitor',
                    confidence_score=0.72,
                    confidence_band='MEDIUM',
                    supporting_evidence=evidence,
                    business_relevance_score=0.40,
                    recommended_next_action='educate_and_explore',
                    needs_clarification=False,
                    clarification_question='',
                ).to_dict()

            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.GENERAL_EXPLORATION,
                secondary_intent='',
                visitor_role_hypothesis=VisitorRoleHypothesis.GENERAL_VISITOR,
                visitor_category_suggestion='general_visitor',
                confidence_score=0.80,
                confidence_band='HIGH',
                supporting_evidence=evidence,
                business_relevance_score=0.15,
                recommended_next_action='educate_and_explore',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        # 7. Genuine Business Enquiry (requires multi-signal: first-person context + pain/solution, OR strong operational scenario)
        if biz_context_hits and (pain_hits or len(msg.split()) >= 8):
            evidence.extend([f"business_context:{h}" for h in biz_context_hits[:2]])
            evidence.extend([f"operational_need:{h}" for h in pain_hits[:2]])
            conf = 0.89 if pain_hits else 0.78
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.BUSINESS_ENQUIRY,
                secondary_intent=VisitorIntentCategory.PRODUCT_EXPLORATION if caldim_hits else '',
                visitor_role_hypothesis=role if role != VisitorRoleHypothesis.UNKNOWN else VisitorRoleHypothesis.OPERATIONS_LEADER,
                visitor_category_suggestion='business_prospect',
                confidence_score=conf,
                confidence_band=self._band(conf),
                supporting_evidence=evidence,
                business_relevance_score=0.90 if pain_hits else 0.78,
                recommended_next_action='progressive_discovery',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        # 8. Specific pain or CALDIM product inquiry without first-person firmographics yet
        if caldim_hits and (pain_hits or len(msg.split()) >= 5):
            evidence.extend([f"product_mention:{p}" for p in caldim_hits[:2]])
            if pain_hits:
                evidence.extend([f"operational_need:{h}" for h in pain_hits[:2]])
            conf = 0.78 if pain_hits else 0.70
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.PRODUCT_EXPLORATION,
                secondary_intent=VisitorIntentCategory.BUSINESS_ENQUIRY if pain_hits else '',
                visitor_role_hypothesis=role,
                visitor_category_suggestion='business_prospect' if pain_hits else 'general_visitor',
                confidence_score=conf,
                confidence_band=self._band(conf),
                supporting_evidence=evidence,
                business_relevance_score=0.68 if pain_hits else 0.45,
                recommended_next_action='progressive_discovery' if pain_hits else 'educate_and_explore',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        if len(pain_hits) >= 2:
            evidence.extend([f"operational_need:{h}" for h in pain_hits[:3]])
            conf = 0.70
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.BUSINESS_ENQUIRY,
                secondary_intent='',
                visitor_role_hypothesis=role,
                visitor_category_suggestion='business_prospect',
                confidence_score=conf,
                confidence_band='MEDIUM',
                supporting_evidence=evidence,
                business_relevance_score=0.72,
                recommended_next_action='progressive_discovery',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        # 9. General greeting / browsing / short vague prompt -> General or Unclear with gentle clarification
        word_count = len(msg.split())
        if msg_lower in {'hi', 'hello', 'hey', 'good morning', 'good afternoon', 'namaste'} or 'just browsing' in msg_lower:
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.GENERAL_EXPLORATION,
                secondary_intent='',
                visitor_role_hypothesis=VisitorRoleHypothesis.GENERAL_VISITOR,
                visitor_category_suggestion='general_visitor',
                confidence_score=0.76,
                confidence_band='HIGH',
                supporting_evidence=['greeting_or_browsing'],
                business_relevance_score=0.10,
                recommended_next_action='clarify_intent',
                needs_clarification=False,
                clarification_question='',
            ).to_dict()

        if word_count <= 4 or (not biz_context_hits and not pain_hits and not caldim_hits):
            return VisitorIntentResult(
                visitor_intent=VisitorIntentCategory.UNCLEAR_INTENT,
                secondary_intent=VisitorIntentCategory.GENERAL_EXPLORATION,
                visitor_role_hypothesis=VisitorRoleHypothesis.UNKNOWN,
                visitor_category_suggestion='general_visitor',
                confidence_score=0.38 if word_count <= 4 else 0.44,
                confidence_band='LOW',
                supporting_evidence=evidence or ['ambiguous_or_short_query'],
                business_relevance_score=0.20,
                recommended_next_action='clarify_intent',
                needs_clarification=True,
                clarification_question=(
                    "Are you exploring a challenge for your organization, evaluating a specific CALDIM platform, "
                    "or researching this topic for academic or general interest?"
                ),
            ).to_dict()

        return VisitorIntentResult(
            visitor_intent=VisitorIntentCategory.GENERAL_EXPLORATION,
            secondary_intent='',
            visitor_role_hypothesis=role,
            visitor_category_suggestion='general_visitor',
            confidence_score=0.55,
            confidence_band='MEDIUM',
            supporting_evidence=evidence or ['general_topical_discussion'],
            business_relevance_score=0.30,
            recommended_next_action='educate_and_explore',
            needs_clarification=False,
            clarification_question='',
        ).to_dict()


visitor_intent_classifier = VisitorIntentClassifier()

