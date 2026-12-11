import os, json, time, base64
from cryptography.hazmat.primitives import serialization

PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAxt2/LOVWnauCr+B4/486P6D8HnboIT8jm6w++M6qdv4=
-----END PUBLIC KEY-----"""

def verify_license():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    lic_path = os.path.join(base_dir, ".bot_license")
    if not os.path.exists(lic_path):
        return False
    token = open(lic_path, encoding="utf-8").read().strip()
    if not token.startswith("LIC-"):
        return False
    try:
        raw = base64.urlsafe_b64decode(token[4:].encode())
        payload, sig = raw.rsplit(b".", 1)
        pub = serialization.load_pem_public_key(PUBLIC_KEY_PEM.encode())
        pub.verify(sig, payload)
        data = json.loads(payload.decode())
        return int(data.get("exp", 0)) > int(time.time())
    except Exception:
        return False

if not verify_license():
    raise RuntimeError("Invalid or expired bot license!")

def check_bot_active(username="", admins=None):
    try:
        if "verify_license" in globals():
            res = verify_license()
            if isinstance(res, tuple):
                return bool(res[0]), str(res[1]) if len(res) > 1 else "OK", res[2] if len(res) > 2 else None
            return bool(res), "OK", None
    except Exception as e:
        return False, str(e), None
    return True, "OK", None
