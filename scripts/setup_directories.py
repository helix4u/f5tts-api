import os
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def setup_directories():
    """Create required directories for the local API project."""
    dirs = [
        "weights",
        "voice_profiles",
        "hf_cache",
        "test_outputs"
    ]
    
    for dir_path in dirs:
        os.makedirs(dir_path, exist_ok=True)
        logger.info(f"Created directory: {dir_path}")

if __name__ == "__main__":
    setup_directories() 
