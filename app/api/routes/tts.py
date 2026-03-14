from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
from app.core.security import validate_token
from app.api.models.tts import TTSRequest
import logging
from typing import Optional, TYPE_CHECKING
from app.core.config import settings

if TYPE_CHECKING:
    from app.services.tts_service import F5TTSService

router = APIRouter(prefix="/tts")
logger = logging.getLogger(__name__)
tts_service: Optional["F5TTSService"] = None
tts_service_voice: Optional[str] = None


def _get_tts_service(voice_profile: str) -> "F5TTSService":
    """Lazily import and initialize the TTS service for the requested voice."""
    global tts_service, tts_service_voice

    if tts_service is not None and tts_service_voice == voice_profile:
        return tts_service

    from app.services.tts_service import F5TTSService

    logger.info("Initializing TTS service for voice profile '%s'", voice_profile)
    tts_service = F5TTSService(
        model_dir=settings.MODEL_DIR,
        voice_profile=voice_profile,
    )
    tts_service_voice = voice_profile
    return tts_service

@router.post("/synthesize")
async def synthesize_speech(
    request: TTSRequest,
    token: str = Depends(validate_token)
):
    """
    Synthesize speech from text using specified voice profile
    """
    try:
        service = _get_tts_service(request.voice_profile)
        
        logger.info(f"Synthesizing speech for text: {request.text[:50]}...")
        output_path = service.synthesize(
            text=request.text
        )
        
        if not output_path:
            raise HTTPException(status_code=500, detail="Speech synthesis failed")
            
        return FileResponse(
            output_path,
            media_type="audio/wav",
            filename="synthesized_speech.wav"
        )
        
    except Exception as e:
        logger.error(f"Error in speech synthesis: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
