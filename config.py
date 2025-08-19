import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'tu-clave-secreta-muy-segura-aqui'
    API_BASE_URL = os.environ.get('API_BASE_URL') or 'https://1cb734a8b482.ngrok-free.app/citas-medicas-api/public'
    SESSION_TIMEOUT = 3600  # 1 hora en segundos