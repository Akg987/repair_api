import base64, hashlib, hmac, json, time
from django.conf import settings

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))

def create_token(user_type: str, customer_id=None) -> str:
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64(json.dumps({
        "type": user_type,
        "customer_id": customer_id,
        "exp": int(time.time()) + 60 * 60 * 24,           
    }).encode())
    msg = f"{header}.{payload}".encode()
    sig = _b64(hmac.new(settings.SECRET_KEY.encode(), msg, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"

def decode_token(token: str):
    try:
        header, payload, sig = token.split(".")
        expected = _b64(hmac.new(settings.SECRET_KEY.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return None
        data = json.loads(_unb64(payload))
        if data.get("exp", 0) < int(time.time()):
            return None
        return data
    except Exception:
        return None

def user_from_request(request):
    token = request.COOKIES.get("jwt_token", "")
    auth = request.META.get("HTTP_AUTHORIZATION", "")
    if auth.startswith("Bearer "):
        token = auth.split(" ", 1)[1]
    data = decode_token(token) if token else None
    if data:
        return data.get("type", "support"), data.get("customer_id")
    return request.META.get("HTTP_X_USER_TYPE", "customer"), request.META.get("HTTP_X_CUSTOMER_ID") or None
