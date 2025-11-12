import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from typing import List, Dict, Any

from fastapi.middleware.cors import CORSMiddleware

# Importaciones relativas de nuestros módulos locales
from .models.schemas import ImageMetadataInput, ImageMetadataOutput
from .core.processing import DataCleaner, ModelPipeline, ResponseFormatter

# --- Estado de la Aplicación (Contexto) ---
app_services: Dict[str, Any] = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    (Punto 2.1) Evento de ciclo de vida de FastAPI.
    Carga los servicios (como el modelo) en memoria al iniciar.
    """
    print("Iniciando servidor...")
    # Cargamos nuestros servicios
    app_services["model_pipeline"] = ModelPipeline(model_path="models/flexsaize_v1.h5")
    app_services["data_cleaner"] = DataCleaner()
    app_services["response_formatter"] = ResponseFormatter(canvas_width=1920, canvas_height=1080)
    
    yield # El servidor se ejecuta aquí
    
    print("Apagando servidor...")
    app_services.clear()


# --- Creación de la App y Endpoints ---

app = FastAPI(
    title="FlexSaize Backend API",
    description="API para procesar y optimizar la posición de elementos visuales.",
    version="1.0.0",
    lifespan=lifespan # Conecta nuestro gestor de ciclo de vida
)

# --- CONFIGURACIÓN DE CORS ---
# Orígenes permitidos (de dónde SÍ aceptamos peticiones)
origins = [
    "http://localhost:5173", # El puerto estándar de Vite
    "http://localhost:3000", # El puerto estándar de create-react-app
    "http://localhost",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,       # Permite estos orígenes
    allow_credentials=True,    # Permite cookies (útil para futuro)
    allow_methods=["*"],       # Permite todos los métodos (GET, POST, etc.)
    allow_headers=["*"],       # Permite todos los headers
)
# --- FIN DE CONFIGURACIÓN DE CORS ---

@app.get("/")
async def root():
    return {"message": "Bienvenido a la API de FlexSaize. Usa el endpoint /process-images para operar."}


@app.post("/process-images", response_model=List[ImageMetadataOutput])
async def process_images_endpoint(
    files: List[UploadFile] = File(..., description="Lista de archivos de imagen a procesar."),
    metadata_json: str = Form(..., description="Un string JSON con la lista de metadata para CADA archivo.")
):
    """
    Endpoint principal. Recibe N imágenes y un JSON con la metadata de esas N imágenes.
    """
    print(f"\n--- Nueva Petición Recibida ---")
    print(f"Archivos recibidos: {len(files)}")
    
    try:
        metadata_list_data = json.loads(metadata_json)
        metadata_list: List[ImageMetadataInput] = [ImageMetadataInput(**meta) for meta in metadata_list_data]
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error al parsear metadata_json: {e}")

    if len(files) != len(metadata_list):
        raise HTTPException(
            status_code=400, 
            detail=f"Discrepancia de conteo: {len(files)} archivos recibidos pero {len(metadata_list)} objetos de metadata."
        )

    file_map: Dict[str, UploadFile] = {file.filename: file for file in files}
    final_results: List[ImageMetadataOutput] = []

    # Accedemos a los servicios cargados en el 'lifespan'
    cleaner = app_services["data_cleaner"]
    model = app_services["model_pipeline"]
    formatter = app_services["response_formatter"]

    for metadata in metadata_list:
        if metadata.filename not in file_map:
            raise HTTPException(status_code=404, detail=f"No se encontró archivo para la metadata: {metadata.filename}")
        
        print(f"\nProcesando: {metadata.filename}")
        
        image_file = file_map[metadata.filename]
        image_bytes = await image_file.read()
        
        # 2. Pre-procesar
        preprocessed_data = cleaner.preprocess(image_bytes, metadata)
        
        # 2.1. Llamar al modelo
        model_output = model.predict(preprocessed_data)
        
        # 3. Post-procesar
        formatted_result = formatter.postprocess(model_output, metadata)
        
        final_results.append(formatted_result)

    print(f"\n--- Petición Completa. {len(final_results)} resultados generados. ---")
    return final_results
