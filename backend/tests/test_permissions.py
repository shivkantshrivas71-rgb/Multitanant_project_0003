import unittest
from unittest.mock import patch

from bson import ObjectId

from app.core.jwt import create_access_token
from app.core.security import hash_password
from tests.test_auth import FakeDatabase, asgi_request


class TestRolePermissionsAndTenantIsolation(unittest.TestCase):
    def setUp(self):
        self.password = "User@12345"
        pw_hash = hash_password(self.password)
        self.company_a_id = ObjectId()
        self.company_b_id = ObjectId()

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
        self.company_admin_a = {
            "_id": ObjectId(),
            "full_name": "Company A Admin",
            "email": "companya@example.com",
            "password_hash": pw_hash,
            "role": "company_admin",
            "tenant_id": self.company_a_id,
            "is_verified": True,
            "is_active": True,
            "token_version": 0,
        }
        self.normal_user_a = {
            "_id": ObjectId(),
            "full_name": "Normal User A",
            "email": "usera@example.com",
            "password_hash": pw_hash,
            "role": "user",
            "tenant_id": self.company_a_id,
            "is_verified": True,
            "is_active": True,
            "token_version": 0,
        }

        self.fake_db = FakeDatabase(
            users=[self.super_admin, self.company_admin_a, self.normal_user_a],
            companies=[
                {"_id": self.company_a_id, "name": "Company A", "is_active": True},
                {"_id": self.company_b_id, "name": "Company B", "is_active": True},
            ],
        )

    def _login_headers(self, email):
        st, body, _ = asgi_request(
            "POST",
            "/api/v1/auth/login",
            {"email": email, "password": self.password},
        )
        self.assertEqual(st, 200)
        return {"Authorization": f"Bearer {body['data']['access_token']}"}

    def test_super_admin_access_matrix(self):
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
        ):
            headers = self._login_headers("admin@example.com")
            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/super-admin", headers=headers)[0], 200)
            self.assertEqual(
                asgi_request("GET", f"/api/v1/dashboard/companies/{self.company_a_id}", headers=headers)[0],
                200,
            )
            self.assertEqual(
                asgi_request("GET", f"/api/v1/dashboard/companies/{self.company_b_id}", headers=headers)[0],
                200,
            )
            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/company-admin", headers=headers)[0], 403)
            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/user", headers=headers)[0], 403)

    def _attach_query_helpers(self):
        class AsyncCursor:
            def __init__(self, docs):
                self._docs = list(docs)
                self._index = 0

            def sort(self, field, direction):
                self._docs.sort(key=lambda d: str(d.get(field, "")), reverse=(direction < 0))
                return self

            def limit(self, n):
                self._docs = self._docs[:n]
                return self

            def __aiter__(self):
                self._index = 0
                return self

            async def __anext__(self):
                if self._index >= len(self._docs):
                    raise StopAsyncIteration
                item = self._docs[self._index]
                self._index += 1
                return item

            async def to_list(self, length=None):
                return self._docs[:length] if length else self._docs

        class EmptyCollection:
            def __init__(self, docs=None):
                self._docs = list(docs) if docs is not None else []

            def _matches(self, doc, query):
                for k, v in (query or {}).items():
                    if k == "$or" and isinstance(v, list):
                        if not any(self._matches(doc, sub) for sub in v):
                            return False
                    elif isinstance(v, dict):
                        if "$in" in v:
                            doc_val = doc.get(k)
                            if isinstance(doc_val, list):
                                if not any(item in v["$in"] for item in doc_val):
                                    return False
                            elif doc_val not in v["$in"]:
                                return False
                        if "$gt" in v and not (doc.get(k) is not None and doc.get(k) > v["$gt"]):
                            return False
                        if "$gte" in v and not (doc.get(k) is not None and doc.get(k) >= v["$gte"]):
                            return False
                        if "$lte" in v and not (doc.get(k) is not None and doc.get(k) <= v["$lte"]):
                            return False
                    elif doc.get(k) != v:
                        return False
                return True

            async def create_index(self, *args, **kwargs):
                return "idx"

            async def count_documents(self, query):
                return sum(1 for doc in self._docs if self._matches(doc, query))

            def find(self, query=None, projection=None):
                return AsyncCursor([d for d in self._docs if self._matches(d, query)])

            async def find_one(self, query):
                for doc in self._docs:
                    if self._matches(doc, query):
                        return doc
                return None

            async def insert_one(self, doc):
                from tests.test_auth import FakeInsertResult
                copy_doc = dict(doc)
                copy_doc.setdefault("_id", ObjectId())
                self._docs.append(copy_doc)
                return FakeInsertResult(copy_doc["_id"])

            async def insert_many(self, docs):
                for d in docs:
                    await self.insert_one(d)

            async def update_one(self, query, update, upsert=False):
                from tests.test_auth import FakeUpdateResult
                doc = await self.find_one(query)
                if not doc:
                    if not upsert:
                        return FakeUpdateResult(0)
                    new_doc = dict(query)
                    for k, v in update.get("$setOnInsert", {}).items():
                        new_doc[k] = v
                    for k, v in update.get("$set", {}).items():
                        new_doc[k] = v
                    await self.insert_one(new_doc)
                    return FakeUpdateResult(1)
                for k, v in update.get("$set", {}).items():
                    doc[k] = v
                for k in update.get("$unset", {}):
                    doc.pop(k, None)
                return FakeUpdateResult(1)

            async def delete_one(self, query):
                class DelRes:
                    def __init__(self, count):
                        self.deleted_count = count
                for idx, doc in enumerate(self._docs):
                    if self._matches(doc, query):
                        self._docs.pop(idx)
                        return DelRes(1)
                return DelRes(0)

            async def delete_many(self, query):
                class DelRes:
                    def __init__(self, count):
                        self.deleted_count = count
                before = len(self._docs)
                self._docs = [d for d in self._docs if not self._matches(d, query)]
                return DelRes(before - len(self._docs))

            async def update_many(self, query, update):
                from tests.test_auth import FakeUpdateResult
                count = 0
                for doc in self._docs:
                    if self._matches(doc, query):
                        for k, v in update.get("$set", {}).items():
                            doc[k] = v
                        count += 1
                return FakeUpdateResult(count)

            async def find_one_and_update(self, query, update, return_document=None):
                doc = await self.find_one(query)
                if not doc:
                    return None
                for k, v in update.get("$set", {}).items():
                    doc[k] = v
                return doc

        self.fake_db.conversations = EmptyCollection()
        self.fake_db.messages = EmptyCollection()
        self.fake_db.usage = EmptyCollection()
        self.fake_db.audit_logs = EmptyCollection()
        self.fake_db.chatbot_settings = EmptyCollection()
        self.fake_db.invitations = EmptyCollection()
        self.fake_db.company_admin_invitations = EmptyCollection()
        self.fake_db.knowledge_documents = EmptyCollection()
        self.fake_db.knowledge_chunks = EmptyCollection()
        self.fake_db.company_business_profiles = EmptyCollection()
        self.fake_db.company_monthly_records = EmptyCollection()

        async def users_count(query):
            if not query:
                return len(self.fake_db._users)
            matched = []
            for u in self.fake_db._users:
                ok = True
                for k, v in query.items():
                    if isinstance(v, dict) and "$in" in v:
                        if u.get(k) not in v["$in"]:
                            ok = False
                            break
                    elif u.get(k) != v:
                        ok = False
                        break
                if ok:
                    matched.append(u)
            return len(matched)

        async def companies_count(query):
            return len(self.fake_db._companies)

        def users_find(query=None, projection=None):
            if not query:
                return AsyncCursor(self.fake_db._users)
            matched = []
            for u in self.fake_db._users:
                ok = True
                for k, v in query.items():
                    if isinstance(v, dict) and "$in" in v:
                        if u.get(k) not in v["$in"]:
                            ok = False
                            break
                    elif u.get(k) != v:
                        ok = False
                        break
                if ok:
                    matched.append(u)
            return AsyncCursor(matched)

        self.fake_db.users.count_documents = users_count
        self.fake_db.users.find = users_find
        self.fake_db.companies.count_documents = companies_count
        self.fake_db.companies.find = lambda query=None, projection=None: AsyncCursor(self.fake_db._companies)

    def test_super_admin_dashboard_stats_activity_usage_and_companies(self):
        self._attach_query_helpers()

        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
            patch("app.api.v1.dashboard.database", self.fake_db),
            patch("app.api.v1.companies.database", self.fake_db),
        ):
            sa_headers = self._login_headers("admin@example.com")
            ca_headers = self._login_headers("companya@example.com")
            u_headers = self._login_headers("usera@example.com")

            st_stats, body_stats, _ = asgi_request("GET", "/api/v1/dashboard/stats", headers=sa_headers)
            self.assertEqual(st_stats, 200)
            self.assertEqual(body_stats["data"]["total_companies"], 2)
            self.assertEqual(body_stats["data"]["total_users"], 3)
            self.assertEqual(body_stats["data"]["total_admins"], 2)

            st_act, body_act, _ = asgi_request("GET", "/api/v1/dashboard/activity", headers=sa_headers)
            self.assertEqual(st_act, 200)
            self.assertGreaterEqual(len(body_act["data"]["activities"]), 1)

            st_use, body_use, _ = asgi_request("GET", "/api/v1/dashboard/usage", headers=sa_headers)
            self.assertEqual(st_use, 200)
            self.assertIn("usage", body_use["data"])

            st_co, body_co, _ = asgi_request("GET", "/api/v1/companies", headers=sa_headers)
            self.assertEqual(st_co, 200)
            self.assertEqual(len(body_co["data"]["companies"]), 2)

            # Non-super-admin roles must receive 403 on all endpoints
            for hdrs in (ca_headers, u_headers):
                self.assertEqual(asgi_request("GET", "/api/v1/dashboard/stats", headers=hdrs)[0], 403)
                self.assertEqual(asgi_request("GET", "/api/v1/dashboard/activity", headers=hdrs)[0], 403)
                self.assertEqual(asgi_request("GET", "/api/v1/dashboard/usage", headers=hdrs)[0], 403)
                self.assertEqual(asgi_request("GET", "/api/v1/companies", headers=hdrs)[0], 403)
                self.assertEqual(
                    asgi_request(
                        "POST",
                        "/api/v1/companies",
                        json_body={"company_name": "Unauthorized Co", "tenant_id": "unauth_co"},
                        headers=hdrs,
                    )[0],
                    403,
                )

    def test_super_admin_create_company_and_list(self):
        self._attach_query_helpers()
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
            patch("app.api.v1.companies.database", self.fake_db),
        ):
            sa_headers = self._login_headers("admin@example.com")

            st_create, body_create, _ = asgi_request(
                "POST",
                "/api/v1/companies",
                json_body={
                    "company_name": "Acme Tech",
                    "tenant_id": "acme_tech",
                    "status": "active",
                },
                headers=sa_headers,
            )
            self.assertEqual(st_create, 201)
            self.assertEqual(body_create["company"]["company_name"], "Acme Tech")
            self.assertEqual(body_create["company"]["tenant_id"], "acme_tech")

            # Duplicate tenant_id returns 409 Conflict
            st_dup, _, _ = asgi_request(
                "POST",
                "/api/v1/companies",
                json_body={
                    "company_name": "Acme Duplicate",
                    "tenant_id": "acme_tech",
                },
                headers=sa_headers,
            )
            self.assertEqual(st_dup, 409)

            st_list, body_list, _ = asgi_request("GET", "/api/v1/companies", headers=sa_headers)
            self.assertEqual(st_list, 200)
            tenants = [item["tenant_id"] for item in body_list["data"]["companies"]]
            self.assertIn("acme_tech", tenants)

    def test_company_admin_tenant_isolation_and_rbac(self):
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
        ):
            headers = self._login_headers("companya@example.com")
            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/company-admin", headers=headers)[0], 200)
            self.assertEqual(
                asgi_request("GET", f"/api/v1/dashboard/companies/{self.company_a_id}", headers=headers)[0],
                200,
            )
            st_other, body_other, _ = asgi_request(
                "GET",
                f"/api/v1/dashboard/companies/{self.company_b_id}",
                headers=headers,
            )
            self.assertEqual(st_other, 403)
            self.assertFalse(body_other["success"])
            self.assertIn("another company", body_other["message"].lower())

            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/super-admin", headers=headers)[0], 403)
            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/user", headers=headers)[0], 403)

    def test_normal_user_access_matrix_and_db_role_authority(self):
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
        ):
            headers = self._login_headers("usera@example.com")
            self.assertEqual(asgi_request("GET", "/api/v1/auth/me", headers=headers)[0], 200)
            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/user", headers=headers)[0], 200)
            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/chatbot", headers=headers)[0], 200)
            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/super-admin", headers=headers)[0], 403)
            self.assertEqual(asgi_request("GET", "/api/v1/dashboard/company-admin", headers=headers)[0], 403)
            self.assertEqual(
                asgi_request("GET", f"/api/v1/dashboard/companies/{self.company_a_id}", headers=headers)[0],
                403,
            )

            # Even if a token carries a forged role claim, DB role remains authoritative.
            forged_role_token = create_access_token(
                user_id=str(self.normal_user_a["_id"]),
                role="super_admin",
                tenant_id=None,
                token_version=0,
            )
            st_forged, _, _ = asgi_request(
                "GET",
                "/api/v1/dashboard/super-admin",
                headers={"Authorization": f"Bearer {forged_role_token}"},
            )
            self.assertEqual(st_forged, 403)

    def test_company_admin_invitation_accept_login_and_dashboard(self):
        from urllib.parse import parse_qs, urlparse
        from unittest.mock import AsyncMock

        self._attach_query_helpers()
        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
            patch("app.api.v1.companies.database", self.fake_db),
            patch("app.services.company_admin_service.database", self.fake_db),
            patch("app.services.invitation_service.database", self.fake_db),
            patch("app.services.company_admin_service.send_email", new=AsyncMock()),
        ):
            sa_headers = self._login_headers("admin@example.com")

            # 1. Create a new company with slug tenant_id ("hitachi_1233")
            st_co, body_co, _ = asgi_request(
                "POST",
                "/api/v1/companies",
                json_body={
                    "company_name": "HITACHI Test",
                    "tenant_id": "hitachi_1233",
                    "status": "active",
                },
                headers=sa_headers,
            )
            self.assertEqual(st_co, 201)
            created_co_id = body_co["company"]["id"]

            # 2. Invite Company Admin using slug tenant_id ("hitachi_1233")
            st_inv, body_inv, _ = asgi_request(
                "POST",
                "/api/v1/super-admin/invitations",
                json_body={
                    "email": "newadmin@hitachi.com",
                    "tenant_id": "hitachi_1233",
                    "full_name": "Hitachi Admin",
                    "message": "Please accept",
                },
                headers=sa_headers,
            )
            self.assertEqual(st_inv, 201)
            invite_link = body_inv["data"]["invite_link"]
            self.assertIn("/accept-invitation?", invite_link)
            parsed = urlparse(invite_link)
            token = parse_qs(parsed.query)["token"][0]

            # 3. Verify invitation publicly
            st_ver, body_ver, _ = asgi_request("GET", f"/api/v1/invitations/verify?token={token}")
            self.assertEqual(st_ver, 200)
            self.assertEqual(body_ver["data"]["email"], "newadmin@hitachi.com")
            self.assertEqual(body_ver["data"]["role"], "company_admin")
            self.assertEqual(body_ver["data"]["company_name"], "HITACHI Test")

            # 4. Accept invitation and set password
            st_acc, body_acc, _ = asgi_request(
                "POST",
                "/api/v1/invitations/accept",
                json_body={
                    "token": token,
                    "full_name": "Hitachi Admin",
                    "password": "AdminPassword123",
                },
            )
            self.assertEqual(st_acc, 201)
            self.assertEqual(body_acc["data"]["user"]["role"], "company_admin")
            self.assertEqual(body_acc["data"]["user"]["tenant_id"], created_co_id)
            self.assertEqual(body_acc["data"]["redirect_to"], "/company-admin/dashboard")

            # 5. Login and confirm role = company_admin and redirect = /company-admin/dashboard
            st_log, body_log, _ = asgi_request(
                "POST",
                "/api/v1/auth/login",
                json_body={"email": "newadmin@hitachi.com", "password": "AdminPassword123"},
            )
            self.assertEqual(st_log, 200)
            self.assertEqual(body_log["data"]["user"]["role"], "company_admin")
            self.assertEqual(body_log["data"]["user"]["tenant_id"], created_co_id)
            self.assertEqual(body_log["data"]["redirect_to"], "/company-admin/dashboard")

            ca_headers = {"Authorization": f"Bearer {body_log['data']['access_token']}"}

            # 6. Company Admin dashboard stats + tenant-scoped user creation work
            st_stats, body_stats, _ = asgi_request("GET", "/api/v1/company-admin/dashboard/stats", headers=ca_headers)
            self.assertEqual(st_stats, 200)
            self.assertEqual(body_stats["data"]["company_name"], "HITACHI Test")
            self.assertEqual(body_stats["data"]["total_users"], 1)

            st_cu, body_cu, _ = asgi_request(
                "POST",
                "/api/v1/company-admin/users",
                json_body={
                    "full_name": "Employee One",
                    "email": "emp1@hitachi.com",
                    "password": "UserPass123",
                },
                headers=ca_headers,
            )
            self.assertEqual(st_cu, 201)
            self.assertEqual(body_cu["data"]["user"]["role"], "user")
            self.assertEqual(body_cu["data"]["user"]["tenant_id"], created_co_id)

            st_ul, body_ul, _ = asgi_request("GET", "/api/v1/company-admin/users", headers=ca_headers)
            self.assertEqual(st_ul, 200)
            self.assertEqual(len(body_ul["data"]["users"]), 2)

            # Normal user cannot access Company Admin endpoints
            u_headers = self._login_headers("usera@example.com")
            self.assertEqual(asgi_request("GET", "/api/v1/company-admin/dashboard/stats", headers=u_headers)[0], 403)
            self.assertEqual(asgi_request("GET", "/api/v1/company-admin/users", headers=u_headers)[0], 403)

    def test_company_overview_plan_and_business_rag_flow(self):
        from unittest.mock import AsyncMock

        self._attach_query_helpers()
        # Allow companies collection to support $or queries and update_one for plan/status routes
        orig_find_one = self.fake_db.companies.find_one

        async def companies_find_one(query):
            if "$or" in query:
                for cond in query["$or"]:
                    hit = await orig_find_one(cond)
                    if hit:
                        return hit
                return None
            return await orig_find_one(query)

        async def companies_update_one(query, update):
            from tests.test_auth import FakeUpdateResult
            doc = await companies_find_one(query)
            if not doc:
                return FakeUpdateResult(0)
            for k, v in update.get("$set", {}).items():
                doc[k] = v
            return FakeUpdateResult(1)

        self.fake_db.companies.find_one = companies_find_one
        self.fake_db.companies.update_one = companies_update_one

        with (
            patch("app.services.auth_service.database", self.fake_db),
            patch("app.dependencies.database", self.fake_db),
            patch("app.api.v1.companies.database", self.fake_db),
            patch("app.api.v1.knowledge.database", self.fake_db),
            patch("app.services.company_admin_service.database", self.fake_db),
            patch("app.services.ingestion_service.embed_texts", new=AsyncMock(return_value=[[0.1, 0.2]])),
            patch("app.services.rag_service.embed_texts", new=AsyncMock(return_value=[[0.1, 0.2]])),
            patch(
                "app.services.rag_service.generate_gemini_reply",
                new=AsyncMock(return_value={"text": "December 2026 ki sales 250000 aur profit 75000 raha.", "model": "gemini", "total_tokens": 10}),
            ),
        ):
            sa_headers = self._login_headers("admin@example.com")
            ca_headers = self._login_headers("companya@example.com")
            u_headers = self._login_headers("usera@example.com")

            # 1. Super Admin Company Overview lists companies with plan metadata
            st_list, body_list, _ = asgi_request("GET", "/api/v1/companies", headers=sa_headers)
            self.assertEqual(st_list, 200)
            self.assertGreaterEqual(len(body_list["data"]["companies"]), 2)
            self.assertIn("plan_name", body_list["data"]["companies"][0])
            self.assertIn("days_left", body_list["data"]["companies"][0])

            # 2. Extend plan + toggle status work without naive/aware errors
            st_plan, body_plan, _ = asgi_request(
                "PATCH",
                f"/api/v1/companies/{self.company_a_id}/plan",
                json_body={"plan_name": "Pro", "extra_days": 30},
                headers=sa_headers,
            )
            self.assertEqual(st_plan, 200)
            self.assertEqual(body_plan["data"]["plan_name"], "Pro")

            st_tog, body_tog, _ = asgi_request(
                "PATCH",
                f"/api/v1/companies/{self.company_b_id}/toggle-status",
                headers=sa_headers,
            )
            self.assertEqual(st_tog, 200)
            self.assertEqual(body_tog["data"]["status"], "suspended")

            # 3. Company Admin saves Business Profile & Monthly Sales/Profit-Loss -> syncs MongoDB RAG
            st_prof, _, _ = asgi_request(
                "PUT",
                "/api/v1/company-admin/business-data/profile",
                json_body={
                    "business_name": "Company A Enterprises",
                    "industry": "Electronics",
                    "products_services": "Smart TVs and AC",
                    "important_notes": "Warranty 2 years",
                },
                headers=ca_headers,
            )
            self.assertEqual(st_prof, 200)

            st_rec, body_rec, _ = asgi_request(
                "POST",
                "/api/v1/company-admin/business-data/records",
                json_body={
                    "month": "2026-12",
                    "sales": 250000,
                    "expenses": 175000,
                    "top_product": "Smart AC",
                    "important_notes": "Strong winter sales",
                },
                headers=ca_headers,
            )
            self.assertEqual(st_rec, 201)
            self.assertEqual(body_rec["data"]["record"]["profit_loss"], 75000.0)
            self.assertEqual(body_rec["data"]["record"]["outcome"], "Profit")

            st_bdata, body_bdata, _ = asgi_request("GET", "/api/v1/company-admin/business-data", headers=ca_headers)
            self.assertEqual(st_bdata, 200)
            self.assertEqual(body_bdata["data"]["summary"]["net_profit_loss"], 75000.0)
            self.assertEqual(body_bdata["data"]["summary"]["outcome"], "Profit")

            # 4. Knowledge document list shows synced RAG docs and user can ask via RAG
            st_docs, body_docs, _ = asgi_request("GET", "/api/v1/knowledge/documents", headers=ca_headers)
            self.assertEqual(st_docs, 200)
            self.assertGreaterEqual(len(body_docs), 2)

            st_ask, body_ask, _ = asgi_request(
                "POST",
                "/api/v1/knowledge/ask",
                json_body={"question": "December 2026 ki sales aur profit kitna tha?"},
                headers=u_headers,
            )
            self.assertEqual(st_ask, 200)
            self.assertIn("250000", body_ask["answer"])
            self.assertGreaterEqual(len(body_ask["sources"]), 1)


if __name__ == "__main__":
    unittest.main()
