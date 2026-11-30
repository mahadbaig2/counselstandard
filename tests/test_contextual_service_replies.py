from types import SimpleNamespace

from apps.api.modules.conversation_intake import intake_reply, recover_topic, retrieval_question
from apps.api.modules.reply_policy import contextual_service_reply, service_overview_requested, quick_reply


def test_fee_followup_does_not_request_received_letter_again():
    import asyncio
    from apps.api.modules.reply_policy import select_reply
    source = {"source_path": "curated:counsel-fees", "content": "Fees depend on scope after review.",
              "source_id": "fees", "content_sha256": "hash", "is_mock": False}
    data = {"service": "Visa refusal enquiry", "country": "UK", "refusal_date": "yesterday",
            "has_refusal_letter": "yes"}
    result = asyncio.run(select_reply(None, "How much do you charge?", [], [source], data))
    assert "consultation" in result["body"]
    assert "full refusal letter available" not in result["body"]
    data["meeting_requested"] = "yes"
    result = asyncio.run(select_reply(None, "How much do you charge?", [], [source], data))
    assert "confirm availability" in result["body"]


def property_source():
    return {"source_path": "website:counsel-page-commercial-law-property-title-due-diligence",
            "content": "Review the title material and correspondence. The scope is agreed after review.",
            "source_id": "property", "content_sha256": "hash", "is_mock": False}


def test_typo_greeting_is_not_a_name():
    fields, reply = intake_reply("Heloo", {"_name_asked": True})
    assert "name" not in fields
    assert quick_reply("Heloo")


def test_property_topic_survives_vague_followups_without_old_country():
    fields, reply = intake_reply("My property has been declared illegal",
        {"service": "Visa refusal enquiry", "country": "UK", "_awaiting": "refusal_date"})
    assert fields["service"] == "Property enquiry"
    assert fields["country"] is None and fields["_awaiting"] is None
    assert reply is None
    for question in ("How can you help me with this", "I need your help what can I do"):
        query = retrieval_question(question, fields)
        assert "Property" in query and "illegal" in query
        result = contextual_service_reply(question, fields, [property_source()])
        assert result and not result["escalate"]
        assert "ownership papers" in result["body"] and "written notice" in result["body"]
        assert len(result["body"].split()) < 90
        assert result["sources"][0]["source_id"] == "property"
    assert contextual_service_reply("What can I do", fields, []) is None
    assert contextual_service_reply("Should I appeal?", fields, [property_source()]) is None
    country_fields, immediate = intake_reply("Pakistan", fields)
    assert "Which authority" in immediate and country_fields["country"] == "Pakistan"
    result = contextual_service_reply("Pakistan", {**fields, **country_fields}, [property_source()])
    assert "Which authority" in result["body"]


def test_recover_client_topic_not_document_or_assistant():
    history = [
        SimpleNamespace(direction="inbound", kind="text", body="My property has been declared illegal"),
        SimpleNamespace(direction="outbound", kind="text", body="My UK visa was refused"),
        SimpleNamespace(direction="inbound", kind="document", body="My UK visa was refused"),
    ]
    recovered = recover_topic({"name": "Heloo", "service": "Visa refusal enquiry", "country": "UK"}, history)
    assert recovered["service"] == "Property enquiry"
    assert recovered["name"] is None and recovered["country"] is None


def test_general_service_overview_overrides_current_topic():
    question = "What other services do you offer"
    assert service_overview_requested(question)
    assert retrieval_question(question, {"service":"Property enquiry"}) == question


def test_location_answer_and_notice_progress_preserve_original_issue():
    from apps.api.modules.conversation_intake import awaiting_from_reply
    state = {"_name_asked": True}
    fields, _ = intake_reply("My property has been declared illegal", state)
    state.update(fields)
    result = contextual_service_reply("How can you help with my property issues", state, [property_source()])
    state["_awaiting"] = awaiting_from_reply(result["body"])
    assert state["_awaiting"] == "property_location"
    fields, response = intake_reply("Islamabad Pakistan", state)
    state.update(fields)
    assert state["property_location"] == "Islamabad Pakistan" and state["country"] == "Pakistan"
    assert not state.get("name") and "illegal" in state["issue_summary"]
    assert "Which authority" in response
    fields, response = intake_reply("My property is in Islamabad", state)
    state.update(fields)
    assert state["property_location"] == "Islamabad"
    assert "illegal" in state["issue_summary"] and "Which authority" in response
    fields, response = intake_reply("CDA sent a written notice", state)
    state.update(fields)
    assert state["property_notice"] == "CDA sent a written notice"
    assert state["_awaiting"] == "property_documents"
    assert "ownership documents" in response
    assert not intake_reply("How much do you charge?", state)[0]


def test_recover_existing_misclassified_location_without_losing_issue():
    history = [
        SimpleNamespace(direction="inbound", kind="text", body="My property has been declared illegal"),
        SimpleNamespace(direction="outbound", kind="text", state="delivered", body="Which city and country is the property in?"),
        SimpleNamespace(direction="inbound", kind="text", body="Islamabad Pakistan"),
        SimpleNamespace(direction="inbound", kind="text", body="My property is in Islamabad"),
    ]
    old = {"name": "Islamabad Pakistan", "service": "Property enquiry", "issue_summary": "My property is in Islamabad"}
    repaired = {**old, **recover_topic(old, history)}
    assert repaired["name"] is None
    assert repaired["country"] == "Pakistan"
    assert repaired["property_location"] == "Islamabad"
    assert "illegal" in repaired["issue_summary"]
    assert repaired["_awaiting"] == "property_notice"


def test_location_prompt_does_not_capture_questions_or_identity():
    state = {"service":"Property enquiry", "_awaiting":"property_location", "_name_asked":True}
    for text in ("How can you help", "Yes", "Heloo"):
        fields, _ = intake_reply(text, state)
        assert "property_location" not in fields and "name" not in fields
    fields, _ = intake_reply("My name is Mahad", state)
    assert fields["name"] == "Mahad" and "property_location" not in fields
