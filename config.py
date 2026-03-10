import os

# ============================================================================
# Database Configuration
# ============================================================================
DB_PATH = "master.db"

# ============================================================================
# Paths Configuration
# ============================================================================
# Base application path
BASE_PATH = "/home/pi/A1Fence"

# Logging directories
LOG_DIR = "Logs"
CAMERA_LOG_DIR = f"{LOG_DIR}/Camera"
STATS_DIR = f"{LOG_DIR}/Stats"
DATA_DIR = f"{LOG_DIR}/Data"
CHANNEL_1_LOG_DIR = f"{DATA_DIR}/CH1"
CHANNEL_2_LOG_DIR = f"{DATA_DIR}/CH2"

# Default storage threshold (percent) for log cleanup
STORAGE_THRESHOLD_PERCENT = 65
STATS_MAX_DIR_SIZE_BYTES = 2 * 1024 * 1024 * 1024
LOGS_MAX_DIR_SIZE_BYTES = 5 * 1024 * 1024 * 1024

# WSDL path for ONVIF camera communication
DEFAULT_WSDL_PATH = os.path.join(BASE_PATH, "bin", "wsdl")

# ============================================================================
# Encryption Configuration
# ============================================================================
# Key folder and filename for encryption
KEY_FOLDER = os.path.expanduser("~/.key")
KEY_FILENAME = "fernet_key"
