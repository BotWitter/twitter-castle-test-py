# castle_verify/config/endpoints.py
BASE_URL = "https://api.x.com/1.1"
LOGIN_PAGE = "https://x.com/i/flow/login"
HOME_URL = "https://x.com"

# New JFAPI onboarding flow — jf.x.com host (2026-08 capture).
ONBOARDING_LANDING = "https://jf.x.com/onboarding/web/landing"
ONBOARDING_PASSKEY_ONE_FA = "https://jf.x.com/onboarding/web/remotes/passkey_one_fa?form_id=landing"
BEGIN_LOGIN_ACTION = "https://jf.x.com/onboarding/web/actions/begin_login"

# JFAPI client version sent as x-jf-v header.
JFAPI_VERSION = "JP-5"

# Castle backend: base URL + the token path appended to it.
CASTLE_BASE_URL = "https://castle.botwitter.com"
CASTLE_TOKEN_PATH = "/generate/web"

IP_ECHO_URL = "https://icanhazip.com"
IP_ECHO_FALLBACK_URL = "https://api.ipify.org/"
