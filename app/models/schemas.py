from pydantic import BaseModel, Field
from enum import Enum

# --- Modelos de Datos (Contrato de API) ---

class ImageTypeEnum(str, Enum):
    """Define los tipos de imágenes permitidos."""
    logo = "logo"
    other = "other"

class ImageMetadataInput(BaseModel):
    """
    Define la metadata que el frontend DEBE enviar
    por CADA imagen que sube.
    """
    filename: str = Field(..., description="Nombre del archivo al que pertenece esta metadata (debe coincidir).")
    original_x: int
    original_y: int
    original_width: int
    original_height: int
    image_type: ImageTypeEnum

class ImageMetadataOutput(BaseModel):
    """
    Define la respuesta del backend para CADA imagen procesada.
    El frontend usará esto para renderizar.
    """
    filename: str
    new_x: int
    new_y: int
    new_width: int
    new_height: int
    confidence_score: float = Field(default=1.0)

