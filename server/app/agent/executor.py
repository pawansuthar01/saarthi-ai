import time

from sqlalchemy.orm import Session

from app.agent.schemas import AIPlan, PlannedToolCall, ToolResult
from app.db.models import Chat, User
from app.tools.base import ToolContext
from app.tools.registry import tool_registry


class ToolExecutor:
    def execute(self, db: Session, user: User, chat: Chat, plan: AIPlan, context: dict) -> list[ToolResult]:
        results: list[ToolResult] = []
        completed: set[str] = set()
        completed_results: dict[str, ToolResult] = {}
        pending = list(plan.tool_calls)

        while pending:
            progressed = False
            for call in list(pending):
                if any(dep not in completed for dep in call.depends_on):
                    continue
                pending.remove(call)
                if call.tool_name == "web_search" and call.input.get("fallback_if_no_results") and any(
                    completed_results[dep].output.get("records") for dep in call.depends_on if dep in completed_results
                ):
                    result = ToolResult(
                        tool_call_id=call.id,
                        tool_name=call.tool_name,
                        status="skipped",
                        output={"results": [], "reason": "Verified results are available"},
                    )
                else:
                    call.input = self._resolve_inputs(call.input, completed_results)
                    result = self._execute_one(db, user, chat, call, context)
                results.append(result)
                completed.add(call.id)
                completed_results[call.id] = result
                progressed = True
            if not progressed:
                for call in pending:
                    results.append(ToolResult(tool_call_id=call.id, tool_name=call.tool_name, status="skipped", error="Unresolved dependency"))
                break

        # Verified opportunity records are the preferred source, but an empty
        # catalog must not end the user's search.  Run a real public-web
        # fallback automatically before response generation when the plan did
        # not already include one.
        empty_opportunity_searches = [
            call for call in plan.tool_calls
            if call.tool_name.startswith("search_")
            and call.id in completed_results
            and completed_results[call.id].status == "success"
            and not completed_results[call.id].output.get("records")
        ]
        has_live_web_search = any(result.tool_name == "web_search" and result.status == "success" for result in results)
        if empty_opportunity_searches and not has_live_web_search:
            source_call = empty_opportunity_searches[0]
            query = str(source_call.input.get("query") or "").strip()
            location = str(source_call.input.get("location") or "").strip()
            search_suffixes = {
                "search_jobs": "job openings hiring apply",
                "search_internships": "internships openings apply",
                "search_hackathons": "hackathon registration apply",
                "search_scholarships": "scholarship application official",
                "search_fellowships": "fellowship application official",
            }
            required_terms = {
                "search_jobs": ["job", "jobs", "career", "careers", "hiring", "opening", "openings", "vacancy", "vacancies", "apply"],
                "search_internships": ["internship", "internships", "career", "careers", "opening", "openings", "apply"],
                "search_hackathons": ["hackathon", "register", "registration", "submit"],
                "search_scholarships": ["scholarship", "apply", "application"],
                "search_fellowships": ["fellowship", "apply", "application"],
            }.get(source_call.tool_name, [])
            category = str(source_call.input.get("category") or "").replace("_", " ").strip()
            search_text = " ".join(part for part in [query, category, location, search_suffixes.get(source_call.tool_name, "opportunities apply")] if part)
            if search_text:
                fallback_call = PlannedToolCall(
                    id="automatic_live_web_fallback",
                    tool_name="web_search",
                    input={"query": search_text, "queries": [f"{search_text} official", f"{search_text} apply"], "required_terms": required_terms, "limit": 6},
                )
                fallback_result = self._execute_one(db, user, chat, fallback_call, context)
                results.append(fallback_result)

        return results

    def _execute_one(self, db: Session, user: User, chat: Chat, call, context: dict) -> ToolResult:
        tool = tool_registry.get(call.tool_name)
        if not tool:
            return ToolResult(tool_call_id=call.id, tool_name=call.tool_name, status="failed", error="Unknown tool")

        started = time.perf_counter()
        # Profile updates are idempotent field assignments, so one retry is safe and
        # avoids surfacing a transient save failure to the user.
        if call.tool_name == "update_user_profile":
            attempts = 2
        else:
            attempts = 1 if tool.permission != "safe_read" else min(tool.retry_policy.max_attempts, max(1, call.max_retries))
        last_error = ""
        for attempt in range(attempts):
            try:
                payload = tool.input_schema(**call.input)
                output = tool.handler(db, user, payload, ToolContext(user_id=str(user.id), chat_id=str(chat.id), context=context))
                return ToolResult(
                    tool_call_id=call.id,
                    tool_name=call.tool_name,
                    status="success",
                    output=output,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                )
            except Exception as exc:
                db.rollback()
                last_error = str(exc)
                if attempt + 1 < attempts:
                    time.sleep(tool.retry_policy.backoff_ms / 1000)
        return ToolResult(
            tool_call_id=call.id,
            tool_name=call.tool_name,
            status="failed",
            error=last_error,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    def _resolve_inputs(self, input_dict: dict, completed_results: dict[str, ToolResult]) -> dict:
        import urllib.parse
        resolved = {}
        for key, value in input_dict.items():
            if isinstance(value, str) and value.startswith("{{") and value.endswith("}}"):
                path = value[2:-2].strip()
                parts = path.split(".")
                parent_id = parts[0]
                if parent_id in completed_results:
                    parent_result = completed_results[parent_id]
                    current = parent_result.output
                    valid = True
                    for part in parts[1:]:
                        if isinstance(current, dict) and part in current:
                            current = current[part]
                        elif isinstance(current, list) and part.isdigit():
                            idx = int(part)
                            if 0 <= idx < len(current):
                                current = current[idx]
                            else:
                                valid = False
                                break
                        else:
                            valid = False
                            break
                    if valid:
                        resolved[key] = current
                        continue
            resolved[key] = value
        return resolved


tool_executor = ToolExecutor()
