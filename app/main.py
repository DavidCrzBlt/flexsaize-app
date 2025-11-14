import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from typing import List, Dict, Any
import mlflow
import os
from dotenv import load_dotenv
import pickle
import shutil

from fastapi.middleware.cors import CORSMiddleware

# Importaciones relativas de nuestros módulos locales
from .models.schemas import ImageMetadataInput, ImageMetadataOutput
from .core.processing import DataCleaner, ModelPipeline, ResponseFormatter, DesignValidator

# --- CARGA DEL MODELO ---
load_dotenv()
MODELO_PRINCIPAL_URI = os.getenv("MODELO_PRINCIPAL_URI")
if not MODELO_PRINCIPAL_URI:
    print("FATAL: MODELO_PRINCIPAL_URI no encontrado en .env")

# --- Estado de la Aplicación (Contexto) ---
app_services: Dict[str, Any] = {}

# --- ¡LA MAGIA NUEVA ESTÁ AQUÍ! ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Esto se ejecuta ANTES de que la API empiece a aceptar peticiones
    print("Iniciando 'lifespan': Cargando modelos y artefactos...")
    
    # 1. Cargar variables de entorno (MLFLOW_TRACKING_URI)
    load_dotenv()
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        print("FATAL: MLFLOW_TRACKING_URI no encontrado. Saliendo.")
        # En un mundo real, esto debería matar la app
        yield
        return

    mlflow.set_tracking_uri(tracking_uri)
    print(f"Conectado a MLflow en: {tracking_uri}")

    # Carpeta local temporal donde FastAPI guardará los .pkl descargados
    local_transformers_path = "./temp_prod_transformers"
    
    try:
        
        # Buscamos el ÚLTIMO run exitoso del experimento de preproceso
        experiment_name = "Flexsaize_Preprocessing_Pipeline"
        runs = mlflow.search_runs(
            experiment_names=[experiment_name],
            filter_string="status = 'FINISHED'",
            order_by=["start_time DESC"],
            max_results=1
        )
        
        if runs.empty:
            raise Exception(f"No se encontraron runs en el experimento {experiment_name}")

        latest_run_id = runs.iloc[0].run_id
        print(f"Encontrado último run de preproceso: {latest_run_id}")

        # Descargar los artefactos de ESE run a una carpeta temporal local
        transformer_s3_path = os.environ.get("TRANSFORMER_S3_PATH")
        if not transformer_s3_path:
            raise Exception("TRANSFORMERS_S3_PATH no encontrado en .env")
        
        print(f"Descargando 'Receta' desde Bodega (MinIO): {transformer_s3_path}")
        
        
        if os.path.exists(local_transformers_path):
            shutil.rmtree(local_transformers_path)
            print(f"Directorio temporal anterior '{local_transformers_path}' limpiado.")
        os.makedirs(local_transformers_path, exist_ok=True)
        print(f"Directorio temporal '{local_transformers_path}' creado.")

        mlflow.artifacts.download_artifacts(
            artifact_uri=transformer_s3_path, 
            dst_path=local_transformers_path
        )
        print(f"Artefactos descargados a {local_transformers_path}")

        recipe_folder_path = os.path.join(local_transformers_path, "preprocessor_recipe")

        # Cargar los .pkl desde la subcarpeta
        pkl_path = os.path.join(recipe_folder_path, "label_encoders.pkl")
        print(f"Intentando abrir: {pkl_path}")
        with open(pkl_path, 'rb') as f:
            le_dict = pickle.load(f)
        
        pkl_path = os.path.join(recipe_folder_path, "power_transformers.pkl")
        print(f"Intentando abrir: {pkl_path}")
        with open(pkl_path, 'rb') as f:
            ptfs_dict = pickle.load(f)

        # Usamos 'scalers.pkl' (como dice tu log)
        pkl_path = os.path.join(recipe_folder_path, "scalers.pkl") 
        print(f"Intentando abrir: {pkl_path}")
        with open(pkl_path, 'rb') as f:
            scaler_dict = pickle.load(f)
            
        print("¡Transformadores (.pkl) cargados en memoria!")
            

        # 2. Inyectar la "Receta" en el Cocinero (DataCleaner)
        app_services["data_cleaner"] = DataCleaner(
            label_encoders=le_dict,
            power_transformers=ptfs_dict,
            minmax_scalers=scaler_dict
        )

    except Exception as e:
        print(f"ERROR FATAL AL CARGAR TRANSFORMERS: {e}")
        # Aquí podrías decidir si la app debe fallar al iniciar
        app_services["data_cleaner"] = None

    # --- Cargar el Modelo (Como lo tenías) ---
    try:
        model_uri = MODELO_PRINCIPAL_URI
        modelo_cargado = mlflow.pyfunc.load_model(model_uri=model_uri)
        
        # 3. Inyectar el Modelo en el Pipeline
        app_services["model_pipeline"] = ModelPipeline(model_object=modelo_cargado)
        print(f"Modelo {model_uri} cargado exitosamente.")
        
    except Exception as e:
        print(f"ERROR FATAL AL CARGAR MODELO: {e}")
        app_services["model_pipeline"] = None


    # 3. Añadir el nuevo Validador a los servicios
    app_services["validator"] = DesignValidator()
    print("DesignValidator inicializado.")
    
    # 4. Cargar el formateador (no cambia)
    # --- ¡CAMBIO AQUÍ! ---
    # Le pasamos el 'scaler_dict' al formateador
    app_services["response_formatter"] = ResponseFormatter(
        minmax_scalers=scaler_dict
    )
    print("ResponseFormatter inicializado.")
    # --- FIN DEL CAMBIO ---

    # 'yield' es la señal de "OK, la app puede empezar a recibir peticiones"
    yield

    # Esto se ejecuta DESPUÉS de que la app se cierra (Ctrl+C)
    print("Apagando 'lifespan': Limpiando recursos...")
    if os.path.exists(local_transformers_path):
        shutil.rmtree(local_transformers_path)
        print(f"Directorio temporal '{local_transformers_path}' limpiado al apagar.")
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






# MODELO_PRINCIPAL_URI = "models:/ModeloFlex/production"

def cargar_modelo_mlflow():
    try:
        MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI")
        if not MLFLOW_TRACKING_URI:
            print("ERROR: MLFLOW_TRACKING_URI no encontrado en .env")
            return None
        
        mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
        print(f"Conectando a MLflow en: {mlflow.get_tracking_uri()}")
        print(f"Cargando modelo: {MODELO_PRINCIPAL_URI}...")
        modelo = mlflow.pyfunc.load_model(model_uri=MODELO_PRINCIPAL_URI)
        print("¡Modelo cargado exitosamente en memoria!")
        return modelo
    
    except Exception as e:
        print(f"ERROR: No se pudo cargar el modelo desde MLflow. {e}")
        return None

modelo_cargado_mlflow = cargar_modelo_mlflow()
if modelo_cargado_mlflow:
    pipeline = ModelPipeline(model_object=modelo_cargado_mlflow)
else:
    print("FATAL: No se pudo crear el pipeline, el modelo no cargó.")
    pipeline = None

# --- FIN DE CARGA DEL MODELO ---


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
    if "model_pipeline" not in app_services or app_services["model_pipeline"] is None:        
        raise HTTPException(status_code=500, detail="Error del servidor: El Pipeline de ML no está cargado.")
    try:
        metadata_list = json.loads(metadata_json)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="El JSON de metadata tiene un formato inválido.")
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

    canvas_width = metadata_list[0].canvas_width if metadata_list else 1920

    # Accedemos a los servicios cargados en el 'lifespan'
    cleaner = app_services["data_cleaner"]
    model = app_services["model_pipeline"]
    formatter = app_services["response_formatter"]
    validator = app_services.get("validator") 

    if not all([cleaner, model, formatter, validator]): # <-- Checa los 4
        raise HTTPException(
            status_code=503,
            detail="Error del servidor: Los servicios de ML no están cargados. Revisa los logs del 'lifespan'."
        )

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

        # 4. Validar (Reglas de 1 solo elemento)
        formatted_result.warnings = validator.validate_single(formatted_result, canvas_width)
        
        final_results.append(formatted_result)

    final_results_with_warnings = validator.validate_overlaps(final_results)

    print(f"\n--- Petición Completa. {len(final_results_with_warnings)} resultados generados. ---")
    return final_results_with_warnings
