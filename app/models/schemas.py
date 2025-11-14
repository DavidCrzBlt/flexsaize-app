from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional
from typing import List
# --- Modelos de Datos (Contrato de API) ---

class ImageMetadataInput(BaseModel):
    """
    Define la metadata que el frontend DEBE enviar
    por CADA imagen que sube.
    
    ¡AHORA INCLUYE TODOS LOS CAMPOS QUE EL MODELO NECESITA!
    """
    filename: Optional [str] = Field(..., description="Nombre del archivo (debe coincidir).")
    
    # --- Campos del Banner (Elemento) ---
    # Renombrados de 'original_x' a 'x' para coincidir con el training
    # x: int = Field(..., alias="original_x")
    # y: int = Field(..., alias="original_y")
    width: int = Field(..., alias="original_width")
    height: int = Field(..., alias="original_height")
    
    # --- Campos del Canvas (Contexto) ---
    # (El frontend DEBE enviarlos)
    canvas_width: int
    canvas_height: int

    # --- Campos Categóricos ---
    # (El frontend DEBE enviarlos como strings)
    layer_name: str # ej. "Logo", "Texto Principal"
    image_type: str

    # --- Campos del Key Visual (KV) ---
    # Hacemos que estos sean Opcionales (pueden ser None o 0)
    # El DataCleaner los manejará
    kv_x: Optional[int] = 0
    kv_y: Optional[int] = 0
    kv_width: Optional[int] = 0
    kv_height: Optional[int] = 0
    kv_canvas_width: Optional[int] = 0
    kv_canvas_height: Optional[int] = 0

    # --- ¡CAMPOS FALTANTES AÑADIDOS! ---
    # (Estos los debe enviar el frontend)
    priority: Optional[int] = -1
    z_index: Optional[int] = 0
    kv_z_index: Optional[float] = 0.0 
    
    is_in_kv: Optional[int] = 0

    class Config:
        allow_population_by_field_name = True # Permite usar 'original_x' o 'x'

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
    
    warnings: List[str] = Field(default_factory=list)

