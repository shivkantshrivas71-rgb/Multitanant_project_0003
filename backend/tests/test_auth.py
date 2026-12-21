from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

from bson import ObjectId
import jwt

from app.config import settings
from app.core.security import hash_password
from app.main import app


def run_coro(coro):
    """Drive an async coroutine synchronously without opening event-loop sockets."""
    try:
        while True:
            coro.send(None)
    except StopIteration as stop:
        return stop.value


def asgi_request(method: str, path: str, json_body=None, headers=None):
    """Execute a full ASGI request against FastAPI without socket creation."""
    body_bytes = json.dumps(json_body).encode("utf-8") if json_body is not None else b""
    raw_headers = [(b"content-type", b"application/json")]
    for k, v in (headers or {}).items():
        raw_headers.append((k.lower().encode("latin-1"), v.encode("latin-1")))

    path_only, _, qs_part = path.partition("?")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path_only,
        "raw_path": path_only.encode("ascii"),
        "query_string": qs_part.encode("ascii"),
        "headers": raw_headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent_body = False
    status_code = None
    response_headers = {}
    response_chunks = []

    async def receive():
        nonlocal sent_body
        if not sent_body:
            sent_body = True
            return {"type": "http.request", "body": body_bytes, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal status_code, response_headers
        if message["type"] == "http.response.start":
            status_code = message["status"]
            response_headers = {
                k.decode("latin-1"): v.decode("latin-1")
                for k, v in message.get("headers", [])
            }
        elif message["type"] == "http.response.body":
            response_chunks.append(message.get("body", b""))

    run_coro(app(scope, receive, send))
    raw_resp = b"".join(response_chunks).decode("utf-8")
    parsed = json.loads(raw_resp) if raw_resp else None
    return status_code, parsed, response_headers


class FakeInsertResult:
    def __init__(self, inserted_id):
        self.inserted_id = inserted_id


class FakeUpdateResult:
    def __init__(self, modified_count):
        self.modified_count = modified_count


class FakeDatabase:
    def __init__(self, users=None, companies=None, auth_tokens=None):
        self._users = list(users or [])
        self._companies = list(companies or [])
        self._auth_tokens = list(auth_tokens or [])

        class UsersCollection:
            def __init__(self, parent):
                self._parent = parent

            async def find_one(self, query):
                for doc in self._parent._users:
                    if all(doc.get(k) == v for k, v in query.items()):
                        return doc
                return None

            async def insert_one(self, doc):
                doc = dict(doc)
                doc.setdefault("_id", ObjectId())
                self._parent._users.append(doc)
                return FakeInsertResult(doc["_id"])

            async def update_one(self, query, update):
                user = await self.find_one(query)
                if not user:
                    return FakeUpdateResult(0)
                for k, v in update.get("$set", {}).items():
                    user[k] = v
                for k, inc_val in update.get("$inc", {}).items():
                    user[k] = user.get(k, 0) + inc_val
                return FakeUpdateResult(1)

        class CompaniesCollection:
            def __init__(self, parent):
                self._parent = parent

            async def find_one(self, query):
                for doc in self._parent._companies:
                    if all(doc.get(k) == v for k, v in query.items()):
                        return doc
                return None

            async def insert_one(self, doc):
                doc = dict(doc)
                doc.setdefault("_id", ObjectId())
                self._parent._companies.append(doc)
                return FakeInsertResult(doc["_id"])

        class AuthTokensCollection:
            def __init__(self, parent):
                self._parent = parent

            async def find_one(self, query):
                for doc in self._parent._auth_tokens:
                    matched = True
                    for k, v in query.items():
                        if k == "expires_at" and isinstance(v, dict) and "$gt" in v:
                            if not (doc["expires_at"] > v["$gt"]):
                                matched = False
                                break
                        elif doc.get(k) != v:
                            matched = False
                            break
                    if matched:
                        return doc
                return None

            async def insert_one(self, doc):
                doc = dict(doc)
                doc.setdefault("_id", ObjectId())
                self._parent._auth_tokens.append(doc)
                return FakeInsertResult(doc["_id"])

            async def update_one(self, query, update):
                doc = await self.find_one(query)
                if not doc:
                    return FakeUpdateResult(0)
                for k, v in update.get("$set", {}).items():
                    doc[k] = v
                return FakeUpdateResult(1)

            async def delete_many(self, query):
                self._parent._auth_tokens = [
                    d
                    for d in self._parent._auth_tokens
                    if not all(d.get(k) == v for k, v in query.items())
                ]

        self.users = UsersCollection(self)
        self.companies = CompaniesCollection(self)
        self.auth_tokens = AuthTokensCollection(self)

    def __getitem__(self, name):
        return getattr(self, name)


class TestAuthFlowsAndErrors(unittest.TestCase):
    def setUp(self):
        self.password = "User@12345"
        pw_hash = hash_password(self.password)
        self.company_id = ObjectId()
        self.inactive_company_id = ObjectId()

        self.super_admin = {
            "_id": ObjectId(),
            "full_name": "Admin",
            "email": "admin@example.com",
            "password_hash": pw_hash,
            "role": "super_admin",
            "tenant_id": None,
            "is_verified": True,
            "is_active": True,
            "token_version": 0,
        }
        self.company_admin = {
            "_id": ObjectId(),
            "full_name": "Company Admin",
            "email": "company@example.com",
            "password_hash": pw_hash,
            "role": "company_admin",
            "tenant_id": self.company_id,
            "is_verified": True,
            "is_active": True,
            "token_version": 0,
        }
        self.normal_user = {
            "_id": ObjectId(),
            "full_name": "Normal User",
            "email": "user@example.com",
            "password_hash": pw_hash,
            "role": "user",
            "tenant_id": self.company_id,
            "is_verified": True,
            "is_active": True,
            "token_version": 0,
        }
        self.unverified_user = {
            "_id": ObjectId(),
            "full_name": "Unverified",
            "email": "unverified@example.com",
            "password_hash": pw_hash,
            "role": "user",
            "tenant_id": self.company_id,
            "is_verified": False,
            "is_active": True,
            "token_version": 0,
        }
        self.blocked_user = {
            "_id": ObjectId(),
            "full_name": "Blocked",
            "email": "blocked@example.com",
            "password_hash": pw_hash,
            "role": "user",
            "tenant_id": self.company_id,
            "is_verified": True,
            "is_active": False,
            "is_blocked": True,
            "token_version": 0,
        }
        self.missing_tenant_admin = {
            "_id": ObjectId(),
            "full_name": "No Tenant Admin",
            "email": "notenant@example.com",
            "password_hash": pw_hash,
            "role": "company_admin",
            "tenant_id": None,
            "is_verified": True,
            "is_active": True,
            "token_version": 0,
        }
        self.inactive_company_admin = {
            "_id": ObjectId(),
            "full_name": "Inactive Co Admin",
            "email": "inactiveco@example.com",
            "password_hash": pw_hash,
            "role": "company_admin",
            "tenant_id": self.inactive_company_id,
            "is_verified": True,
            "is_active": True,
            "token_version": 0,
        }
        self.bad_role_user = {
            "_id": ObjectId(),
            "full_name": "Bad Role",
            "email": "badrole@example.com",
            "password_hash": pw_hash,
            "role": "guest",
            "tenant_id": None,
            "is_verified": True,
            "is_active": True,
            "token_version": 0,
        }

        self.fake_db = FakeDatabase(
            users=[
                self.super_admin,
                self.company_admin,
                self.normal_user,
                self.unverified_user,
                self.blocked_user,
                self.missing_tenant_admin,
                self.inactive_company_admin,
                self.bad_role_user,
            ],
            companies=[
                {"_id": self.company_id, "name": "Acme", "is_active": True},
                {"_id": self.inactive_company_id, "name": "OldCo", "is_active": False},
            ],
        )

    def test_super_admin_login(self):
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
        ):
            status, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "admin@example.com", "password": self.password},
            )
            self.assertEqual(status, 200)
            self.assertTrue(body["success"])
            data = body["data"]
            self.assertEqual(data["token_type"], "bearer")
            self.assertEqual(data["redirect_to"], "/super-admin/dashboard")
            self.assertEqual(data["user"]["role"], "super_admin")
            self.assertIsNone(data["user"]["tenant_id"])

            # Verify role string normalization (e.g. 'super admin' in MongoDB)
            self.super_admin["role"] = "super admin"
            st_norm, body_norm, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "admin@example.com", "password": self.password},
            )
            self.assertEqual(st_norm, 200)
            self.assertEqual(body_norm["data"]["user"]["role"], "super_admin")
            self.assertEqual(body_norm["data"]["redirect_to"], "/super-admin/dashboard")

    def test_company_admin_login(self):
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
        ):
            status, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "company@example.com", "password": self.password},
            )
            self.assertEqual(status, 200)
            data = body["data"]
            self.assertEqual(data["redirect_to"], "/company-admin/dashboard")
            self.assertEqual(data["user"]["role"], "company_admin")
            self.assertEqual(data["user"]["tenant_id"], str(self.company_id))

    def test_normal_user_login_ignores_spoofed_role_and_tenant(self):
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
        ):
            status, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {
                    "email": "user@example.com",
                    "password": self.password,
                    "role": "super_admin",
                    "tenant_id": "spoofed_tenant",
                },
            )
            self.assertEqual(status, 200)
            data = body["data"]
            self.assertEqual(data["redirect_to"], "/chatbot")
            self.assertEqual(data["user"]["role"], "user")
            self.assertEqual(data["user"]["tenant_id"], str(self.company_id))

    def test_password_flexibility_no_truncation_and_whitespace_rejection(self):
        long_password = "A" * 75 + "End1"
        long_password_diff_tail = "A" * 75 + "End2"
        valid_passwords = [
            "Shivkant123",
            "MyPassword@2026",
            "123456789012",
            "Abc@12345",
            "simple",
            long_password,
        ]
        captured_otps = []

        async def fake_send_otp(email, otp):
            captured_otps.append((email, otp))

        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
            patch("app.services.auth_service.send_verification_otp_email", side_effect=fake_send_otp),
        ):
            # Whitespace-only password must be rejected
            st_ws, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/register",
                {
                    "full_name": "Blank Pass",
                    "email": "blank@example.com",
                    "password": "     ",
                },
            )
            self.assertEqual(st_ws, 422)

            for idx, pw in enumerate(valid_passwords):
                email = f"pwtest{idx}@example.com"
                st_reg, body_reg, _ = asgi_request(
                    "POST",
                    "/api/v1/auth/register",
                    {
                        "full_name": f"User {idx}",
                        "email": email,
                        "password": pw,
                    },
                )
                self.assertEqual(st_reg, 200, f"Registration failed for {pw}: {body_reg}")

                stored_user = self.fake_db._users[-1]
                self.assertNotEqual(stored_user["password_hash"], pw)
                self.assertTrue(
                    stored_user["password_hash"].startswith("$2")
                    or stored_user["password_hash"].startswith("sha256:$2")
                )

                # User can log in immediately after registration
                st_ok, body_ok, _ = asgi_request(
                    "POST",
                    "/api/v1/auth/login",
                    {"email": email, "password": pw},
                )
                self.assertEqual(st_ok, 200)
                self.assertTrue(body_ok["data"]["access_token"])

                # Partial prefix must fail
                st_partial, _, _ = asgi_request(
                    "POST",
                    "/api/v1/auth/login",
                    {"email": email, "password": pw[:-1]},
                )
                self.assertEqual(st_partial, 401)

            # Verify >72 byte passwords do not silently truncate
            st_trunc, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": f"pwtest{len(valid_passwords) - 1}@example.com", "password": long_password_diff_tail},
            )
            self.assertEqual(st_trunc, 401)

    def test_login_error_cases(self):
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
        ):
            st, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "missing@example.com", "password": self.password},
            )
            self.assertEqual(st, 401)
            self.assertEqual(body["message"], "Invalid email or password.")

            st, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "user@example.com", "password": "WrongPassword!1"},
            )
            self.assertEqual(st, 401)

            st, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "blocked@example.com", "password": self.password},
            )
            self.assertEqual(st, 403)
            self.assertIn("inactive", body["message"].lower())

            st, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "notenant@example.com", "password": self.password},
            )
            self.assertEqual(st, 403)
            self.assertIn("tenant", body["message"].lower())

            st, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "inactiveco@example.com", "password": self.password},
            )
            self.assertEqual(st, 403)
            self.assertIn("company", body["message"].lower())

            st, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "badrole@example.com", "password": self.password},
            )
            self.assertEqual(st, 403)
            self.assertEqual(body["message"], "Unauthorized role.")

    def test_invalid_expired_and_wrong_type_jwt(self):
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
        ):
            st, body, _ = asgi_request(
                "GET",
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer not.a.valid.jwt"},
            )
            self.assertEqual(st, 401)
            self.assertEqual(body["message"], "Invalid JWT token.")

            expired_token = jwt.encode(
                {
                    "token_type": "access",
                    "sub": str(self.normal_user["_id"]),
                    "iat": datetime.now(timezone.utc) - timedelta(minutes=10),
                    "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
                },
                settings.JWT_SECRET_KEY,
                algorithm=settings.JWT_ALGORITHM,
            )
            st, body, _ = asgi_request(
                "GET",
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {expired_token}"},
            )
            self.assertEqual(st, 401)
            self.assertEqual(body["message"], "JWT token has expired.")

            wrong_type_token = jwt.encode(
                {
                    "token_type": "refresh",
                    "sub": str(self.normal_user["_id"]),
                    "iat": datetime.now(timezone.utc),
                    "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
                },
                settings.JWT_SECRET_KEY,
                algorithm=settings.JWT_ALGORITHM,
            )
            st_wrong, body_wrong, _ = asgi_request(
                "GET",
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {wrong_type_token}"},
            )
            self.assertEqual(st_wrong, 401)
            self.assertEqual(body_wrong["message"], "Invalid JWT token.")

    def test_registration_duplicate_otp_expiry_attempts_and_privilege_escalation(self):
        captured_otps = []

        async def fake_send_otp(email, otp):
            captured_otps.append((email, otp))

        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
            patch("app.services.auth_service.send_verification_otp_email", side_effect=fake_send_otp),
        ):
            # Normal registration succeeds without confirm_password and ignores client-sent privileged role/tenant
            st, body, _ = asgi_request(
                "POST",
                "/api/v1/auth/register",
                {
                    "full_name": "Shivkant",
                    "email": "Shivkant@example.com",
                    "password": "Shivkant123",
                    "role": "super_admin",
                    "tenant_id": str(self.company_id),
                },
            )
            self.assertEqual(st, 200)
            self.assertTrue(body["success"])
            self.assertFalse(body["data"]["is_verified"])
            self.assertEqual(body["data"]["user"]["email"], "shivkant@example.com")
            self.assertEqual(body["data"]["user"]["role"], "user")
            self.assertIsNone(body["data"]["user"]["tenant_id"])
            self.assertNotIn("access_token", body["data"])
            self.assertNotIn("password_hash", body["data"]["user"])

            # Confirm old /verify-email and /resend-otp routes are removed
            st_old_ver, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/verify-email",
                {"email": "shivkant@example.com"},
            )
            self.assertEqual(st_old_ver, 404)
            st_old_res, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/resend-otp",
                {"email": "shivkant@example.com"},
            )
            self.assertEqual(st_old_res, 404)

            # Duplicate email registration must fail (409)
            st_dup, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/register",
                {
                    "full_name": "Shivkant",
                    "email": "shivkant@example.com",
                    "password": "Shivkant123",
                },
            )
            self.assertEqual(st_dup, 409)

            # User can immediately log in after registration with email & password and receive JWT
            st_imm_login, body_imm_login, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "shivkant@example.com", "password": "Shivkant123"},
            )
            self.assertEqual(st_imm_login, 200)
            self.assertTrue(body_imm_login["data"]["access_token"])
            self.assertEqual(body_imm_login["data"]["user"]["role"], "user")
            self.assertEqual(body_imm_login["data"]["redirect_to"], "/chatbot")

            # Step 1: Send verification OTP using email only
            st_send, body_send, _ = asgi_request(
                "POST",
                "/api/v1/auth/email-verification/send-otp",
                {"email": "shivkant@example.com"},
            )
            self.assertEqual(st_send, 200)
            self.assertTrue(body_send["success"])
            otp = captured_otps[0][1]
            self.assertRegex(otp, r"^\d{6}$")
            stored_token = self.fake_db._auth_tokens[-1]
            self.assertNotEqual(stored_token["token_hash"], otp)

            # Resend within cooldown rejected with 429
            st_cd, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/email-verification/send-otp",
                {"email": "shivkant@example.com"},
            )
            self.assertEqual(st_cd, 429)

            # Step 2: Incorrect OTP rejected
            st_bad, body_bad, _ = asgi_request(
                "POST",
                "/api/v1/auth/email-verification/confirm",
                {
                    "email": "shivkant@example.com",
                    "otp": "000000" if otp != "000000" else "111111",
                },
            )
            self.assertEqual(st_bad, 400)
            self.assertIn("attempt", body_bad["message"].lower())

            # Expired OTP rejected
            stored_token["expires_at"] = datetime.now(timezone.utc) - timedelta(minutes=1)
            st_exp, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/email-verification/confirm",
                {"email": "shivkant@example.com", "otp": otp},
            )
            self.assertEqual(st_exp, 400)

            # Restore expiry and confirm with valid OTP
            stored_token["expires_at"] = datetime.now(timezone.utc) + timedelta(minutes=15)
            st_ok, body_ok, _ = asgi_request(
                "POST",
                "/api/v1/auth/email-verification/confirm",
                {"email": "shivkant@example.com", "otp": otp},
            )
            self.assertEqual(st_ok, 200)
            self.assertTrue(body_ok["data"]["is_verified"])

            # Reusing verified OTP rejected
            st_reuse, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/email-verification/confirm",
                {"email": "shivkant@example.com", "otp": otp},
            )
            self.assertEqual(st_reuse, 400)

            # Already verified user cannot request another verification OTP
            st_already, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/email-verification/send-otp",
                {"email": "shivkant@example.com"},
            )
            self.assertEqual(st_already, 400)

            # Verified user can now log in
            st_login, body_login, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "shivkant@example.com", "password": "Shivkant123"},
            )
            self.assertEqual(st_login, 200)
            self.assertEqual(body_login["data"]["user"]["role"], "user")
            self.assertEqual(body_login["data"]["redirect_to"], "/chatbot")

            # Normal user cannot register a Company Admin
            user_headers = {"Authorization": f"Bearer {body_login['data']['access_token']}"}
            st_priv_deny, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/register/company-admin",
                {
                    "full_name": "Evil Admin",
                    "email": "evilca@example.com",
                    "password": "Password1",
                    "tenant_id": str(self.company_id),
                },
                headers=user_headers,
            )
            self.assertEqual(st_priv_deny, 403)

            # Super Admin can register a Company Admin for an existing active company
            _, body_sa, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "admin@example.com", "password": self.password},
            )
            sa_headers = {"Authorization": f"Bearer {body_sa['data']['access_token']}"}
            st_ca_reg, body_ca_reg, _ = asgi_request(
                "POST",
                "/api/v1/auth/register/company-admin",
                {
                    "full_name": "Authorized CA",
                    "email": "newca@example.com",
                    "password": "Password1",
                    "tenant_id": str(self.company_id),
                },
                headers=sa_headers,
            )
            self.assertEqual(st_ca_reg, 200)
            self.assertEqual(body_ca_reg["data"]["user"]["role"], "company_admin")
            self.assertEqual(body_ca_reg["data"]["user"]["tenant_id"], str(self.company_id))

    def test_forgot_password_otp_reset_invalidates_prior_sessions(self):
        captured_otps = []

        async def fake_send_verify(email, otp):
            captured_otps.append(otp)

        async def fake_send_reset(email, otp):
            captured_otps.append(otp)

        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
            patch("app.services.auth_service.send_verification_otp_email", side_effect=fake_send_verify),
            patch("app.services.auth_service.send_password_reset_otp_email", side_effect=fake_send_reset),
        ):
            asgi_request(
                "POST",
                "/api/v1/auth/register",
                {
                    "full_name": "Reset Flow User",
                    "email": "resetuser@example.com",
                    "password": "OldPassword@1",
                },
            )

            _, body_old_tok, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "resetuser@example.com", "password": "OldPassword@1"},
            )
            old_headers = {"Authorization": f"Bearer {body_old_tok['data']['access_token']}"}

            st_fp, body_fp, _ = asgi_request(
                "POST",
                "/api/v1/auth/forgot-password",
                {"email": "resetuser@example.com"},
            )
            self.assertEqual(st_fp, 200)
            self.assertTrue(body_fp["success"])
            reset_otp = captured_otps[0]

            st_reset, _, _ = asgi_request(
                "POST",
                "/api/v1/auth/reset-password",
                {
                    "email": "resetuser@example.com",
                    "otp": reset_otp,
                    "new_password": "Shivkant123",
                    "confirm_password": "Shivkant123",
                },
            )
            self.assertEqual(st_reset, 200)

            # Old JWT issued before password reset must be revoked
            st_revoked, _, _ = asgi_request("GET", "/api/v1/auth/me", headers=old_headers)
            self.assertEqual(st_revoked, 401)

            # Login with new password works
            st_new_login, body_new_login, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                {"email": "resetuser@example.com", "password": "Shivkant123"},
            )
            self.assertEqual(st_new_login, 200)
            new_headers = {"Authorization": f"Bearer {body_new_login['data']['access_token']}"}
            self.assertEqual(asgi_request("GET", "/api/v1/auth/me", headers=new_headers)[0], 200)


if __name__ == "__main__":
    unittest.main()
