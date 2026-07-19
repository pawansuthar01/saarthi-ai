from app.tools.base import RetryPolicy, ToolDefinition
from app.tools.conversation_tools import (
    GetChatHistoryInput,
    GetChatHistoryOutput,
    SearchChatHistoryInput,
    SummarizeChatInput,
    SummarizeChatOutput,
    get_chat_history,
    search_chat_history,
    summarize_chat,
)
from app.tools.memory_tools import GetMemoryInput, GetMemoryOutput, SaveMemoryInput, SaveMemoryOutput, get_memory, save_memory, GetRecruitmentContextInput, get_recruitment_context
from app.tools.opportunity_tools import (
    CATEGORY_TOOL_CATEGORIES,
    SearchVerifiedOpportunitiesInput,
    SearchVerifiedOpportunitiesOutput,
    make_category_search_handler,
    search_verified_opportunities,
)
from app.tools.profile_tools import (
    GetUserProfileInput,
    GetUserProfileOutput,
    UpdateUserProfileInput,
    UpdateUserProfileOutput,
    get_user_profile,
    update_user_profile,
)
from app.tools.web_search import WebSearchInput, WebSearchOutput, web_search
from app.tools.fetch_webpage import FetchWebpageInput, FetchWebpageOutput, fetch_webpage
from app.tools.provider_tools import (
    CreateOpportunityDraftInput, create_opportunity_draft,
    UpdateOpportunityDraftInput, update_opportunity_draft,
    AnalyzeOpportunityCompletenessInput, analyze_opportunity_completeness,
    ConfigureMatchingRulesInput, configure_matching_rules,
    PreviewOpportunityInput, preview_opportunity,
    PublishOpportunityInput, publish_opportunity,
    ListMyOpportunitiesInput, list_my_opportunities,
    CloseOpportunityInput, close_opportunity,
    SetOpportunityStatusInput, set_opportunity_status,
    DeleteOpportunityInput, delete_opportunity,
    DeleteAllOpportunitiesInput, delete_all_opportunities,
    GetApplicationsInput, get_applications,
    SearchMatchingCandidatesInput, search_matching_candidates,
    CompareCandidatesInput, compare_candidates,
    ShortlistCandidateInput, shortlist_candidate,
    UpdateApplicationStatusInput, update_application_status,
    SendCandidateNotificationInput, send_candidate_notification,
    ScheduleInterviewInput, schedule_interview,
)
from app.tools.qualification_tools import (
    StartQualificationInput, start_qualification,
    CollectQualificationInput, collect_qualification,
    RequestDocumentInput, request_document,
    VerifyDocumentInput, verify_document,
    ConfirmApplicationInput, confirm_application,
    DeclineOpportunityInput, decline_opportunity,
    GetQualificationStatusInput, get_qualification_status,
    GetMyNotificationsInput, get_my_notifications,
    RespondToInterviewInput, respond_to_interview,
)



class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        self.register(
            ToolDefinition(
                name="search_verified_opportunities",
                description="Search verified opportunity records from the database. Use only for schemes, scholarships, jobs, internships, hackathons, fellowships, grants, skill programs, eligibility, documents, or application planning.",
                input_schema=SearchVerifiedOpportunitiesInput,
                output_schema=SearchVerifiedOpportunitiesOutput,
                permission="safe_read",
                timeout_seconds=8,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=search_verified_opportunities,
            )
        )
        self.register(
            ToolDefinition(
                name="search_opportunities",
                description="Search all verified opportunities in the database. Use only when the user asks to find or compare an opportunity.",
                input_schema=SearchVerifiedOpportunitiesInput,
                output_schema=SearchVerifiedOpportunitiesOutput,
                permission="safe_read",
                timeout_seconds=8,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=search_verified_opportunities,
            )
        )
        for name, categories in CATEGORY_TOOL_CATEGORIES.items():
            self.register(
                ToolDefinition(
                    name=name,
                    description=f"Search verified {name.removeprefix('search_').replace('_', ' ')} records from the database only.",
                    input_schema=SearchVerifiedOpportunitiesInput,
                    output_schema=SearchVerifiedOpportunitiesOutput,
                    permission="safe_read",
                    timeout_seconds=8,
                    retry_policy=RetryPolicy(max_attempts=1),
                    handler=make_category_search_handler(categories),
                )
            )
        self.register(
            ToolDefinition(
                name="web_search",
                description="Search public web results through the configured search API. Use for general/current information, official websites, documentation, public GitHub profiles or repositories, and as a dependent fallback after an empty verified opportunity search. Return only result URLs, titles, snippets, and source domains.",
                input_schema=WebSearchInput,
                output_schema=WebSearchOutput,
                permission="external_fetch",
                timeout_seconds=12,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=web_search,
            )
        )
        self.register(
            ToolDefinition(
                name="fetch_webpage",
                description="Fetch and read the plain text content of a specific public webpage/URL. Use this when you need detailed information from an official link, search result, or a user-provided URL.",
                input_schema=FetchWebpageInput,
                output_schema=FetchWebpageOutput,
                permission="external_fetch",
                timeout_seconds=15,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=fetch_webpage,
            )
        )
        self.register(
            ToolDefinition(
                name="save_memory",
                description="Save a durable user memory fact with confidence. Use only for explicit or high-confidence user facts.",
                input_schema=SaveMemoryInput,
                output_schema=SaveMemoryOutput,
                permission="user_data_write",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=save_memory,
            )
        )
        self.register(
            ToolDefinition(
                name="get_memory",
                description="Read the user's saved memory facts when needed to resolve a request.",
                input_schema=GetMemoryInput,
                output_schema=GetMemoryOutput,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=get_memory,
            )
        )
        self.register(
            ToolDefinition(
                name="get_recruitment_context",
                description="Get all recruitment-relevant data (salary expectations, notice period, availability, work mode) to avoid asking repeated qualification questions.",
                input_schema=GetRecruitmentContextInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=get_recruitment_context,
            )
        )
        self.register(
            ToolDefinition(
                name="get_user_profile",
                description="Read the user's current profile fields.",
                input_schema=GetUserProfileInput,
                output_schema=GetUserProfileOutput,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=get_user_profile,
            )
        )
        self.register(
            ToolDefinition(
                name="update_user_profile",
                description="Update only user-provided, durable profile facts. Never set a field from a guess.",
                input_schema=UpdateUserProfileInput,
                output_schema=UpdateUserProfileOutput,
                permission="user_data_write",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=update_user_profile,
            )
        )
        self.register(
            ToolDefinition(
                name="get_chat_history",
                description="Read recent messages from the current chat for an explicit history request.",
                input_schema=GetChatHistoryInput,
                output_schema=GetChatHistoryOutput,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=get_chat_history,
            )
        )
        self.register(
            ToolDefinition(
                name="search_chat_history",
                description="Search only the current user's current chat for an explicit prior-message request.",
                input_schema=SearchChatHistoryInput,
                output_schema=GetChatHistoryOutput,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=search_chat_history,
            )
        )
        self.register(
            ToolDefinition(
                name="summarize_chat",
                description="Read the stored summary of the current chat; this tool does not invent a summary.",
                input_schema=SummarizeChatInput,
                output_schema=SummarizeChatOutput,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=summarize_chat,
            )
        )
        self.register(
            ToolDefinition(
                name="create_opportunity_draft",
                description="Create a new draft opportunity posting.",
                input_schema=CreateOpportunityDraftInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=6,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=create_opportunity_draft,
            )
        )
        self.register(
            ToolDefinition(
                name="update_opportunity_draft",
                description="Update fields in an existing draft opportunity.",
                input_schema=UpdateOpportunityDraftInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=6,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=update_opportunity_draft,
            )
        )
        self.register(
            ToolDefinition(
                name="analyze_opportunity_completeness",
                description="Check what details are missing from a draft opportunity listing.",
                input_schema=AnalyzeOpportunityCompletenessInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=analyze_opportunity_completeness,
            )
        )
        self.register(
            ToolDefinition(
                name="configure_matching_rules",
                description="Set strict and preferred skill matches for an opportunity.",
                input_schema=ConfigureMatchingRulesInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=6,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=configure_matching_rules,
            )
        )
        self.register(
            ToolDefinition(
                name="preview_opportunity",
                description="Preview details of an opportunity before publishing.",
                input_schema=PreviewOpportunityInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=preview_opportunity,
            )
        )
        self.register(
            ToolDefinition(
                name="publish_opportunity",
                description="Publish an opportunity to the platform to match candidates.",
                input_schema=PublishOpportunityInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=10,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=publish_opportunity,
            )
        )
        self.register(
            ToolDefinition(
                name="list_my_opportunities",
                description="List all opportunities created by you.",
                input_schema=ListMyOpportunitiesInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=6,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=list_my_opportunities,
            )
        )
        self.register(
            ToolDefinition(
                name="close_opportunity",
                description="Mark a published opportunity as closed.",
                input_schema=CloseOpportunityInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=6,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=close_opportunity,
            )
        )
        self.register(
            ToolDefinition(
                name="set_opportunity_status",
                description="Change one of your opportunity's lifecycle statuses: draft, published, paused, closed, or inactive.",
                input_schema=SetOpportunityStatusInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=6,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=set_opportunity_status,
            )
        )
        self.register(
            ToolDefinition(
                name="delete_opportunity",
                description="Move one opportunity to read-only Past Opportunities.",
                input_schema=DeleteOpportunityInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=6,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=delete_opportunity,
            )
        )
        self.register(
            ToolDefinition(
                name="delete_all_opportunities",
                description="After an explicit confirmation, move every current opportunity to read-only Past Opportunities.",
                input_schema=DeleteAllOpportunitiesInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=10,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=delete_all_opportunities,
            )
        )
        self.register(
            ToolDefinition(
                name="get_applications",
                description="Get applicant details for a specific opportunity.",
                input_schema=GetApplicationsInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=6,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=get_applications,
            )
        )
        self.register(
            ToolDefinition(
                name="search_matching_candidates",
                description="Search candidate profile matches and score list for an opportunity.",
                input_schema=SearchMatchingCandidatesInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=10,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=search_matching_candidates,
            )
        )
        self.register(
            ToolDefinition(
                name="compare_candidates",
                description="Compare multiple candidates side-by-side for an opportunity.",
                input_schema=CompareCandidatesInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=8,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=compare_candidates,
            )
        )
        self.register(
            ToolDefinition(
                name="shortlist_candidate",
                description="Shortlist a candidate for an opportunity. Supports shortlisting by application_id, or by candidate_id (e.g., #f4a2) if they have not applied yet.",
                input_schema=ShortlistCandidateInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=shortlist_candidate,
            )
        )
        self.register(
            ToolDefinition(
                name="update_application_status",
                description="Update a candidate's pipeline stage status (shortlisted, interview, rejected, etc.).",
                input_schema=UpdateApplicationStatusInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=update_application_status,
            )
        )
        self.register(
            ToolDefinition(
                name="send_candidate_notification",
                description="Send a recruitment alert message to a candidate. Supports candidate lookup by user_id, phone, or anonymized candidate_id (e.g., #15a6).",
                input_schema=SendCandidateNotificationInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=send_candidate_notification,
            )
        )
        self.register(
            ToolDefinition(
                name="schedule_interview",
                description="Schedule an interview with a candidate. Sends notification via in-app and WhatsApp (if enabled). Supports candidate lookup by user_id, phone, or anonymized candidate_id (e.g., #15a6).",
                input_schema=ScheduleInterviewInput,
                output_schema=dict,
                permission="opportunity_write",
                timeout_seconds=8,
                retry_policy=RetryPolicy(max_attempts=2),
                handler=schedule_interview,
            )
        )

        # =================================================================
        # Qualification Conversation Tools (Seeker - Autonomous Recruitment)
        # ====================================================================
        self.register(
            ToolDefinition(
                name="start_qualification",
                description="Begin qualification conversation for an opportunity. Returns what info is needed, what's already available, and required documents.",
                input_schema=StartQualificationInput,
                output_schema=dict,
                permission="user_data_write",
                timeout_seconds=6,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=start_qualification,
            )
        )
        self.register(
            ToolDefinition(
                name="collect_qualification",
                description="Store qualification answers (availability, expected_salary, notice_period, interest_level) from the conversation.",
                input_schema=CollectQualificationInput,
                output_schema=dict,
                permission="user_data_write",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=collect_qualification,
            )
        )
        self.register(
            ToolDefinition(
                name="request_document",
                description="Request specific documents (resume, portfolio, certificate) from candidate for the application.",
                input_schema=RequestDocumentInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=request_document,
            )
        )
        self.register(
            ToolDefinition(
                name="verify_document",
                description="Verify and parse an uploaded document. Creates CandidateDocument record and proposes profile updates.",
                input_schema=VerifyDocumentInput,
                output_schema=dict,
                permission="user_data_write",
                timeout_seconds=8,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=verify_document,
            )
        )
        self.register(
            ToolDefinition(
                name="confirm_application",
                description="Final confirmation before application submission. Creates the application with user's explicit consent. Never auto-apply.",
                input_schema=ConfirmApplicationInput,
                output_schema=dict,
                permission="user_data_write",
                timeout_seconds=10,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=confirm_application,
            )
        )
        self.register(
            ToolDefinition(
                name="decline_opportunity",
                description="Record when candidate declines an opportunity. Reduces recommendation priority for this opportunity.",
                input_schema=DeclineOpportunityInput,
                output_schema=dict,
                permission="user_data_write",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=decline_opportunity,
            )
        )
        self.register(
            ToolDefinition(
                name="get_qualification_status",
                description="Get current qualification progress for an opportunity - collected data, documents, and readiness.",
                input_schema=GetQualificationStatusInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=get_qualification_status,
            )
        )
        self.register(
            ToolDefinition(
                name="get_my_notifications",
                description="Get list of notifications/messages sent to the current candidate (seeker) for review.",
                input_schema=GetMyNotificationsInput,
                output_schema=dict,
                permission="safe_read",
                timeout_seconds=5,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=get_my_notifications,
            )
        )
        self.register(
            ToolDefinition(
                name="respond_to_interview",
                description="Submit candidate's confirmation or response to an interview invite to the provider/recruiter.",
                input_schema=RespondToInterviewInput,
                output_schema=dict,
                permission="user_data_write",
                timeout_seconds=8,
                retry_policy=RetryPolicy(max_attempts=1),
                handler=respond_to_interview,
            )
        )

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def metadata(self) -> list[dict]:
        return [tool.metadata() for tool in self._tools.values()]

    @property
    def names(self) -> set[str]:
        return set(self._tools)


tool_registry = ToolRegistry()
