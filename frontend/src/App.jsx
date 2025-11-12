// import { useState } from 'react';
// import axios from 'axios';

// --- Constantes ---
// Esta es la URL de tu backend.
// Asegúrate de que tu backend (uvicorn) esté corriendo en el puerto 8000.
const API_URL = 'http://127.0.0.1:8000/process-images';

import { useState, useRef, useEffect } from 'react';
import axios from 'axios';

// El JSON de ejemplo que se muestra en el textarea
const defaultJsonMetadata = `[
  {
    "filename": "logo.png",
    "original_x": 10,
    "original_y": 20,
    "original_width": 100,
    "original_height": 50,
    "image_type": "logo",
    "canvas_width": 1920,
    "canvas_height": 1080
  },
  {
    "filename": "hero_image.png",
    "original_x": 150,
    "original_y": 100,
    "original_width": 800,
    "original_height": 600,
    "image_type": "other",
    "canvas_width": 1920,
    "canvas_height": 1080
  }
]`;

function App() {
  const [files, setFiles] = useState([]); // Cambiado a Array vacío
  const [metadata, setMetadata] = useState(defaultJsonMetadata);
  const [statusMessage, setStatusMessage] = useState('');
  const [isError, setIsError] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [results, setResults] = useState(null);

  // --- Lógica del Canvas ---
  const [canvasSize, setCanvasSize] = useState({ width: 1920, height: 1080 });
  const canvasRef = useRef(null); // Referencia al elemento canvas

  // Helper para limpiar el canvas
  const clearCanvas = () => {
    if (canvasRef.current) {
      const ctx = canvasRef.current.getContext('2d');
      ctx.clearRect(0, 0, canvasSize.width, canvasSize.height);
      ctx.fillStyle = '#FFFFFF'; // Fondo blanco
      ctx.fillRect(0, 0, canvasSize.width, canvasSize.height);
    }
  };

  // --- Efecto para pintar en el Canvas ---
  useEffect(() => {
    if (!results || files.length === 0 || !canvasRef.current) {
      clearCanvas(); // Limpiar si no hay resultados
      return;
    }

    console.log("Pintando resultados en canvas...");
    const ctx = canvasRef.current.getContext('2d');
    
    // Limpiar canvas antes de pintar
    clearCanvas();

    // Crear un Map de los archivos subidos para fácil acceso
    const fileMap = new Map(files.map(file => [file.name, file]));

    // Recorrer los resultados y pintar
    results.forEach(result => {
      const file = fileMap.get(result.filename);
      if (!file) {
        console.warn(`No se encontró el archivo ${result.filename} para pintar.`);
        return;
      }

      // 1. Crear un URL temporal para el archivo
      const url = URL.createObjectURL(file);
      
      // 2. Cargar en un objeto Image
      const img = new Image();
      img.src = url;
      
      img.onload = () => {
        // 3. Pintar en el canvas en las NUEVAS coordenadas
        console.log(`Pintando ${result.filename} en ${result.new_x}, ${result.new_y}`);
        ctx.drawImage(img, result.new_x, result.new_y, result.new_width, result.new_height);
        
        // 4. Limpiar el URL para evitar memory leaks
        URL.revokeObjectURL(url);
      };
      
      img.onerror = () => {
        console.error(`Error al cargar la imagen ${result.filename}`);
        URL.revokeObjectURL(url);
      };
    });

  }, [results, files, canvasSize]); // Se re-ejecuta si cambian los resultados o archivos

  // --- Manejadores de Eventos ---

  const handleFileChange = (e) => {
    setFiles(Array.from(e.target.files)); // Guardar como Array
    setStatusMessage('');
    setResults(null);
    clearCanvas(); // Limpiar canvas al cambiar archivos
  };

  const handleMetadataChange = (e) => {
    setMetadata(e.target.value);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (files.length === 0) {
      setStatusMessage('Por favor, selecciona al menos un archivo.');
      setIsError(true);
      return;
    }

    setIsLoading(true);
    setStatusMessage('Enviando al backend...');
    setIsError(false);
    setResults(null);

    // --- Lógica del Canvas Size ---
    // Intentar leer el tamaño del canvas del JSON antes de enviar
    try {
      const metadataArray = JSON.parse(metadata);
      if (metadataArray.length > 0 && metadataArray[0].canvas_width && metadataArray[0].canvas_height) {
        setCanvasSize({
          width: metadataArray[0].canvas_width,
          height: metadataArray[0].canvas_height
        });
      }
    } catch (parseError) {
      console.warn("No se pudo parsear el JSON de metadata para el tamaño del canvas, se usará el default.");
      // Usar default si el JSON es inválido
      setCanvasSize({ width: 1920, height: 1080 });
    }
    // --- Fin Lógica Canvas Size ---


    const formData = new FormData();
    
    // 1. Adjuntar todos los archivos
    for (let i = 0; i < files.length; i++) {
      formData.append('files', files[i]);
    }

    // 2. Adjuntar el JSON como un string
    formData.append('metadata_json', metadata);

    try {
      const response = await axios.post('http://127.0.0.1:8000/process-images', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      setStatusMessage(`¡Éxito! El backend procesó ${response.data.length} elemento(s).`);
      setIsError(false);
      setResults(response.data); // Guardamos los resultados (esto disparará el useEffect)
      console.log('Respuesta del servidor:', response.data);

    } catch (error) {
      console.error('Error al enviar los datos:', error);
      setIsError(true);
      if (error.response) {
        let errorDetail = error.response.data.detail || "Error desconocido del servidor.";
        if (typeof errorDetail === 'object') {
          errorDetail = JSON.stringify(errorDetail);
        }
        setStatusMessage(`Error del servidor: ${error.response.status} - "${errorDetail}"`);
      } else if (error.request) {
        setStatusMessage('Error de red: No se pudo conectar al backend.');
      } else {
        setStatusMessage(`Error en la petición: ${error.message}`);
      }
      setResults(null);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-900 text-white flex flex-col items-center p-8 font-sans">
      <div className="w-full max-w-6xl"> {/* --- Aumentado el ancho (max-w-6xl) --- */}
        
        <h1 className="text-5xl font-bold text-center mb-8 bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-purple-500">
          FlexSaize Uploader
        </h1>

        {/* --- Contenedor de dos columnas --- */}
        <div className="flex flex-col lg:flex-row gap-8">

          {/* --- Columna Izquierda: Formulario --- */}
          <form onSubmit={handleSubmit} className="bg-gray-800 p-8 rounded-2xl shadow-2xl space-y-8 lg:w-1/2">
            
            <div className="space-y-3">
              <label htmlFor="file-upload" className="text-2xl font-semibold text-gray-100">
                1. Selecciona tus imágenes
              </label>
              <p className="text-gray-400">
                Sube todos los archivos (logo.png, etc.)
              </p>
              <input
                type="file"
                id="file-upload"
                multiple
                onChange={handleFileChange}
                className="block w-full text-sm text-gray-400
                  file:mr-4 file:py-3 file:px-6
                  file:rounded-lg file:border-0
                  file:text-sm file:font-semibold
                  file:bg-purple-600 file:text-purple-50
                  hover:file:bg-purple-700
                  focus:outline-none focus:ring-2 focus:ring-purple-500"
              />
            </div>

            <div className="space-y-3">
              <label htmlFor="metadata-json" className="text-2xl font-semibold text-gray-100">
                2. Pega la metadata (JSON)
              </label>
              <p className="text-gray-400">
                Asegúrate que <code className="bg-gray-700 px-1.5 py-0.5 rounded-md text-purple-300">filename</code> coincida.
              </p>
              <textarea
                id="metadata-json"
                rows={15}
                value={metadata}
                onChange={handleMetadataChange}
                className="w-full p-4 bg-gray-900 border-2 border-gray-700 rounded-lg text-gray-200 font-mono text-sm
                  focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                spellCheck="false"
              />
            </div>

            <div>
              <button
                type="submit"
                disabled={isLoading}
                className={`w-full py-4 px-8 text-xl font-bold rounded-lg transition-all duration-300
                  ${isLoading 
                    ? 'bg-gray-600 cursor-wait' 
                    : 'bg-gradient-to-r from-blue-500 to-purple-600 hover:from-blue-600 hover:to-purple-700 focus:outline-none focus:ring-4 focus:ring-purple-300 shadow-lg'
                  }`}
              >
                {isLoading ? 'Procesando...' : 'Enviar y Dibujar'}
              </button>
            </div>

            {statusMessage && (
              <div className={`p-4 rounded-lg text-center font-medium ${isError ? 'bg-red-800 text-red-100' : 'bg-green-800 text-green-100'}`}>
                {statusMessage}
              </div>
            )}
          </form>

          {/* --- Columna Derecha: Canvas y Resultados --- */}
          <div className="lg:w-1/2 space-y-8">
            
            {/* --- Sección de Canvas --- */}
            <div className="bg-gray-800 p-8 rounded-2xl shadow-2xl space-y-4">
              <h3 className="text-2xl font-semibold text-gray-100">Resultado Visual:</h3>
              <div className="w-full overflow-auto border-2 border-gray-700 rounded-lg">
                <canvas
                  ref={canvasRef}
                  width={canvasSize.width}
                  height={canvasSize.height}
                  className="bg-white max-w-none" // max-w-none es importante para que el canvas no se encoja
                />
              </div>
              <p className="text-gray-400 text-sm">
                Mostrando un canvas de {canvasSize.width}x{canvasSize.height}px. 
                (El canvas puede tener scroll si es más grande que el contenedor).
              </p>
            </div>

            {/* --- Sección de JSON de Salida --- */}
            {results && (
              <div className="bg-gray-800 p-8 rounded-2xl shadow-2xl space-y-4">
                <h3 className="text-2xl font-semibold text-gray-100">Respuesta (JSON):</h3>
                <pre className="w-full p-4 bg-gray-950 border-2 border-gray-700 rounded-lg text-green-300 font-mono text-sm overflow-x-auto">
                  {JSON.stringify(results, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;