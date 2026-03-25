"""
Seed sample Sales Orders for offline capability demo
"""
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from models import SalesOrder
import os

async def seed_sales_orders():
    # Connect to MongoDB
    mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
    db_name = os.environ.get('DB_NAME', 'test_database')
    client = AsyncIOMotorClient(mongo_url)
    db = client[db_name]
    
    # Sample sales orders
    sales_orders = [
        SalesOrder(
            so_number="SO-2024-001",
            customer_name="Power Grid Corporation",
            description="Transformer Testing - North Zone",
            project_name="Grid Expansion Project Phase 1"
        ),
        SalesOrder(
            so_number="SO-2024-002",
            customer_name="State Electricity Board",
            description="Annual Maintenance Testing",
            project_name="Routine Maintenance 2024"
        ),
        SalesOrder(
            so_number="SO-2024-003",
            customer_name="Industrial Solutions Ltd",
            description="New Installation Testing",
            project_name="Factory Setup - Unit 3"
        ),
        SalesOrder(
            so_number="SO-2024-004",
            customer_name="Metro Railway Authority",
            description="Switchgear Testing",
            project_name="Metro Line Extension"
        ),
        SalesOrder(
            so_number="SO-2024-005",
            customer_name="Renewable Energy Corp",
            description="Solar Plant Equipment Testing",
            project_name="100MW Solar Farm"
        ),
        SalesOrder(
            so_number="SO-2024-006",
            customer_name="City Water Supply",
            description="Pump Motor Testing",
            project_name="Water Treatment Plant Upgrade"
        ),
        SalesOrder(
            so_number="SO-2024-007",
            customer_name="Manufacturing Industries",
            description="Production Equipment Testing",
            project_name="Factory Automation"
        ),
        SalesOrder(
            so_number="SO-2024-008",
            customer_name="Hospital Infrastructure",
            description="Emergency Generator Testing",
            project_name="Hospital Expansion"
        ),
    ]
    
    # Clear existing
    await db.sales_orders.delete_many({})
    
    # Insert sample data
    for so in sales_orders:
        await db.sales_orders.insert_one(so.model_dump())
        print(f"✓ Created: {so.so_number} - {so.customer_name}")
    
    print(f"\n✅ Successfully seeded {len(sales_orders)} sales orders")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(seed_sales_orders())
