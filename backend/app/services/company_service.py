from fastapi import HTTPException


class CompanyService:

    def __init__(self, repository):
        self.repository = repository

    async def create_company(self, company_data: dict):

        email = company_data["company_email"].lower()

        existing = await self.repository.get_by_email(email)

        if existing:
            raise HTTPException(
                status_code=409,
                detail="Company email already exists"
            )

        company_data["company_email"] = email

        return await self.repository.create_company(company_data)