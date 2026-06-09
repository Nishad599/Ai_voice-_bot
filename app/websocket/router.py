import base64
import uuid
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends
from jose import JWTError

from app.database.engine import AsyncSessionLocal
from app.auth.security import decode_token
from app.auth.service import auth_service
from app.websocket.manager import ws_manager
from app.voice.service import voice_service
from app.interviews.service import interview_service
from app.interviews.schemas import AnswerSubmit

router = APIRouter(prefix="/websocket", tags=["WebSockets"])

@router.websocket("/interview/{interview_id}")
async def websocket_interview_endpoint(
    websocket: WebSocket,
    interview_id: uuid.UUID,
    token: str = Query(...)
) -> None:
    """
    WebSocket endpoint for real-time interview interactions.
    Handles streaming base64 audio answers, speech-to-text, evaluations, and text-to-speech feedback.
    """
    # 1. Authenticate user from query token
    try:
        payload = decode_token(token, "access")
        user_id_str = payload.get("sub")
        if not user_id_str:
            await websocket.close(code=4001, reason="Invalid token claims")
            return
        user_id = uuid.UUID(user_id_str)
    except (JWTError, ValueError):
        await websocket.close(code=4001, reason="Authentication failed")
        return

    # Fetch user to verify active status
    async with AsyncSessionLocal() as db:
        user = await auth_service.get_user_by_id(db, user_id)
        if not user or not user.is_active:
            await websocket.close(code=4002, reason="User not active or found")
            return

        # Fetch interview to verify candidate ownership
        interview = await interview_service.get_interview_by_id(db, interview_id)
        if not interview:
            await websocket.close(code=4004, reason="Interview session not found")
            return
        from app.auth.models import UserRole
        if interview.candidate_id != user.id and user.role != UserRole.ADMIN:
            await websocket.close(code=4003, reason="Access to interview room denied")
            return

    # 2. Register socket connection
    interview_id_str = str(interview_id)
    user_id_str = str(user_id)
    
    await ws_manager.connect(interview_id_str, user_id_str, websocket)
    print(f"WebSocket connected: Interview {interview_id_str} by Candidate {user_id_str}")

    try:
        while True:
            # Receive text command (JSON structured payload)
            data = await websocket.receive_text()
            packet = json.loads(data)
            packet_type = packet.get("type")

            # Handle text message submission
            if packet_type == "text":
                answer_text = packet.get("text", "")
                
                async with AsyncSessionLocal() as db:
                    result = await interview_service.submit_answer(
                        db=db,
                        interview_id=interview_id,
                        current_user=user,
                        schema=AnswerSubmit(answer_text=answer_text)
                    )
                    await db.commit()
                    
                    next_question = result.get("next_question", "")
                    is_completed = result.get("is_completed", False)
                    
                    # Generate speech for the next question
                    audio_response = b""
                    if next_question and not is_completed:
                        try:
                            from app.ai.tts_client import tts_client
                            audio_response = await tts_client.text_to_speech(
                                text=next_question,
                                voice="af_bella",
                                response_format="mp3"
                            )
                        except Exception as e:
                            print(f"Warning: Failed to generate TTS audio in text handler: {e}")
                            
                    audio_base64 = base64.b64encode(audio_response).decode("utf-8") if audio_response else ""
                    
                    await ws_manager.send_personal_message({
                        "type": "question",
                        "transcript": answer_text,
                        "text": next_question,
                        "audio": audio_base64,
                        "round_type": result.get("round_type").value if result.get("round_type") else "",
                        "is_completed": is_completed
                    }, websocket)

                    if result.get("is_completed"):
                        break

            # Handle base64 audio response submission
            elif packet_type == "audio":
                audio_base64 = packet.get("audio", "")
                if not audio_base64:
                    continue

                audio_bytes = base64.b64decode(audio_base64)
                
                async with AsyncSessionLocal() as db:
                    # Run STT -> Analyze -> Submit Answer -> Get next question -> Run TTS
                    transcript, analysis, next_question, audio_response, round_type, is_completed = (
                        await voice_service.process_audio_response(
                            db=db,
                            interview_id=interview_id,
                            current_user=user,
                            audio_bytes=audio_bytes
                        )
                    )
                    await db.commit()
                    
                    response_audio_base64 = ""
                    if audio_response:
                        response_audio_base64 = base64.b64encode(audio_response).decode("utf-8")

                    await ws_manager.send_personal_message({
                        "type": "question",
                        "transcript": transcript,
                        "analysis": analysis,
                        "text": next_question,
                        "audio": response_audio_base64,
                        "round_type": round_type,
                        "is_completed": is_completed
                    }, websocket)

                    if is_completed:
                        break

    except WebSocketDisconnect:
        print(f"WebSocket disconnected: Interview {interview_id_str} by Candidate {user_id_str}")
    except Exception as e:
        print(f"WebSocket error in session {interview_id_str}: {e}")
        try:
            await ws_manager.send_personal_message({
                "type": "error",
                "message": f"Server processing error: {e}"
            }, websocket)
        except Exception:
            pass
    finally:
        await ws_manager.disconnect(interview_id_str, user_id_str)
