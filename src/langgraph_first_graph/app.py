import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph


class EmailState(TypedDict):
    # The email being processed
    email: Dict[str, Any]  # Contains subject, sender, body, etc.

    # Category of the email (inquiry, complaint, etc.)
    email_category: Optional[str]

    # Reason why the email was marked as spam
    spam_reason: Optional[str]

    # Analysis and decisions
    is_spam: Optional[bool]

    # Response generation
    email_draft: Optional[str]

    # Processing metadata
    messages: List[Dict[str, Any]]  # Track conversation with LLM for analysis


def _require_api_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set in the environment.")


class _MockResponse:
    def __init__(self, content: str):
        self.content = content


class _MockChatModel:
    """Simple mock model to run the graph without API calls."""

    def __init__(self, rules: List[Dict[str, Any]]):
        self.rules = rules

    def invoke(self, messages: List[HumanMessage]) -> _MockResponse:
        prompt = messages[0].content.lower()
        for rule in self.rules:
            contains = [s.lower() for s in rule.get("contains", [])]
            if any(s in prompt for s in contains):
                return _MockResponse(rule["response"])
        return _MockResponse("Legitimate. Category: request.")


def _default_mock_rules() -> List[Dict[str, Any]]:
    return [
        {
            "contains": ["lottery", "prize", "bank details"],
            "response": "Spam. Reason: lottery scam requesting money and bank details.",
        },
        {
            "contains": ["question", "schedule a call", "consulting services"],
            "response": "Legitimate. Category: inquiry.",
        },
    ]


def _load_mock_rules(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return _default_mock_rules()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return _default_mock_rules()
    cleaned: List[Dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        contains = item.get("contains")
        response = item.get("response")
        if isinstance(contains, list) and isinstance(response, str):
            cleaned.append({"contains": contains, "response": response})
    return cleaned or _default_mock_rules()


_MODEL = None


def _create_model():
    if os.getenv("USE_MOCK_LLM") == "1":
        default_path = Path(__file__).with_name("mock_responses.json")
        path = Path(os.getenv("MOCK_RESPONSES_PATH", str(default_path)))
        return _MockChatModel(_load_mock_rules(path))
    return ChatOpenAI(temperature=0)


def _get_model():
    global _MODEL
    if _MODEL is None:
        _MODEL = _create_model()
    return _MODEL


def read_email(state: EmailState):
    """Alfred reads and logs the incoming email."""
    email = state["email"]
    print(
        f"Alfred is processing an email from {email['sender']} "
        f"with subject: {email['subject']}"
    )
    return {}


def classify_email(state: EmailState):
    """Alfred uses an LLM to determine if the email is spam or legitimate."""
    email = state["email"]

    prompt = f"""
    As Alfred the butler, analyze this email and determine if it is spam or legitimate.

    Email:
    From: {email['sender']}
    Subject: {email['subject']}
    Body: {email['body']}
    First, determine if this email is spam. If it is spam, explain why.
    If it is legitimate, categorize it (inquiry, complaint, thank you, etc.).
    """

    messages = [HumanMessage(content=prompt)]
    response = _get_model().invoke(messages)

    response_text = response.content.lower()
    is_spam = "spam" in response_text and "not spam" not in response_text

    spam_reason = None
    if is_spam and "reason:" in response_text:
        spam_reason = response_text.split("reason:")[1].strip()

    email_category = None
    if not is_spam:
        categories = ["inquiry", "complaint", "thank you", "request", "information"]
        for category in categories:
            if category in response_text:
                email_category = category
                break

    new_messages = state.get("messages", []) + [
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": response.content},
    ]

    return {
        "is_spam": is_spam,
        "spam_reason": spam_reason,
        "email_category": email_category,
        "messages": new_messages,
    }


def handle_spam(state: EmailState):
    """Alfred discards spam email with a note."""
    print(f"Alfred has marked the email as spam. Reason: {state['spam_reason']}")
    print("The email has been moved to the spam folder.")
    return {}


def draft_response(state: EmailState):
    """Alfred drafts a preliminary response for legitimate emails."""
    email = state["email"]
    category = state["email_category"] or "general"

    prompt = f"""
    As Alfred the butler, draft a polite preliminary response to this email.

    Email:
    From: {email['sender']}
    Subject: {email['subject']}
    Body: {email['body']}

    This email has been categorized as: {category}

    Draft a brief, professional response that Mr. Hugg can review and personalize before sending.
    """

    messages = [HumanMessage(content=prompt)]
    response = _get_model().invoke(messages)

    new_messages = state.get("messages", []) + [
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": response.content},
    ]

    return {"email_draft": response.content, "messages": new_messages}


def notify_mr_hugg(state: EmailState):
    """Alfred notifies Mr. Hugg about the email and presents the draft response."""
    email = state["email"]
    print("\n" + "=" * 50)
    print(f"Sir, you've received an email from {email['sender']}.")
    print(f"Subject: {email['subject']}")
    print(f"Category: {state['email_category']}")
    print("\nI've prepared a draft response for your review:")
    print("-" * 50)
    print(state["email_draft"])
    print("=" * 50 + "\n")
    return {}


def route_email(state: EmailState) -> str:
    """Determine the next step based on spam classification."""
    if state["is_spam"]:
        return "spam"
    return "legitimate"


def build_graph():
    email_graph = StateGraph(EmailState)
    email_graph.add_node("read_email", read_email)
    email_graph.add_node("classify_email", classify_email)
    email_graph.add_node("handle_spam", handle_spam)
    email_graph.add_node("draft_response", draft_response)
    email_graph.add_node("notify_mr_hugg", notify_mr_hugg)

    email_graph.add_edge(START, "read_email")
    email_graph.add_edge("read_email", "classify_email")
    email_graph.add_conditional_edges(
        "classify_email",
        route_email,
        {"spam": "handle_spam", "legitimate": "draft_response"},
    )
    email_graph.add_edge("handle_spam", END)
    email_graph.add_edge("draft_response", "notify_mr_hugg")
    email_graph.add_edge("notify_mr_hugg", END)

    return email_graph.compile()


def run_example():
    if os.getenv("USE_MOCK_LLM") != "1":
        _require_api_key()
    graph = build_graph()

    legitimate_email = {
        "sender": "john.smith@example.com",
        "subject": "Question about your services",
        "body": (
            "Dear Mr. Hugg, I was referred to you by a colleague and I'm "
            "interested in learning more about your consulting services. "
            "Could we schedule a call next week? Best regards, John Smith"
        ),
    }

    spam_email = {
        "sender": "winner@lottery-intl.com",
        "subject": "YOU HAVE WON $5,000,000!!!",
        "body": (
            "CONGRATULATIONS! You have been selected as the winner of our "
            "international lottery! To claim your $5,000,000 prize, please "
            "send us your bank details and a processing fee of $100."
        ),
    }

    print("\nProcessing legitimate email...")
    graph.invoke(
        {
            "email": legitimate_email,
            "is_spam": None,
            "spam_reason": None,
            "email_category": None,
            "email_draft": None,
            "messages": [],
        }
    )

    print("\nProcessing spam email...")
    graph.invoke(
        {
            "email": spam_email,
            "is_spam": None,
            "spam_reason": None,
            "email_category": None,
            "email_draft": None,
            "messages": [],
        }
    )


def main():
    run_example()


if __name__ == "__main__":
    main()
