
#!/usr/bin/env python3

"""
NH Live TV API
REVERSE ENGINEERED BY MK @SHANKARZEN
"""

import time
import hmac
import hashlib
import json
import requests

from flask import Flask, request, Response
from Crypto.Cipher import AES
from typing import Any


# ================= CONFIG =================

BASE_URL = "https://nh-livetv-vault.monikakar892.workers.dev"

# Use credentials you are authorized to use.
HMAC_SECRET = b"NH_L1V3_TV_SH13LD_2026_V2_S3CR3T_K3Y"

AES_KEY = bytes.fromhex(
    "7a4f9c2e81b60d53e4a91f7c3b82d605f1e84c92a73b5d10c6e92a48b70d3f51"
)

PORT = 5000
TIMEOUT = 20


# ================= APP =================

app = Flask(__name__)

session = requests.Session()

session.headers.update({
    "User-Agent": "NHLiveTV/2.0",
    "Accept": "*/*"
})


# ================= JSON RESPONSE =================

def json_response(
    data: Any,
    status: int = 200
) -> Response:

    output = json.dumps(
        data,
        indent=4,
        ensure_ascii=False
    )

    return Response(
        output,
        status=status,
        content_type="application/json; charset=utf-8"
    )


# ================= SECURITY =================

def generate_signature(
    type_: str,
    code: str,
    timestamp: int
) -> str:

    message = f"{type_}:{code}:{timestamp}".encode()

    return hmac.new(
        HMAC_SECRET,
        message,
        hashlib.sha256
    ).hexdigest()


def generate_headers(
    type_: str,
    code: str
) -> dict:

    timestamp = int(time.time())

    return {
        "X-NH-TS": str(timestamp),
        "X-NH-SIG": generate_signature(
            type_,
            code,
            timestamp
        )
    }


# ================= DECRYPTION =================

def decrypt_response(data: bytes) -> str:

    if len(data) < 28:
        raise ValueError("Invalid encrypted payload")

    iv = data[:12]
    ciphertext = data[12:-16]
    tag = data[-16:]

    cipher = AES.new(
        AES_KEY,
        AES.MODE_GCM,
        nonce=iv
    )

    decrypted = cipher.decrypt_and_verify(
        ciphertext,
        tag
    )

    return decrypted.decode("utf-8")


# ================= UPSTREAM GET =================

def upstream_get(
    endpoint: str,
    type_: str,
    code: str,
    params: dict
):

    headers = generate_headers(
        type_,
        code
    )

    response = session.get(
        f"{BASE_URL}{endpoint}",
        params=params,
        headers=headers,
        timeout=TIMEOUT
    )

    response.raise_for_status()

    return response


# ================= HOME =================

@app.route("/", methods=["GET"])
def home():

    return json_response({
        "success": True,
        "name": "NH Live TV Browser API",
        "version": "1.0",
        "method": "GET",
        "endpoints": {
            "channels": "/api/channels?t=country&c=in",
            "device_sync": "/api/device/sync?deviceId=12345&deviceModel=Xiaomi%2014"
        }
    })


# ================= CHANNELS =================

@app.route("/api/channels", methods=["GET"])
def get_channels():

    type_ = request.args.get(
        "t", ""
    ).strip().lower()

    code = request.args.get(
        "c", ""
    ).strip().lower()

    if type_ not in [
        "country",
        "category",
        "language"
    ]:

        return json_response({
            "success": False,
            "error": "Invalid type",
            "allowed": [
                "country",
                "category",
                "language"
            ]
        }, 400)

    if not code:

        return json_response({
            "success": False,
            "error": "Missing required parameter: c"
        }, 400)

    try:

        response = upstream_get(
            "/v2/sync",
            type_,
            code,
            {
                "t": type_,
                "c": code
            }
        )

        decrypted = decrypt_response(
            response.content
        )

        try:
            data = json.loads(decrypted)

        except json.JSONDecodeError:
            data = decrypted

        return json_response({
            "success": True,
            "type": type_,
            "code": code,
            "data": data
        })

    except requests.Timeout:

        return json_response({
            "success": False,
            "error": "Upstream request timeout"
        }, 504)

    except requests.RequestException:

        return json_response({
            "success": False,
            "error": "Upstream request failed"
        }, 502)

    except (ValueError, UnicodeDecodeError):

        return json_response({
            "success": False,
            "error": "Invalid encrypted response"
        }, 502)

    except Exception:

        return json_response({
            "success": False,
            "error": "Internal processing error"
        }, 500)


# ================= DEVICE SYNC =================

@app.route("/api/device/sync", methods=["GET"])
def device_sync():

    device_id = request.args.get(
        "deviceId", ""
    ).strip()

    device_model = request.args.get(
        "deviceModel",
        "Unknown"
    ).strip()

    if not device_id:

        return json_response({
            "success": False,
            "error": "Missing required parameter: deviceId"
        }, 400)

    try:

        response = upstream_get(
            "/v2/device/sync",
            "device",
            device_id,
            {
                "deviceId": device_id,
                "deviceModel": device_model
            }
        )

        try:
            data = response.json()

        except ValueError:
            data = response.text

        return json_response({
            "success": True,
            "data": data
        })

    except requests.Timeout:

        return json_response({
            "success": False,
            "error": "Upstream request timeout"
        }, 504)

    except requests.RequestException:

        return json_response({
            "success": False,
            "error": "Upstream request failed"
        }, 502)

    except Exception:

        return json_response({
            "success": False,
            "error": "Internal server error"
        }, 500)


# ================= 404 =================

@app.errorhandler(404)
def not_found(error):

    return json_response({
        "success": False,
        "error": "Endpoint not found"
    }, 404)


# ================= 405 =================

@app.errorhandler(405)
def method_not_allowed(error):

    return json_response({
        "success": False,
        "error": "Method not allowed."
    }, 405)


# ================= RUN =================

if __name__ == "__main__":

    print("=" * 45)
    print("NH LIVE TV API")
    print("=" * 45)
    print("Server: http://127.0.0.1:5000")
    print("Method: GET")
    print("=" * 45)

    app.run(
        host="0.0.0.0",
        port=PORT,
        debug=False
    )
