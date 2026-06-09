from fastapi import WebSocket
from typing import Dict, Set
from app.services.redis_service import redis_service

class ConnectionManager:
    """Manages active WebSocket connections for real-time interview rooms."""

    def __init__(self) -> None:
        # Map: interview_id -> Dict[user_id, WebSocket]
        self.active_connections: Dict[str, Dict[str, WebSocket]] = {}

    async def connect(self, interview_id: str, user_id: str, websocket: WebSocket) -> None:
        """Accept connection, track active state locally and in Redis."""
        await websocket.accept()
        
        if interview_id not in self.active_connections:
            self.active_connections[interview_id] = {}
        
        self.active_connections[interview_id][user_id] = websocket
        
        # Track in Redis for cluster scaling / overview panels
        await redis_service.track_ws_session(interview_id, user_id)

    async def disconnect(self, interview_id: str, user_id: str) -> None:
        """Remove active socket and untrack session."""
        if interview_id in self.active_connections:
            if user_id in self.active_connections[interview_id]:
                del self.active_connections[interview_id][user_id]
            if not self.active_connections[interview_id]:
                del self.active_connections[interview_id]

        await redis_service.untrack_ws_session(interview_id, user_id)

    async def send_personal_message(self, message: dict, websocket: WebSocket) -> None:
        """Send JSON packet to a single connection."""
        await websocket.send_json(message)

    async def broadcast_to_interview(self, interview_id: str, message: dict) -> None:
        """Send JSON packet to all participants in an interview room."""
        if interview_id in self.active_connections:
            for connection in self.active_connections[interview_id].values():
                try:
                    await connection.send_json(message)
                except Exception:
                    # Stale connection cleanup
                    pass

ws_manager = ConnectionManager()
