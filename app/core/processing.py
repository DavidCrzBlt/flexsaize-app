import io
import time
from typing import Any
import pandas as pd
import numpy as np
from typing import List

# Importamos los esquemas del módulo de modelos
from ..models.schemas import ImageMetadataInput, ImageMetadataOutput

# --- Lógica de Negocio / Servicios ---
FINAL_MODEL_FEATURES = [
    'layer_name',
    'type', # El 'label_encoder.pkl' espera 'type', no 'image_type'
    'priority',
    'z_index',
    'canvas_width',
    'canvas_height',
    'kv_canvas_width',
    'kv_canvas_height',
    'kv_x',
    'kv_y',
    'kv_width',
    'kv_height',
    'kv_z_index',
    'is_in_kv',
    'aspect_ratio',
    'relative_area',
    'kv_aspect_ratio',
    'kv_relative_area'
]

class DataCleaner:
    """
    (PRODUCCIÓN) Clase para limpiar y pre-procesar datos de ENTRADA (inferencia)
    usando los transformadores cargados desde el 'training'.
    """
    def __init__(self, label_encoders: dict, power_transformers: dict, minmax_scalers: dict):
        """
        Recibe la "Receta" (.pkls cargados) del Gerente (main.py/lifespan).
        """
        print("DataCleaner (Producción) inicializado con transformadores.")
        self.le = label_encoders
        self.ptfs = power_transformers
        self.scaler = minmax_scalers
        
        # Extraer los transformadores específicos para fácil acceso
        # (Esto asume los nombres que usamos al guardar los .pkl)
        try:
            self.ptfs_transformer = self.ptfs['yeo-johnson-transformer']
            self.scaler_transformer = self.scaler['MinMax Scaler']
        except KeyError as e:
            print(f"ERROR: No se encontró una clave de transformador esperada: {e}")
            print("Asegúrate que los nombres coincidan con los guardados en el training.")
            self.ptfs_transformer = None
            self.scaler_transformer = None

    def preprocess(self, image_bytes: bytes, metadata: ImageMetadataInput) -> pd.DataFrame:
        """
        Toma metadata de UNA imagen y la convierte en un DataFrame de 1 fila,
        listo para el modelo, aplicando los transformadores ya 'fiteados'.
        
        NOTA: Asumimos que el modelo es 100% tabular y NO usa los píxeles (image_bytes),
        basado en tu 'preprocessor.py' de training.
        """
        print(f"Pre-procesando (Inferencia): {metadata.filename}...")
        
        # 1. Convertir la metadata de Pydantic a un DataFrame de 1 fila
        try:
            # Pydantic v2
            input_data = metadata.model_dump() 
        except AttributeError:
            # Pydantic v1
            input_data = metadata.model_dump()
            
        df = pd.DataFrame([input_data])
        
        # --- INICIO DE RÉPLICA DEL PIPELINE DE TRAINING ---
        
        # --- ¡ARREGLO DE NOMBRES! ---
        # Renombramos los campos del schema (bonitos)
        # a los nombres que el 'label_encoder.pkl' espera (feos)
        df.rename(columns={
            'original_width': 'width',
            'original_height': 'height',
            'image_type': 'type'
        }, inplace=True)

        if 'x' not in df.columns:
            df['x'] = 0
            print("  > (Hack) Columna 'x' dummy añadida para el scaler.")
        if 'y' not in df.columns:
            df['y'] = 0
            print("  > (Hack) Columna 'y' dummy añadida para el scaler.")
        
        # 2. Replicar Feature Engineering
        print("  > (Inferencia) Replicando Feature Engineering...")
        try:
            # (Asegurarse de que sean numéricos)
            df['width'] = pd.to_numeric(df['width'])
            df['height'] = pd.to_numeric(df['height']).replace(0, 1)
            df['canvas_width'] = pd.to_numeric(df['canvas_width'])
            df['canvas_height'] = pd.to_numeric(df['canvas_height']).replace(0, 1)
            df['kv_width'] = pd.to_numeric(df['kv_width'])
            df['kv_height'] = pd.to_numeric(df['kv_height']).replace(0, 1)
            df['kv_canvas_width'] = pd.to_numeric(df['kv_canvas_width'])
            df['kv_canvas_height'] = pd.to_numeric(df['kv_canvas_height']).replace(0, 1)

            df["aspect_ratio"]  = df["width"] / df["height"]
            df["relative_area"] = (df["width"] * df["height"]) / (df["canvas_width"] * df["canvas_height"])
            df["kv_aspect_ratio"] = df["kv_width"] / df["kv_height"]
            df["kv_relative_area"] = (df["kv_width"] * df["kv_height"]) / (df["kv_canvas_width"] * df["kv_canvas_height"])
            
            df.fillna(0, inplace=True) 

        except Exception as e:
            print(f"ADVERTENCIA: Falló Feat. Eng. en inferencia: {e}. Llenando con 0.")
            df.fillna(0, inplace=True)

        

        # 3. Replicar Label Encoder
        print("  > (Inferencia) Replicando Label Encoder...")
        for col, encoder in self.le.items():
            if col in df.columns:
                try:
                    df[col] = encoder.transform(df[col])
                except ValueError:
                    print(f"ADVERTENCIA: Valor desconocido para '{col}': {df[col].iloc[0]}. Asignando -1.")
                    df[col] = -1 
        
        print("  > (Inferencia) Forzando Dtypes (int64/float64) para el schema...")
        try:
            # Columnas 'long' (int64)
            int_cols = [
                'layer_name', 'type', 'priority', 'z_index',
                'canvas_width', 'canvas_height', 'is_in_kv'
            ]
            # Columnas 'double' (float64)
            float_cols = [
                'kv_canvas_width', 'kv_canvas_height', 'kv_x', 'kv_y',
                'kv_width', 'kv_height', 'kv_z_index', 'aspect_ratio',
                'relative_area', 'kv_aspect_ratio', 'kv_relative_area'
            ]
            
            # (Label Encoder se hace después, así que los casteamos ANTES)
            df[int_cols] = df[int_cols].astype(np.int64)
            df[float_cols] = df[float_cols].astype(np.float64)

        except Exception as e:
            print(f"ERROR: Falló el casteo de Dtypes: {e}")
            raise e
        
        
        # 4. Replicar Power Transformer
        print("  > (Inferencia) Replicando Power Transformer...")
        if self.ptfs_transformer:
            cols_to_transform = [col for col in self.ptfs_transformer.feature_names_in_ if col in df.columns]
            if cols_to_transform:
                df[cols_to_transform] = self.ptfs_transformer.transform(df[cols_to_transform])
        
        # 5. Replicar MinMax Scaler
        print("  > (Inferencia) Replicando MinMax Scaler...")
        if self.scaler_transformer:
            # El scaler espera TODAS las columnas en las que fue entrenado
            scaler_cols_ordered = self.scaler_transformer.feature_names_in_
            
            # Verificamos que las tengamos todas (gracias a los dummies 'x' e 'y')
            if set(scaler_cols_ordered).issubset(df.columns):
                # Aplicamos el .transform() AL DATAFRAME COMPLETO
                # (o al menos, a las columnas que espera, en el orden que espera)
                 df[scaler_cols_ordered] = self.scaler_transformer.transform(df[scaler_cols_ordered])
            else:
                missing_cols = set(scaler_cols_ordered) - set(df.columns)
                print(f"ERROR: Aún faltan columnas para el scaler: {missing_cols}")
                raise Exception(f"Scaler missing features: {missing_cols}")
        try:
            final_df = df[FINAL_MODEL_FEATURES]
        except KeyError as e:
            print(f"ERROR: Faltan columnas para el modelo. {e}")
            raise Exception(f"El DataFrame final no tiene todas las features esperadas. Falla: {e}")

        print(f"Preprocesamiento de {metadata.filename} completo. Shape para el modelo: {final_df.shape}")
        return final_df


class ModelPipeline:
    """
    (Punto 2.1) Clase para cargar y ejecutar el modelo.
    """
    def __init__(self, model_object: Any):
        if model_object is None:
            raise ValueError("El objeto del modelo no puede ser None.")
            
        print("Modelo 'ModelPipeline' inicializado con el objeto cargado.")
        self._model = model_object 


    def predict(self, preprocessed_data: Any) -> Any:
        """
        Toma datos pre-procesados y retorna la predicción cruda del modelo.
        """
        print(f"Ejecutando predicción sobre datos...")
        try:
            prediction = self._model.predict(preprocessed_data)
            print("Predicción generada por el modelo real.")
            return prediction
            
        except Exception as e:
            print(f"ERROR: Falló la predicción del modelo real: {e}")
            # Dependiendo de tu lógica, podrías retornar un error o un mock
            raise e
        
class ResponseFormatter:
    """
    (PRODUCCIÓN) Clase para post-procesar la predicción cruda del modelo.
    """
    def __init__(self, minmax_scalers: dict):
        """
        ¡CAMBIO! Recibe la "receta" del scaler para poder
        revertir la normalización.
        """
        print("ResponseFormatter (Producción) inicializado.")
        if not minmax_scalers:
            print("ERROR: ResponseFormatter no recibió scalers. El postproceso fallará.")
            self.scaler_transformer = None
            self.scaler_columns = []
        else:
            # (Asumiendo que la clave es 'MinMax Scaler' como en tu log)
            self.scaler_transformer = minmax_scalers.get('MinMax Scaler')
            if self.scaler_transformer:
                # ¡Guardamos el "carrito" de 12 columnas!
                self.scaler_columns = self.scaler_transformer.feature_names_in_
                print(f"ResponseFormatter usará {len(self.scaler_columns)} columnas para inverse_transform.")
            else:
                print("ERROR: Clave 'MinMax Scaler' no encontrada en el dict de scalers.")
                self.scaler_columns = []


    def postprocess(self, model_output: Any, metadata: ImageMetadataInput) -> ImageMetadataOutput:
        """
        Toma la predicción cruda (ej. [[0.1, 0.2, 0.8, 0.9]])
        y la convierte a pixeles usando inverse_transform.
        """
        print(f"Post-procesando predicción para {metadata.filename}...")
        
        if self.scaler_transformer is None:
            raise Exception("ResponseFormatter no puede post-procesar, el scaler no está cargado.")

        try:
            # --- ¡AQUÍ ESTÁ EL TRUCO! ---
            
            # 1. Asumimos que la predicción del modelo son las 4 primeras columnas: [x, y, w, h]
            # (El modelo de RF/XGBoost suele devolver [[...]])
            prediction = model_output[0] 
            
            # 2. Creamos el "carrito" (DataFrame de 1 fila)
            # con el mismo orden de columnas que el scaler espera.
            dummy_df = pd.DataFrame(columns=self.scaler_columns)
            # Llenamos una fila con ceros
            dummy_df.loc[0] = 0 

            # 3. Sobreescribimos las 4 primeras columnas con nuestra predicción
            # (¡CRÍTICO! Asumimos que el modelo predice x,y,w,h y que
            # esas son las 4 primeras columnas en 'self.scaler_columns')
            # TODO: Confirma que las 4 primeras sean 'x', 'y', 'width', 'height'
            dummy_df['x'] = prediction[0]
            dummy_df['y'] = prediction[1]
            dummy_df['width'] = prediction[2]
            dummy_df['height'] = prediction[3]
            
            # 4. ¡Des-normalizamos el "carrito" completo!
            unscaled_df = self.scaler_transformer.inverse_transform(dummy_df)
            
            # 5. Convertimos el resultado (un array de NumPy) de vuelta a un DataFrame
            #    para poder leerlo por nombre de columna.
            unscaled_df = pd.DataFrame(unscaled_df, columns=self.scaler_columns)

            # 6. Extraemos los valores en pixeles reales
            new_x = unscaled_df.loc[0, 'x']
            new_y = unscaled_df.loc[0, 'y']
            new_width = unscaled_df.loc[0, 'width']
            new_height = unscaled_df.loc[0, 'height']
            
            # --- FIN DEL TRUCO ---

            # Crear el objeto de salida Pydantic
            output = ImageMetadataOutput(
                filename=metadata.filename,
                new_x=int(new_x),
                new_y=int(new_y),
                new_width=int(new_width),
                new_height=int(new_height)
            )
            
            return output

        except Exception as e:
            print(f"ERROR: Falló el Post-procesamiento (inverse_transform): {e}")
            # Retornar un error o un estado por defecto
            return ImageMetadataOutput(
                filename=metadata.filename,
                new_x=0, new_y=0, new_width=100, new_height=100
            )
        
# --- ¡NUEVA CLASE! ---
class DesignValidator:
    """
    (PRODUCCIÓN) Clase para validaciones geométricas (¡NO LLM!)
    Corre después del Formatter para checar los píxeles finales.
    """
    def __init__(self):
        print("DesignValidator (Producción) inicializado.")
        # Definimos reglas básicas. ¡Estas pueden venir de params.yaml!
        self.MIN_WIDTH = 20
        self.MIN_HEIGHT = 20
        self.MAX_LOGO_SCALE = 0.4 # Logo no puede ocupar más del 40% del canvas

    def _rects_overlap(self, r1: ImageMetadataOutput, r2: ImageMetadataOutput) -> bool:
        """Checa si dos rectángulos (AABB collision) se enciman."""
        return (r1.new_x < r2.new_x + r2.new_width and
                r1.new_x + r1.new_width > r2.new_x and
                r1.new_y < r2.new_y + r2.new_height and
                r1.new_y + r1.new_height > r2.new_y)

    def validate_single(self, layer: ImageMetadataOutput, canvas_width: int) -> List[str]:
        """
        Valida reglas de UNA SOLA capa (ej. 'mal escalado').
        """
        warnings = []
        if layer.new_width < self.MIN_WIDTH or layer.new_height < self.MIN_HEIGHT:
            warnings.append(
                f"Potencialmente mal escalado (demasiado pequeño): {layer.new_width}x{layer.new_height}px"
            )
            
        if "logo" in layer.filename.lower(): # Asumimos 'logo.png'
            if (layer.new_width / canvas_width) > self.MAX_LOGO_SCALE:
                warnings.append(
                    f"El logo parece demasiado grande (ocupa > {self.MAX_LOGO_SCALE*100}% del ancho)"
                )
        return warnings

    def validate_overlaps(self, all_layers: List[ImageMetadataOutput]) -> List[ImageMetadataOutput]:
        """
        Valida reglas de capas MÚLTIPLES (ej. 'encimados').
        """
        print("Validando traslapes (overlaps)...")
        # Usamos un chequeo simple de N-cuadrado. Para 6 elementos, es instantáneo.
        for i in range(len(all_layers)):
            for j in range(i + 1, len(all_layers)):
                r1 = all_layers[i]
                r2 = all_layers[j]
                
                # ¡Omitimos el 'BACK'! Asumimos que el fondo
                # DEBE estar encimado por todo.
                if "back" in r1.filename.lower() or "back" in r2.filename.lower():
                    continue

                if self._rects_overlap(r1, r2):
                    # Si se enciman, añadimos la advertencia a AMBAS capas
                    r1.warnings.append(f"Se encima con: {r2.filename}")
                    r2.warnings.append(f"Se encima con: {r1.filename}")
        
        return all_layers