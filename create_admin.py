import asyncio
from sqlalchemy import select
from app.database.engine import AsyncSessionLocal
from app.auth.models import User, UserRole
from app.auth.security import hash_password

async def main():
    async with AsyncSessionLocal() as db:
        email = "admin@ai-interviewer.com"
        password = "adminpassword123"
        
        # Check if already exists
        result = await db.execute(select(User).where(User.email == email))
        existing_user = result.scalar_one_or_none()
        
        if existing_user:
            print(f"Admin already exists: {email}")
            return
            
        # Create admin
        admin_user = User(
            name="System Admin",
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
        )
        
        db.add(admin_user)
        await db.commit()
        
        print("=========================================")
        print("Admin user created successfully!")
        print(f"Email:    {email}")
        print(f"Password: {password}")
        print("=========================================")

if __name__ == "__main__":
    asyncio.run(main())
