from fastapi import FastAPI
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path

# Import routes
from routes import router as api_router, init_routes
from routes_production import router as production_router, init_production_routes
from routes_monitoring import router as monitoring_router, init_monitoring_routes
from routes_module_links import router as module_links_router, init_module_links_routes
from routes_analytics import router as analytics_router
from routes_demo_generator import router as demo_generator_router, init_demo_routes

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Initialize routes with database
init_routes(db)
init_production_routes(db)
init_monitoring_routes(db)
init_module_links_routes(db)
init_demo_routes(db)

# Create the main app
app = FastAPI(title="DMS Insight API", version="1.0.0", description="Electrical Asset Monitoring System API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Health check endpoint (no /api prefix)
@app.get("/health")
async def health_check():
    return {
        "status": "healthy", 
        "service": "DMS Insight Backend",
        "version": "1.0.0"
    }

# Root endpoint
@app.get("/")
async def root():
    return {
        "message": "DMS Insight API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

# Include all API routes with /api prefix
app.include_router(api_router)

# Include production testing module routes
app.include_router(production_router)

# Include online monitoring module routes
app.include_router(monitoring_router)

# Include cross-module linking routes
app.include_router(module_links_router)

# Include analytics engine routes
app.include_router(analytics_router)

# Include demo generator routes (admin only)
app.include_router(demo_generator_router)

# Create uploads directory and mount static files for logos
from fastapi.staticfiles import StaticFiles
upload_dir = Path("uploads")
upload_dir.mkdir(exist_ok=True)
# Mount at /api/uploads so it routes through Kubernetes ingress correctly
app.mount("/api/uploads", StaticFiles(directory="uploads"), name="uploads")

# Mount test definition images directory
test_def_images_dir = Path("/app/backend/uploads/test_definition_images")
test_def_images_dir.mkdir(parents=True, exist_ok=True)
app.mount("/api/uploads/test_definition_images", StaticFiles(directory=str(test_def_images_dir)), name="test_definition_images")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
