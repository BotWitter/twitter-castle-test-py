# castle_verify/config/endpoints.py
BASE_URL = "https://api.x.com/1.1"
LOGIN_PAGE = "https://x.com/i/flow/login"
HOME_URL = "https://x.com"

# New JFAPI onboarding flow (Twitter 2026-05 rewrite).
ONBOARDING_LANDING = "https://x.com/i/jfapi/onboarding/web/landing"
ONBOARDING_LOGIN = "https://x.com/i/jfapi/onboarding/web?mode=login"
BEGIN_LOGIN_ACTION = "https://x.com/i/jfapi/onboarding/web/actions/begin_login"

# JFAPI client version sent as x-jf-v header.
JFAPI_VERSION = "JP-5"

# Castle backend: base URL + the token path appended to it.
CASTLE_BASE_URL = "https://castle.botwitter.com"
CASTLE_TOKEN_PATH = "/generate/web"
