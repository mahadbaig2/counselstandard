"""Progressive intake based only on explicit client statements, never legal conclusions."""
import re

FIELDS = {"name": "name", "service": "service", "country": "country", "visa type": "visa_type", "decision received": "decision_received", "application date": "application_date", "refusal date": "refusal_date"}
COUNTRIES = {"uk": "UK", "united kingdom": "UK", "pakistan": "Pakistan", "canada": "Canada", "usa": "USA", "united states": "USA", "germany": "Germany", "france": "France", "ireland": "Ireland", "italy": "Italy", "australia": "Australia"}
DATE = r"(?:today|yesterday|last (?:week|month|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|\d{4}-\d{2}-\d{2}|(?:\d{1,2}\s+)?(?:january|february|march|april|may|june|july|august|september|october|november|december)(?:\s+\d{1,4})?|\d+ (?:days?|weeks?|months?) ago)"
GREETINGS = {"hi", "hello", "helo", "heloo", "helloo", "hey", "salam", "assalamualaikum"}

def property_location(message: str, *, awaiting: bool = False) -> dict:
    value = message.strip().rstrip(".!?")
    explicit = re.fullmatch(r"(?:my|our|the) property is (?:located )?in (.{2,100})", value, re.I)
    location = explicit[1] if explicit else value
    # A bare answer is a location only in a location-question context.
    if not explicit and not awaiting:
        return {}
    if (location.casefold() in GREETINGS or location.casefold() in {"yes", "no", "okay", "ok"}
            or not re.fullmatch(r"[^\W\d_][\w '\-,]{1,99}", location)
            or re.search(r"\b(help|how|what|where|why|don't|not|thanks|name)\b", location, re.I)):
        return {}
    data = {"property_location": location}
    for country, canonical in COUNTRIES.items():
        if re.search(rf"\b{re.escape(country)}$", location, re.I):
            data["country"] = canonical
            break
    return data


def awaiting_from_reply(body: str) -> str | None:
    questions = {
        "Which city and country is the property in?": "property_location",
        "Which authority issued the notice, and what does it say is wrong?": "property_notice",
        "Did you receive a written notice, or were you told verbally?": "property_notice",
    }
    return next((field for question, field in questions.items() if question in body), None)


def extract_fields(message: str) -> dict:
    data = {}
    for line in re.split(r"[\n;]", message):
        match = re.fullmatch(r"\s*(name|service|country|visa type|decision received|application date|refusal date)\s*:\s*([^\r\n]{1,160})\s*", line, re.I)
        if match: data[FIELDS[match[1].lower()]] = match[2].strip()
    value = message.strip().rstrip(".!?").casefold()
    if re.search(r"\b(?:(?:can|could|may) i (?:book|arrange|schedule) |i (?:want|would like|need) (?:to (?:book|arrange|schedule) )?)(?:a |an )?(?:meeting|consultation|appointment)\b", value):
        data["meeting_requested"] = "yes"
    if re.search(r"\b(?:my|our|a|the)\s+(?:property|land|house)\b|\bproperty (?:dispute|matter|issue)\b", value):
        data["service"] = "Property enquiry"
        if re.search(r"\b(illegal|declared|dispute|demolish|encroach|occupied|ownership|evict|notice)\w*\b", value):
            data["issue_summary"] = message.strip()[:1000]
        data.update(property_location(message))
    elif "service" not in data and re.search(r"\brefusal(?:s)?\b", value) and re.search(r"\b(help|service|review|work|info)\b", value):
        data["service"] = "Visa refusal enquiry"
    if value in COUNTRIES: data["country"] = COUNTRIES[value]
    name = re.search(r"\bmy name is ([\w '\-]{2,80}?)(?=[,;.!?]|$)", message, re.I)
    if name: data["name"] = name[1].strip()
    # Statements of an actual refusal, including ordinary conversational wording.
    refusal = re.search(r"\b(?:(?:my|our)\s+)?(?:(uk|united kingdom|canada|usa|germany|france|ireland|italy|australia)\s+)?(?:(visitor|visit|student|work)\s+)?visa\s+(?:(?:was|got|has been|is)\s+)?(?:refused|rejected)\b|\b(?:(uk|united kingdom|canada|usa)\s+)?visa refusal\b", value)
    if refusal and not re.search(r"\b(if|not|never|wasnt|wasn't)\b", value):
        data.update(service="Visa refusal enquiry", decision_received="yes")
        country = refusal[1] or refusal[3]
        if country: data["country"] = COUNTRIES[country]
        if refusal[2]: data["visa_type"] = refusal[2]
    roman_refusal = re.search(r"\b(?:mera|meri|hamara|my)\s+(?:(uk|canada|usa)\s+(?:ka\s+)?)?visa\s+(?:refuse|reject|refused|rejected)\s*(?:ho\s*gaya|hogya|ho\s*gya|hua|ho gaya)?", value)
    if roman_refusal and not re.search(r"\b(nahi|nahin|not)\b", value):
        data.update(service="Visa refusal enquiry", decision_received="yes")
        if roman_refusal[1]: data["country"] = COUNTRIES[roman_refusal[1]]
    for key, pattern in (("application_date", rf"\bapplied\s+(?:on\s+|in\s+)?({DATE})"),
                         ("refusal_date", rf"\b(?:refused|rejected|received (?:it|the refusal|my refusal))\s+(?:on\s+|in\s+)?({DATE})")):
        match = re.search(pattern, value, re.I)
        if match: data[key] = match[1]
    return data


def intake_reply(message: str, previous: dict) -> tuple[dict, str | None]:
    from apps.api.modules.reply_policy import needs_handoff
    if needs_handoff(message): return {}, None
    fields = extract_fields(message)
    if re.fullmatch(r"(?:uk|british|united kingdom)\s+immigration[.!?]*", message.strip(), re.I):
        return {"country": "UK", "service": "UK immigration enquiry"}, "Is this about a new UK visa application, a refusal, or an existing application?"
    if previous.get("service") and fields.get("service") and fields["service"] != previous.get("service"):
        fields = {"country": None, "_awaiting": None, "issue_summary": None, **fields}
    value = message.strip().rstrip(".!?")
    awaiting = previous.get("_awaiting")
    if awaiting in {"meeting_preferences", "meeting_confirmation"} and not fields.get("meeting_requested"):
        # Keep the customer's wording; staff must confirm actual availability.
        has_day = re.search(r"\b(today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|\b\d{1,2}[/-]\d{1,2}", value, re.I)
        has_time = re.search(r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b|\b\d{1,2}:\d{2}\b", value, re.I)
        if has_day or has_time:
            fields.update(meeting_preferences=value[:1000], _awaiting="meeting_confirmation")
            return fields, ("Thank you, I've noted your preferred time. We use Pakistan time unless you specify otherwise. "
                            "Our team will check availability and confirm your consultation.")
    if previous.get("service") == "Property enquiry":
        fields.update(property_location(message, awaiting=awaiting == "property_location"))
        if awaiting == "property_notice" and not fields and not re.search(r"[?]|\b(how|what|why|help|fees?|cost)\b", value, re.I):
            if re.search(r"\b(notice|written|verbal|verbally|CDA|authority|council)\b", value, re.I):
                fields["property_notice"] = value[:1000]
        if awaiting == "property_documents" and value.lower() in {"yes", "no", "i have them", "i don't have them"}:
            fields["property_documents_available"] = value
    if awaiting == "name" and not previous.get("name") and not fields and re.fullmatch(r"[A-Z][a-z]+(?: [A-Z][a-z]+){0,3}", value) and value.lower() not in COUNTRIES and value.lower() not in GREETINGS and not re.search(r"\b(hello|hi|yes|no|yesterday|today|thanks|visa|visitor|student|work|spouse|family|business|company|registration|services|refusal)\b", value, re.I) and not re.fullmatch(DATE, value, re.I):
        fields["name"] = value
    if awaiting in {"refusal_date", "application_date"}:
        match = re.fullmatch(rf"(?:on |in |it was )?({DATE})", value, re.I)
        if match: fields[awaiting] = match[1]
    if awaiting == "visa_type" and re.fullmatch(r"(?:a |an )?(?:visit|visitor|student|work|spouse|family|business)(?: visa)?", value, re.I):
        fields["visa_type"] = value
    reason = re.split(r"[,;]\s*(?:can|could|may) i (?:book|arrange|schedule)\b", value, flags=re.I)[0]
    if awaiting == "refusal_reasons" and not (set(fields) - {"meeting_requested"}) and "?" not in reason and re.search(r"\b(financ|fund|income|bank|return|ties|document|credib|evidence|reason|balance)", reason, re.I):
        fields["refusal_reasons"] = reason[:1000]
    if awaiting == "documents" and value.lower() in {"yes", "no", "i have it", "i dont have it", "i don't have it"}:
        fields["has_refusal_letter"] = value
    if not fields: return {}, None  # A new question goes to knowledge, not a forced form.
    data = {**previous, **fields}
    if fields.get("meeting_requested"):
        fields["_awaiting"] = "meeting_preferences"
        return fields, ("Yes, I can help arrange a consultation. What day and time would suit you? "
                        "We use Pakistan time.\n\n"
                        "Our team will confirm availability before the meeting is booked.")
    if data.get("service") == "Property enquiry":
        if fields.get("property_location") or fields.get("country"):
            fields["_awaiting"] = "property_notice"
            return fields, "Thank you. Which authority issued the notice, and what does it say is wrong?"
        if fields.get("property_notice"):
            fields["_awaiting"] = "property_documents"
            return fields, "Thank you, I’ve noted that. Do you have the notice and your ownership documents available for the team to review?"
        if fields.get("property_documents_available"):
            fields["_awaiting"] = "property_review"
            return fields, "Thank you. I’ve recorded that for the team’s review. Is there a date for a response or action stated on the notice?"
        return fields, None
    # Persist new topics, but answer the service question through approved knowledge.
    if fields.get("issue_summary") or (fields.get("service") == "Visa refusal enquiry" and not fields.get("decision_received")):
        return fields, None
    if data.get("service") == "Visa refusal enquiry":
        steps = [("refusal_date", "When did you receive the refusal decision?"),
                 ("application_date", "When did you submit the application? An approximate date is fine."),
                 ("visa_type", "Which type of visa did you apply for — for example, visitor, student or work?"),
                 ("refusal_reasons", "What main reason does the refusal letter give? You can describe it in your own words."),
                 ("has_refusal_letter", "Do you have the full refusal letter available for review?")]
        if not data.get("country"): steps.insert(0, ("country", "Which country was the visa application for?"))
        for field, question in steps:
            if not data.get(field):
                fields["_awaiting"] = "documents" if field == "has_refusal_letter" else field
                opening = "I'm sorry to hear about your refusal.\n\n" if not previous.get("decision_received") else "Thank you. "
                return fields, opening + question
        fields["_awaiting"] = "next_step"
        return fields, "Thank you. Would you like help arranging a review of your refusal letter and supporting documents? The team will assess the available options."
    if fields.get("name"):
        return fields, f"Thank you, {fields['name']}. What would you like help with?"
    if not data.get("service"):
        return fields, "Thank you. What would you like help with?"
    if not data.get("country"):
        return fields, "Which country does your enquiry concern?"
    return fields, "Thank you. What would you like to understand about this service first?"


def recover_topic(previous: dict, messages) -> dict:
    """Recover explicit recent client topics; never infer identity from OCR or bot text."""
    recovered = {}
    for item in messages:
        if item.direction == "outbound" and getattr(item, "state", None) in {"sent", "delivered", "read"}:
            awaiting = awaiting_from_reply(item.body or "")
            if awaiting:
                recovered["_awaiting"] = awaiting
        if item.direction != "inbound" or item.kind != "text":
            continue
        fields = extract_fields(item.body or "")
        context = {**previous, **recovered}
        if context.get("service") == "Property enquiry":
            fields.update(property_location(item.body or "", awaiting=context.get("_awaiting") == "property_location"))
        if fields.get("service"):
            if fields["service"] != {**previous, **recovered}.get("service"):
                recovered.update(country=None, issue_summary=None, _awaiting=None)
            recovered.update(fields)
        else:
            recovered.update({k: v for k, v in fields.items() if k in {"country", "property_location"}})
        if fields.get("property_location"):
            recovered["_awaiting"] = "property_notice"
            if previous.get("name") == fields["property_location"]:
                recovered["name"] = None
    if str(previous.get("name", "")).casefold() in GREETINGS:
        recovered["name"] = None
    return {k: v for k, v in recovered.items() if previous.get(k) != v}


def introduce_name(body: str, previous: dict, fields: dict) -> tuple[str, dict]:
    """Ask once alongside the substantive answer; never block assistance on identity."""
    if not previous.get("name") and not fields.get("name") and not previous.get("_name_asked"):
        return body + "\n\nMay I have your name?", {**fields, "_name_asked": True}
    return body, fields


def fee_question(message: str) -> bool:
    return bool(re.search(r"\b(fees?|charges?|cost|price|pricing|how much|kitn[aiy]|paisa|paisay)\b", message, re.I))


def service_context(data: dict) -> str:
    return " ".join(str(data.get(k, "")) for k in ("country", "service") if data.get(k)).replace(" enquiry", "").strip()


def retrieval_question(message: str, data: dict) -> str:
    from apps.api.modules.reply_policy import service_overview_requested
    if service_overview_requested(message):
        return message
    # Explicit new topics take precedence over the current enquiry topic.
    if re.search(r"\b(student|spouse|property|company|business|work|canada|usa|germany)\b", message, re.I):
        return message
    if service_context(data):
        return f"{service_context(data)}. {data.get('issue_summary', '')}: {message}"
    return message


FIELD_LABELS = {"meeting_requested": "Consultation requested", "property_location": "Property location", "property_notice": "Property notice", "issue_summary": "Client's issue", "campaign": "Campaign", "ad_source_id": "Ad source", "ad_campaign_id": "Ad campaign", "inspection_status": "Refusal inspection", "inspection_due": "Inspection due", "name": "Name", "country": "Country", "service": "Enquiry", "visa_type": "Visa type",
    "refusal_date": "Refusal received", "application_date": "Application submitted", "refusal_reasons": "Refusal reasons",
    "has_refusal_letter": "Refusal letter available", "decision_received": "Decision received", "asked_fees": "Asked about fees"}


def conversation_progress(data: dict) -> tuple[str, str]:
    summary = "\n".join(f"{label}: {data[key]}" for key, label in FIELD_LABELS.items() if data.get(key))
    if data.get("meeting_preferences"):
        summary += "\nPreferred consultation time (customer wording): " + data["meeting_preferences"]
        summary += "\nScheduling default: Pakistan time; honour any explicit alternative"
    awaiting = data.get("_awaiting")
    prompts = {"property_location": "Confirm property location", "property_notice": "Collect the issuing authority and notice details", "property_documents": "Arrange review of the notice and ownership documents", "refusal_date": "Ask when the refusal decision was received", "application_date": "Confirm the application date",
        "visa_type": "Confirm the visa type", "refusal_reasons": "Collect the refusal reasons", "documents": "Obtain the refusal letter",
        "next_step": "Arrange a staff review of the refusal and confirm the scope", "country": "Confirm the country"}
    next_action = prompts.get(awaiting, "Continue the enquiry and clarify the help needed")
    if data.get("meeting_requested"):
        next_action = "Confirm consultation preferences and staff availability; meeting is not yet booked"
    if data.get("asked_fees"):
        next_action += "; confirm the applicable scope and fee after review"
    return summary or "Conversation started; service details are not yet known.", next_action
