import { useState } from 'react';
import axios from 'axios';
import { useNavigate } from 'react-router-dom'; // ¡Importante!
import { API_URL } from '../constants/api.js';
import { defaultJsonMetadata } from '../constants/metadata.js';

// Este componente es BÁSICAMENTE la mitad de tu App.jsx original
export default function UploadPage() {
    const [files, setFiles] = useState([]);
    const [metadata, setMetadata] = useState(defaultJsonMetadata);
    const [statusMessage, setStatusMessage] = useState('');
    const [isError, setIsError] = useState(false);
    const [isLoading, setIsLoading] = useState(false);

    const navigate = useNavigate(); // Hook para navegar

    const handleFileChange = (e) => {
        setFiles(Array.from(e.target.files));
        setStatusMessage('');
    };

    const handleMetadataChange = (e) => {
        setMetadata(e.target.value);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (files.length === 0) {
            // (Misma lógica de validación)
            setStatusMessage('Por favor, selecciona al menos un archivo.');
            setIsError(true);
            return;
        }

        setIsLoading(true);
        setStatusMessage('Enviando al backend...');
        setIsError(false);

        // (Misma lógica de FormData)
        const formData = new FormData();
        for (let i = 0; i < files.length; i++) {
            formData.append('files', files[i]);
        }
        formData.append('metadata_json', metadata);

        try {
            const response = await axios.post(API_URL, formData, {
                headers: { 'Content-Type': 'multipart/form-data' },
            });

            console.log('Respuesta del servidor:', response.data);

            // --- ¡AQUÍ ESTÁ LA MAGIA! ---
            // En lugar de guardar en el estado, pasamos los datos a la nueva ruta.
            navigate('/resultado', {
                state: {
                    results: response.data,
                    files: files, // Pasamos los archivos también
                    metadata: JSON.parse(metadata) // Pasamos la metadata parseada
                }
            });
            // --- FIN DE LA MAGIA ---

        } catch (error) {
            // (Misma lógica de manejo de errores)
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
        } finally {
            setIsLoading(false);
        }
    };

    return (
        // Copiamos y pegamos TODO el JSX de <div className="min-h-screen...">
        // PERO SÓLO la columna izquierda (el <form>)
        <div className="min-h-screen bg-gray-900 text-white flex flex-col items-center p-8 font-sans">
            <div className="w-full max-w-3xl"> {/* Lo hice de una sola columna (max-w-3xl) */}

                <h1 className="text-5xl font-bold text-center mb-8 bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-purple-500">
                    FlexSaize Uploader
                </h1>

                {/* --- Columna Izquierda: Formulario --- */}
                <form onSubmit={handleSubmit} className="bg-gray-800 p-8 rounded-2xl shadow-2xl space-y-8">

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
                            {isLoading ? 'Procesando...' : 'Generar Resultado'}
                        </button>
                    </div>

                    {statusMessage && (
                        <div className={`p-4 rounded-lg text-center font-medium ${isError ? 'bg-red-800 text-red-100' : 'bg-green-800 text-green-100'}`}>
                            {statusMessage}
                        </div>
                    )}
                </form>
            </div>
        </div>
    );
}