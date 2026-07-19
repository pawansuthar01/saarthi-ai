import re

from app.agent.schemas import AIPlan, InsightDirective, PlannedToolCall
from app.tools.registry import tool_registry


class PlannerGuard:
    max_tool_calls = 8

    @staticmethod
    def _is_opportunity_search(tool_name: str) -> bool:
        return tool_name in {
            "search_verified_opportunities",
            "search_opportunities",
            "search_government_schemes",
            "search_scholarships",
            "search_jobs",
            "search_internships",
            "search_hackathons",
            "search_fellowships",
            "search_startup_grants",
            "search_skill_programs",
        }

    _category_tools = {
        "scholarship": {"search_scholarships"},
        "hackathon": {"search_hackathons"},
        "fellowship": {"search_fellowships"},
        "internship": {"search_internships"},
        "scheme": {"search_government_schemes"},
        "government_scheme": {"search_government_schemes"},
        "startup_grant": {"search_startup_grants"},
        "skill_program": {"search_skill_programs"},
        "job": {"search_jobs"},
    }

    def validate(self, plan: AIPlan, context: dict | None = None, user_message: str = "") -> AIPlan:
        context = context or {}
        if len(plan.tool_calls) > self.max_tool_calls:
            plan.tool_calls = plan.tool_calls[: self.max_tool_calls]

        known_ids = {call.id for call in plan.tool_calls}
        safe_calls = []
        seen_calls: set[tuple[str, str]] = set()
        for call in plan.tool_calls:
            if call.tool_name not in tool_registry.names:
                continue
            fingerprint = (call.tool_name, str(sorted(call.input.items())))
            if fingerprint in seen_calls:
                continue
            seen_calls.add(fingerprint)
            call.depends_on = [dep for dep in call.depends_on if dep in known_ids and dep != call.id]
            if self._is_opportunity_search(call.tool_name):
                call.input = self._confirmed_search_input(call.input, context, user_message)
            safe_calls.append(call)
        plan.tool_calls = safe_calls
        self._enforce_attachment_analysis(plan, context, user_message)
        self._bind_provider_listing_actions(plan, context, user_message)
        self._bind_confirmed_bulk_delete(plan, context, user_message)
        self._enforce_category_boundary(plan, user_message)

        if plan.intent in {"general_chat", "greeting", "out_of_scope", "complaint", "feedback"}:
            plan.tool_calls = [call for call in plan.tool_calls if not self._is_opportunity_search(call.tool_name)]
            if plan.response_style == "cards":
                plan.response_style = "chat"

        if plan.confidence < 0.35 and plan.intent == "opportunity_search":
            plan.intent = "clarification"
            plan.response_style = "questions"
            plan.tool_calls = []

        # Search is an active task with useful state (filters, returned
        # matches, and next actions). Keep that context visible in the right
        # Insights Panel instead of relying on an optional model decision.
        if any(self._is_opportunity_search(call.tool_name) for call in plan.tool_calls):
            plan.insights_visible = True
            plan.insights_operation = "merge" if plan.insights else "replace"
            if not plan.insights:
                query = str(next((call.input.get("query") for call in plan.tool_calls if self._is_opportunity_search(call.tool_name)), "") or "").strip()
                plan.insights = [
                    InsightDirective(
                        id="current_search_task",
                        type="task",
                        priority="high",
                        title="Current search task",
                        description=f"Finding the best verified matches for {query}." if query else "Finding the best verified matches for you.",
                        status="Searching",
                        action="Show the matching results",
                    )
                ]

        self._apply_explicit_insights_request(plan, context, user_message)

        return plan

    @staticmethod
    def _enforce_attachment_analysis(plan: AIPlan, context: dict, user_message: str) -> None:
        """An uploaded file is already the answer context—never ask the user
        to classify it before reading it."""
        attachments = context.get("current_attachments") or []
        if not attachments:
            return
        plan.intent = "general_chat"
        plan.requires_follow_up = False
        plan.follow_up_questions = []
        plan.response_style = "chat"
        plan.tool_calls = [call for call in plan.tool_calls if not self._is_opportunity_search(call.tool_name)]

    @staticmethod
    def _bind_provider_listing_actions(plan: AIPlan, context: dict, user_message: str) -> None:
        """Make active provider-draft mutations deterministic instead of relying on
        the model to recover an id from chat prose on every turn."""
        active = (context.get("conversation_state") or {}).get("active_opportunity") or {}
        opportunity_id = str(active.get("id") or "").strip()
        if not opportunity_id:
            return

        for call in plan.tool_calls:
            if call.tool_name in {"update_opportunity_draft", "publish_opportunity", "close_opportunity", "set_opportunity_status", "delete_opportunity"}:
                call.input.setdefault("opportunity_id", opportunity_id)

        message = user_message.strip()
        url_match = re.search(r"https?://[^\s<>\]\[\")]+", message, flags=re.I)
        mentions_apply_link = any(term in message.casefold() for term in ("apply url", "apply link", "apply button", "official apply", "apply ke liye", "application url"))
        if not (url_match and mentions_apply_link):
            return

        # This is an unambiguous mutation. Replace an accidental candidate-
        # notification plan with the real draft update and avoid a fake follow-up.
        plan.tool_calls = [
            PlannedToolCall(
                id="set_official_apply_url",
                tool_name="update_opportunity_draft",
                input={"opportunity_id": opportunity_id, "updates": {"official_apply_url": url_match.group(0)}},
                can_run_parallel=False,
            )
        ]
        plan.requires_follow_up = False
        plan.follow_up_questions = []
        plan.response_style = "chat"

    @staticmethod
    def _bind_confirmed_bulk_delete(plan: AIPlan, context: dict, user_message: str) -> None:
        """Bulk deletion must be a real, confirmed mutation—not a streamed claim."""
        profile = context.get("profile") or {}
        if profile.get("account_type") != "provider":
            return
        answer = user_message.strip().casefold()
        affirmative = answer in {"yes", "yes, delete all permanently", "delete all permanently", "haan", "ha", "confirm"}
        if not affirmative:
            return
        recent = context.get("recent_messages") or []
        prior_text = " ".join(str(message.get("content") or "") for message in recent[:-1]).casefold()
        if not ("delete all" in prior_text and ("confirm" in prior_text or "permanent" in prior_text)):
            return
        plan.tool_calls = [
            PlannedToolCall(
                id="confirmed_bulk_delete",
                tool_name="delete_all_opportunities",
                input={"confirmed": True},
                can_run_parallel=False,
            )
        ]
        plan.requires_follow_up = False
        plan.follow_up_questions = []
        plan.response_style = "chat"

    @staticmethod
    def _apply_explicit_insights_request(plan: AIPlan, context: dict, user_message: str) -> None:
        """Opening the panel is a real UI command, never a text-only promise."""
        message = user_message.casefold()
        asks_for_panel = ("insight" in message or "right side" in message or "side panel" in message) and any(
            word in message for word in ("open", "show", "khol", "dikha")
        )
        if not asks_for_panel:
            return

        state = context.get("conversation_state") or {}
        filters = state.get("filters") or {}
        results = state.get("last_results") or []
        selected_raw = state.get("selected_result") or {}
        selected = selected_raw if isinstance(selected_raw, dict) else {}
        query = str(filters.get("query") or state.get("active_topic") or "your current search").strip()
        selected_title = str(selected.get("title") or "").strip()
        description = f"Tracking {query}."
        if results:
            description += f" {len(results)} matching result{'s' if len(results) != 1 else ''} are available."
        if selected_title:
            description += f" Selected: {selected_title}."

        plan.insights_visible = True
        plan.insights_operation = "replace"
        plan.insights = [
            InsightDirective(
                id="current_context",
                type="summary",
                priority="high",
                title="Current context",
                description=description,
                status="Active",
                action=f"Show details for {selected_title}" if selected_title else "Show the matching results",
            )
        ]

    def _enforce_category_boundary(self, plan: AIPlan, user_message: str) -> None:
        message = user_message.casefold()
        requested_category = next((category for category in self._category_tools if category.replace("_", " ") in message), None)
        if "government scheme" in message or "scheme" in message or "yojna" in message:
            requested_category = "scheme"
        elif "scholarship" in message:
            requested_category = "scholarship"
        elif "hackathon" in message:
            requested_category = "hackathon"
        elif "internship" in message:
            requested_category = "internship"
        elif "fellowship" in message:
            requested_category = "fellowship"
        elif "freelance" in message or "gig" in message:
            # Freelance is a query, not a jobs fallback. A broad verified search keeps
            # the result set limited to records that actually mention freelance work.
            requested_category = "freelance"
        elif "job" in message or "naukri" in message:
            requested_category = "job"

        if not requested_category:
            return
        allowed = {"search_verified_opportunities"} if requested_category == "freelance" else self._category_tools[requested_category]
        searches = [call for call in plan.tool_calls if self._is_opportunity_search(call.tool_name)]
        if not searches:
            return
        for call in searches:
            if call.tool_name not in allowed:
                call.tool_name = next(iter(allowed))
            if requested_category == "freelance":
                call.input.pop("category", None)
                if not str(call.input.get("query") or "").strip():
                    call.input["query"] = "freelance"

    @staticmethod
    def _confirmed_search_input(payload: dict, context: dict, user_message: str) -> dict:
        safe = dict(payload)
        message = user_message.casefold()
        profile = context.get("profile") or context.get("user_profile") or {}
        state_filters = (context.get("conversation_state") or {}).get("filters") or {}

        remote_requested = any(term in message for term in ("remote", "work from home", "wfh"))
        if safe.get("remote_only") and not (remote_requested or state_filters.get("remote_only") is True):
            safe["remote_only"] = False

        location = str(safe.get("location") or "").strip()
        known_location = str(profile.get("location") or "").strip()
        prior_location = str(state_filters.get("location") or "").strip()
        if location and location.casefold() not in message and location.casefold() not in {known_location.casefold(), prior_location.casefold()}:
            safe.pop("location", None)
        return safe


planner_guard = PlannerGuard()
