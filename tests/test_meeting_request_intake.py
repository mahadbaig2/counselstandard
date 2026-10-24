import pytest

from apps.api.modules.conversation_intake import intake_reply, conversation_progress


@pytest.mark.parametrize("message", [
    "The letter says employer's evidence was incomplete, can I book a consultation",
    "Can I book a consultation?",
    "I would like to book a consultation.",
    "I want a meeting",
])
def test_explicit_meeting_request_is_acknowledged_before_more_intake(message):
    previous = {"service": "Visa refusal enquiry", "country": "UK",
                "visa_type": "work", "_awaiting": "refusal_reasons"}
    fields, reply = intake_reply(message, previous)
    assert fields["meeting_requested"] == "yes"
    assert fields["_awaiting"] == "meeting_preferences"
    assert "Pakistan time" in reply
    assert "which time zone" not in reply
    assert "confirm availability" in reply
    summary, next_action = conversation_progress({**previous, **fields})
    assert "Consultation requested: yes" in summary
    assert "not yet booked" in next_action


@pytest.mark.parametrize("message", [
    "I don't want a meeting",
    "How much does a consultation cost?",
    "I already booked a consultation",
])
def test_other_questions_do_not_create_a_new_meeting_request(message):
    fields, _ = intake_reply(message, {"service": "Visa refusal enquiry"})
    assert not fields.get("meeting_requested")


def test_meeting_preference_is_saved_without_claiming_booking():
    text = "For this synthetic test, tomorrow at 3 PM Pakistan time works for me"
    fields, reply = intake_reply(text, {"meeting_requested": "yes", "_awaiting": "meeting_preferences"})
    assert fields["meeting_preferences"] == text
    assert fields["_awaiting"] == "meeting_confirmation"
    assert "check availability" in reply
    summary, _ = conversation_progress(fields)
    assert text in summary


def test_fee_question_does_not_become_meeting_preference():
    fields, _ = intake_reply("What does the consultation cost?", {"_awaiting": "meeting_preferences"})
    assert "meeting_preferences" not in fields
