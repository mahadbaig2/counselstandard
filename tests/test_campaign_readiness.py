from scripts.check_campaign_readiness import configuration_checks
from scripts.sync_env import plan
import pytest

def test_readiness_does_not_call_test_number_launch_ready():
    checks=configuration_checks({'WHATSAPP_PILOT_PHONE_NUMBER_ID':'1380844311777429','WHATSAPP_PUBLIC_INTAKE_ENABLED':'true'})
    assert not checks['real_business_number_configured']
    assert not checks['approved_knowledge_enabled']

def test_public_env_sync_refuses_meta_test_number():
    with pytest.raises(ValueError,match='real WhatsApp'):
        plan({'WHATSAPP_PUBLIC_INTAKE_ENABLED':'true','WHATSAPP_PILOT_PHONE_NUMBER_ID':'1380844311777429'})

def test_public_switch_is_synced_only_to_backend():
    values=plan({'WHATSAPP_PUBLIC_INTAKE_ENABLED':'true','WHATSAPP_PILOT_PHONE_NUMBER_ID':'123456789'})
    assert values['railway']['WHATSAPP_PUBLIC_INTAKE_ENABLED']=='true'
    assert 'WHATSAPP_PUBLIC_INTAKE_ENABLED' not in values['vercel']
