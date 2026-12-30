"""
Verification tests for Kannada Language Localization
"""
from translations import get_text, TRANSLATIONS

def test_kannada_translations_exist():
    assert 'kn' in TRANSLATIONS
    assert get_text('app_name', lang='kn') == 'ಮೆಡಿಸ್ಟಾಕ್'
    assert get_text('nav_dashboard', lang='kn') == 'ಡ್ಯಾಶ್‌ಬೋರ್ಡ್'
    assert get_text('nav_medicines', lang='kn') == 'ಔಷಧಿಗಳ ಪಟ್ಟಿ'
    assert get_text('nav_expiry', lang='kn') == 'ಅವಧಿ ಮುಕ್ತಾಯ ನಿರ್ವಹಣೆ'
    assert get_text('nav_low_stock', lang='kn') == 'ಕಡಿಮೆ ದಾಸ್ತಾನು ಎಚ್ಚರಿಕೆಗಳು'
    assert get_text('kpi_total_medicines', lang='kn') == 'ಒಟ್ಟು ಔಷಧಿಗಳು'
    assert get_text('kpi_available_stock', lang='kn') == 'ಲಭ್ಯವಿರುವ ದಾಸ್ತಾನು'
    assert get_text('kpi_expired_batches', lang='kn') == 'ಅವಧಿ ಮುಗಿದ ಬ್ಯಾಚ್‌ಗಳು'
    assert get_text('badge_expired', lang='kn') == 'ಅವಧಿ ಮುಗಿದಿದೆ (Expired)'

def test_language_switch_endpoint():
    from app import create_app
    from config import TestConfig
    
    app = create_app(TestConfig)
    client = app.test_client()
    
    # Check default is English
    resp = client.get('/login')
    html = resp.get_data(as_text=True)
    assert 'MediStock' in html
    
    # Switch to Kannada
    resp = client.get('/set-language/kn', follow_redirects=True)
    assert resp.status_code == 200
    
    # Set session login
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['full_name'] = 'Admin'
        sess['role'] = 'admin'
        sess['lang'] = 'kn'
        
    resp = client.get('/dashboard')
    html = resp.get_data(as_text=True)
    assert 'ಮೆಡಿಸ್ಟಾಕ್' in html
    assert 'ಡ್ಯಾಶ್‌ಬೋರ್ಡ್' in html
    assert 'ಒಟ್ಟು ಔಷಧಿಗಳು' in html
    assert 'ಲಭ್ಯವಿರುವ ದಾಸ್ತಾನು' in html
    assert 'ಅವಧಿ ಮುಕ್ತಾಯ ನಿರ್ವಹಣೆ' in html

