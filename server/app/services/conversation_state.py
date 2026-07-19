from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.schemas import AIPlan, ToolResult
from app.db.models import Chat, ConversationState, Opportunity, User


class ConversationStateManager:
    def get_or_create(self, db: Session, user: User, chat: Chat) -> ConversationState:
        state = db.scalar(select(ConversationState).where(ConversationState.chat_id == chat.id, ConversationState.user_id == user.id))
        if state:
            return state

        state = ConversationState(
            user_id=user.id,
            chat_id=chat.id,
            active_intent=chat.intent or "",
            active_topic="",
            filters={},
            last_results=[],
            cursor={},
            pending_questions=[],
            metadata_json={"account_type": (user.profile.account_type if user.profile else "seeker") or "seeker"},
        )
        db.add(state)
        db.commit()
        db.refresh(state)
        return state

    def as_context(self, db: Session, user: User, chat: Chat) -> dict:
        state = self.get_or_create(db, user, chat)
        metadata = state.metadata_json or {}
        active_opportunity = metadata.get("active_opportunity") or {}
        # Chats created before active-opportunity tracking (or a chat resumed
        # after a deploy) still need to finish the provider's current draft.
        # Only use the provider's newest editable listing as a recovery path;
        # once a tool succeeds the canonical id is persisted above.
        if not active_opportunity and user.profile and user.profile.account_type == "provider":
            fallback = db.scalar(
                select(Opportunity)
                .where(Opportunity.user_id == user.id, Opportunity.status.in_(["draft", "paused", "closed", "provider_published"]))
                .order_by(Opportunity.updated_at.desc())
                .limit(1)
            )
            if fallback:
                active_opportunity = {"id": str(fallback.id), "title": fallback.title, "status": fallback.status}
        return {
            "active_intent": state.active_intent,
            "active_topic": state.active_topic,
            "filters": state.filters or {},
            "last_results": state.last_results or [],
            "selected_result": state.selected_result,
            "cursor": state.cursor or {},
            "pending_questions": state.pending_questions or [],
            "insights": metadata.get("insights") or [],
            # Provider conversations need a durable reference to the listing being
            # edited.  Chat messages alone are not a safe source of truth for an
            # update such as "set this as the apply URL".
            "active_opportunity": active_opportunity,
        }

    def update_after_run(
        self,
        db: Session,
        user: User,
        chat: Chat,
        plan: AIPlan,
        tool_results: list[ToolResult],
        response: dict,
    ) -> None:
        state = self.get_or_create(db, user, chat)
        state.active_intent = plan.intent
        state.pending_questions = [question.model_dump(mode="json") for question in plan.follow_up_questions]

        records = self._records_from_results(tool_results)
        if records:
            existing_filters = state.filters or {}
            opportunity_search_tools = {
                "search_verified_opportunities", "search_opportunities", "search_government_schemes",
                "search_scholarships", "search_jobs", "search_internships", "search_hackathons",
                "search_fellowships", "search_startup_grants", "search_skill_programs",
            }
            first_call = next((call for call in plan.tool_calls if call.tool_name in opportunity_search_tools), None)
            input_payload = first_call.input if first_call else {}
            state.active_topic = input_payload.get("query") or state.active_topic
            state.filters = {
                **existing_filters,
                **{k: v for k, v in input_payload.items() if k in {"query", "category", "remote_only", "location"}},
            }
            state.last_results = records[:20]
            state.cursor = {
                "query": input_payload.get("query") or state.active_topic,
                "offset": int(input_payload.get("offset") or 0) + len(records),
                "limit": int(input_payload.get("limit") or len(records)),
            }
        elif plan.intent not in {"follow_up", "opportunity_search"}:
            state.pending_questions = []

        metadata = state.metadata_json or {}
        # Every successful provider mutation returns the canonical opportunity id.
        # Persist it as the active listing for the current chat so subsequent
        # natural-language edits always target the same server-side record.
        provider_mutations = {
            "create_opportunity_draft", "update_opportunity_draft", "publish_opportunity",
            "close_opportunity", "set_opportunity_status", "delete_opportunity",
        }
        for result in tool_results:
            if result.status != "success" or result.tool_name not in provider_mutations:
                continue
            opportunity_id = str(result.output.get("opportunity_id") or "").strip()
            if opportunity_id:
                metadata["active_opportunity"] = {
                    "id": opportunity_id,
                    "title": str(result.output.get("title") or "").strip(),
                    "status": str(result.output.get("status") or "").strip(),
                }
        existing_insights = {item.get("id"): item for item in metadata.get("insights", []) if item.get("id")}
        if plan.insights_operation == "hide" or not plan.insights_visible:
            metadata["insights_visible"] = False
            metadata["insights"] = []
        elif plan.insights_operation == "replace":
            metadata["insights_visible"] = True
            metadata["insights"] = [item.model_dump(mode="json") for item in plan.insights]
        else:  # merge only active, agent-selected context items
            for insight_id in plan.remove_insight_ids:
                existing_insights.pop(insight_id, None)
            for item in plan.insights:
                existing_insights[item.id] = item.model_dump(mode="json")
            metadata["insights"] = list(existing_insights.values())
            metadata["insights_visible"] = bool(metadata["insights"])
        metadata["last_blocks_count"] = len(response.get("blocks") or [])
        state.metadata_json = metadata
        db.commit()

    def _records_from_results(self, tool_results: list[ToolResult]) -> list[dict]:
        records = []
        for result in tool_results:
            if result.status == "success":
                records.extend(result.output.get("records") or [])
        return records


conversation_state_manager = ConversationStateManager()
