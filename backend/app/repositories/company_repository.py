from uuid import uuid4


class CompanyRepository:

    def __init__(self, database):
        self.collection = database["companies"]

    async def get_by_email(self, email: str):
        return await self.collection.find_one({
            "company_email": email.lower()
        })

    async def create_company(self, company_data: dict):
        company_data["tenant_id"] = f"tenant_{uuid4().hex}"

        result = await self.collection.insert_one(company_data)

        company_data["_id"] = str(result.inserted_id)

        return company_data