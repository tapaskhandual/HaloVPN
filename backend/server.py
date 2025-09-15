from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI(title="HaloVPN API", version="1.0.0")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# VPN Models
class VPNServer(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    country: str
    city: str
    flag: str
    signal: int
    premium: bool = False
    load: int = 0  # Server load percentage
    created_at: datetime = Field(default_factory=datetime.utcnow)

class VPNServerCreate(BaseModel):
    country: str
    city: str
    flag: str
    signal: int
    premium: bool = False
    load: int = 0

class ConnectionSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "anonymous"  # For now, using anonymous users
    server_id: str
    server_country: str
    server_city: str
    start_time: datetime = Field(default_factory=datetime.utcnow)
    end_time: Optional[datetime] = None
    duration_seconds: Optional[int] = None
    data_used_mb: int = 0
    is_active: bool = True

class ConnectionSessionCreate(BaseModel):
    server_id: str
    server_country: str
    server_city: str

class ConnectionSessionUpdate(BaseModel):
    data_used_mb: int
    end_time: Optional[datetime] = None
    duration_seconds: Optional[int] = None

class ConnectionStats(BaseModel):
    total_sessions: int
    total_duration_seconds: int
    total_data_used_mb: int
    most_used_country: str
    average_session_duration: float

# Initialize default servers
INITIAL_SERVERS = [
    {"country": "United States", "city": "New York", "flag": "🇺🇸", "signal": 95, "load": 25},
    {"country": "United States", "city": "Los Angeles", "flag": "🇺🇸", "signal": 88, "load": 45},
    {"country": "United Kingdom", "city": "London", "flag": "🇬🇧", "signal": 92, "load": 35},
    {"country": "Germany", "city": "Berlin", "flag": "🇩🇪", "signal": 89, "load": 30},
    {"country": "France", "city": "Paris", "flag": "🇫🇷", "signal": 85, "load": 55},
    {"country": "Canada", "city": "Toronto", "flag": "🇨🇦", "signal": 91, "load": 20},
    {"country": "Japan", "city": "Tokyo", "flag": "🇯🇵", "signal": 87, "load": 40},
    {"country": "Singapore", "city": "Singapore", "flag": "🇸🇬", "signal": 93, "load": 15},
    {"country": "Australia", "city": "Sydney", "flag": "🇦🇺", "signal": 84, "load": 60},
    {"country": "Netherlands", "city": "Amsterdam", "flag": "🇳🇱", "signal": 90, "load": 25},
]

@app.on_event("startup")
async def startup_event():
    """Initialize the database with default servers if none exist"""
    try:
        # Check if servers already exist
        existing_servers = await db.vpn_servers.count_documents({})
        if existing_servers == 0:
            # Insert initial servers
            for server_data in INITIAL_SERVERS:
                server = VPNServer(**server_data)
                await db.vpn_servers.insert_one(server.dict())
            logger.info(f"Initialized {len(INITIAL_SERVERS)} VPN servers")
    except Exception as e:
        logger.error(f"Error initializing servers: {e}")

# VPN Server endpoints
@api_router.get("/servers", response_model=List[VPNServer])
async def get_servers():
    """Get all available VPN servers"""
    try:
        servers = await db.vpn_servers.find().to_list(1000)
        return [VPNServer(**server) for server in servers]
    except Exception as e:
        logger.error(f"Error fetching servers: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch servers")

@api_router.get("/servers/{server_id}", response_model=VPNServer)
async def get_server(server_id: str):
    """Get a specific VPN server by ID"""
    try:
        server = await db.vpn_servers.find_one({"id": server_id})
        if not server:
            raise HTTPException(status_code=404, detail="Server not found")
        return VPNServer(**server)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching server {server_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch server")

@api_router.post("/servers", response_model=VPNServer)
async def create_server(server_data: VPNServerCreate):
    """Create a new VPN server"""
    try:
        server = VPNServer(**server_data.dict())
        await db.vpn_servers.insert_one(server.dict())
        return server
    except Exception as e:
        logger.error(f"Error creating server: {e}")
        raise HTTPException(status_code=500, detail="Failed to create server")

# Connection Session endpoints
@api_router.post("/sessions", response_model=ConnectionSession)
async def start_session(session_data: ConnectionSessionCreate):
    """Start a new VPN connection session"""
    try:
        # End any existing active sessions for this user (anonymous for now)
        await db.connection_sessions.update_many(
            {"user_id": "anonymous", "is_active": True},
            {"$set": {"is_active": False, "end_time": datetime.utcnow()}}
        )
        
        # Create new session
        session = ConnectionSession(**session_data.dict())
        await db.connection_sessions.insert_one(session.dict())
        return session
    except Exception as e:
        logger.error(f"Error starting session: {e}")
        raise HTTPException(status_code=500, detail="Failed to start session")

@api_router.get("/sessions/active", response_model=Optional[ConnectionSession])
async def get_active_session():
    """Get the current active session for the user"""
    try:
        session = await db.connection_sessions.find_one(
            {"user_id": "anonymous", "is_active": True}
        )
        if session:
            return ConnectionSession(**session)
        return None
    except Exception as e:
        logger.error(f"Error fetching active session: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch active session")

@api_router.put("/sessions/{session_id}", response_model=ConnectionSession)
async def update_session(session_id: str, session_update: ConnectionSessionUpdate):
    """Update a VPN connection session"""
    try:
        update_data = session_update.dict(exclude_unset=True)
        
        # If ending the session, mark as inactive
        if session_update.end_time:
            update_data["is_active"] = False
        
        result = await db.connection_sessions.update_one(
            {"id": session_id},
            {"$set": update_data}
        )
        
        if result.modified_count == 0:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Return updated session
        session = await db.connection_sessions.find_one({"id": session_id})
        return ConnectionSession(**session)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating session {session_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to update session")

@api_router.delete("/sessions/{session_id}")
async def end_session(session_id: str):
    """End a VPN connection session"""
    try:
        session = await db.connection_sessions.find_one({"id": session_id})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Calculate duration if not already set
        if session.get('is_active', False):
            start_time = session['start_time']
            end_time = datetime.utcnow()
            duration_seconds = int((end_time - start_time).total_seconds())
            
            await db.connection_sessions.update_one(
                {"id": session_id},
                {
                    "$set": {
                        "end_time": end_time,
                        "duration_seconds": duration_seconds,
                        "is_active": False
                    }
                }
            )
        
        return {"message": "Session ended successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error ending session {session_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to end session")

@api_router.get("/sessions", response_model=List[ConnectionSession])
async def get_sessions():
    """Get all connection sessions for the user"""
    try:
        sessions = await db.connection_sessions.find(
            {"user_id": "anonymous"}
        ).sort("start_time", -1).to_list(100)
        return [ConnectionSession(**session) for session in sessions]
    except Exception as e:
        logger.error(f"Error fetching sessions: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch sessions")

@api_router.get("/stats", response_model=ConnectionStats)
async def get_connection_stats():
    """Get connection statistics for the user"""
    try:
        # Get all completed sessions
        sessions = await db.connection_sessions.find(
            {"user_id": "anonymous", "is_active": False}
        ).to_list(1000)
        
        if not sessions:
            return ConnectionStats(
                total_sessions=0,
                total_duration_seconds=0,
                total_data_used_mb=0,
                most_used_country="None",
                average_session_duration=0.0
            )
        
        total_sessions = len(sessions)
        total_duration = sum(session.get('duration_seconds', 0) for session in sessions)
        total_data = sum(session.get('data_used_mb', 0) for session in sessions)
        
        # Find most used country
        country_counts = {}
        for session in sessions:
            country = session.get('server_country', 'Unknown')
            country_counts[country] = country_counts.get(country, 0) + 1
        
        most_used_country = max(country_counts.items(), key=lambda x: x[1])[0] if country_counts else "None"
        average_duration = total_duration / total_sessions if total_sessions > 0 else 0.0
        
        return ConnectionStats(
            total_sessions=total_sessions,
            total_duration_seconds=total_duration,
            total_data_used_mb=total_data,
            most_used_country=most_used_country,
            average_session_duration=average_duration
        )
    except Exception as e:
        logger.error(f"Error fetching stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch stats")

# Health check endpoint
@api_router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "HaloVPN API"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()