from app.services.rag import build_prompt

CHUNK = {
    "id": "c1",
    "content": "Report the fraud at the national portal within the golden hour.",
    "metadata": {"source": "NCRP", "title": "Reporting guide", "section": "Step 1"},
    "distance": 0.1,
}


def test_includes_source_header_and_content_when_chunks_found():
    prompt = build_prompt("I was scammed", [CHUNK])
    assert "[Source 1: NCRP - Reporting guide - Step 1]" in prompt
    assert CHUNK["content"] in prompt
    assert "No specific official documents" not in prompt


def test_header_omits_missing_title_and_section():
    chunk = {**CHUNK, "metadata": {"source": "CERT-In"}}
    assert "[Source 1: CERT-In]" in build_prompt("q", [chunk])


def test_falls_back_to_general_guidance_when_nothing_retrieved():
    prompt = build_prompt("I was scammed", [])
    assert "No specific official documents found" in prompt


def test_numbers_multiple_sources_in_order():
    second = {**CHUNK, "id": "c2", "metadata": {"source": "RBI"}}
    prompt = build_prompt("q", [CHUNK, second])
    assert prompt.index("[Source 1: NCRP") < prompt.index("[Source 2: RBI]")


def test_default_persona_is_sop_assistant():
    prompt = build_prompt("q", [CHUNK])
    assert "expert Indian Cyber-SOP Assistant" in prompt
    assert "Fraud Analyst" not in prompt


def test_uploaded_image_switches_to_fraud_analyst_and_includes_ocr_text():
    prompt = build_prompt("is this real?", [], extra_context="You won 10 lakh, click now")
    assert "Cyber Fraud Analyst" in prompt
    assert "You won 10 lakh, click now" in prompt


def test_scope_guard_and_official_reporting_channels_are_present():
    prompt = build_prompt("q", [])
    assert "I am a Cyber SOP Assistant designed to help with online safety and fraud reporting only" in prompt
    assert "https://cybercrime.gov.in" in prompt
    assert "1930" in prompt


def test_language_rules_apply_only_for_tamil_and_hindi():
    assert "TAMIL GENERATION RULES" in build_prompt("q", [], language="Tamil")
    assert "HINDI GENERATION RULES" in build_prompt("q", [], language="hindi")
    english = build_prompt("q", [], language="English")
    assert "TAMIL GENERATION RULES" not in english
    assert "HINDI GENERATION RULES" not in english


def test_target_language_is_requested_in_the_response_section():
    prompt = build_prompt("q", [], language="Tamil")
    assert "RESPONSE (Tamil):" in prompt
    assert "You MUST respond in Tamil" in prompt


def test_user_message_is_included_verbatim():
    assert "USER QUERY:\nmy upi got hacked" in build_prompt("my upi got hacked", [])
