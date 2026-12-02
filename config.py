
import os
from pathlib import Path
from dotenv import load_dotenv

# =========================================================
# ENVIRONMENT CONFIGURATION
# =========================================================
BASE_DIR = Path(__file__).resolve().parent

# Baca .env lokal. Environment variable dari server
# tetap diprioritaskan jika sudah tersedia.
load_dotenv(BASE_DIR / ".env")

# =========================================================
# FLASK CONFIGURATION
# =========================================================
class Config:

    SECRET_KEY = os.environ.get("SECRET_KEY")

    # Jangan gunakan SECRET_KEY default di production.
    IS_PRODUCTION = (
        os.environ.get("ENV", os.environ.get("FLASK_ENV", ""))
        .lower() == "production"
    )

    if not SECRET_KEY:
        if IS_PRODUCTION:
            raise RuntimeError(
                "SECRET_KEY wajib diatur pada environment production."
            )
        SECRET_KEY = "kunci_default_untuk_pengembangan_lokal"

    # =====================================================
    # DATABASE CONFIGURATION
    # =====================================================
    DATABASE_URL = os.environ.get("DATABASE_URL")

    if DATABASE_URL:
        DATABASE_URL = DATABASE_URL.strip()

        if DATABASE_URL.startswith("postgres://"):
            DATABASE_URL = DATABASE_URL.replace(
                "postgres://",
                "postgresql://",
                1
            )

        SQLALCHEMY_DATABASE_URI = DATABASE_URL

    else:
        SQLALCHEMY_DATABASE_URI = (
            "sqlite:///" + str(BASE_DIR / "sekolah.db")
        )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # =====================================================
    # UPLOAD CONFIGURATION
    # =====================================================
    if IS_PRODUCTION:
        UPLOAD_FOLDER = "/app/static/uploads"
    else:
        UPLOAD_FOLDER = str(BASE_DIR / "static" / "uploads")

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024


os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
