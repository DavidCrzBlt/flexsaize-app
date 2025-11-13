import { useRef, useEffect, useState } from 'react';
import { useLocation, Link } from 'react-router-dom'; // ¡Importantes!

// Este componente es la OTRA mitad de tu App.jsx
export default function ResultPage() {
    const canvasRef = useRef(null);
    const location = useLocation(); // Hook para leer los datos pasados

    // Sacamos los datos que nos mandó la página anterior
    const { results, files, metadata } = location.state || {};

    // El tamaño del canvas lo sacamos de la metadata
    const [canvasSize, setCanvasSize] = useState(() => {
        if (metadata && metadata.length > 0 && metadata[0].canvas_width && metadata[0].canvas_height) {
            return { width: metadata[0].canvas_width, height: metadata[0].canvas_height };
        }
        return { width: 1920, height: 1080 }; // Default
    });

    // Helper para limpiar el canvas (idéntico)
    const clearCanvas = () => {
        if (canvasRef.current) {
            const ctx = canvasRef.current.getContext('2d');
            ctx.clearRect(0, 0, canvasSize.width, canvasSize.height);
            ctx.fillStyle = '#FFFFFF';
            ctx.fillRect(0, 0, canvasSize.width, canvasSize.height);
        }
    };

    // El useEffect para pintar, (idéntico)
    useEffect(() => {
        if (!results || !files || files.length === 0 || !canvasRef.current) {
            clearCanvas();
            return;
        }

        console.log("Pintando resultados en canvas...");
        const ctx = canvasRef.current.getContext('2d');
        clearCanvas();

        const fileMap = new Map(files.map(file => [file.name, file]));

        results.forEach(result => {
            const file = fileMap.get(result.filename);
            if (!file) {
                console.warn(`No se encontró el archivo ${result.filename} para pintar.`);
                return;
            }
            const url = URL.createObjectURL(file);
            const img = new Image();
            img.src = url;
            img.onload = () => {
                console.log(`Pintando ${result.filename} en ${result.new_x}, ${result.new_y}`);
                ctx.drawImage(img, result.new_x, result.new_y, result.new_width, result.new_height);
                URL.revokeObjectURL(url);
            };
            img.onerror = () => {
                console.error(`Error al cargar la imagen ${result.filename}`);
                URL.revokeObjectURL(url);
            };
        });

    }, [results, files, canvasSize]); // Dependencias

    // Si alguien llega a esta página directo sin datos, mostramos un error
    if (!results) {
        return (
            <div className="min-h-screen bg-gray-900 text-white flex flex-col items-center justify-center p-8 font-sans">
                <h1 className="text-3xl font-bold text-center mb-4">No hay datos que mostrar</h1>
                <p className="text-gray-400 mb-8">Parece que llegaste aquí directamente.</p>
                <Link
                    to="/"
                    className="py-3 px-6 text-lg font-bold rounded-lg bg-gradient-to-r from-blue-500 to-purple-600 hover:from-blue-600 hover:to-purple-700"
                >
                    Volver al inicio
                </Link>
            </div>
        )
    }

    // Copiamos y pegamos el JSX de la columna derecha
    return (
        <div className="min-h-screen bg-gray-900 text-white flex flex-col items-center p-8 font-sans">
            <div className="w-full max-w-6xl space-y-8">

                <div className="flex justify-between items-center">
                    <h1 className="text-5xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-purple-500">
                        Resultado Generado
                    </h1>
                    <Link
                        to="/"
                        className="py-3 px-6 text-lg font-bold rounded-lg bg-gradient-to-r from-blue-500 to-purple-600 hover:from-blue-600 hover:to-purple-700"
                    >
                        ← Volver
                    </Link>
                </div>

                {/* --- Sección de Canvas --- */}
                <div className="bg-gray-800 p-8 rounded-2xl shadow-2xl space-y-4">
                    <h3 className="text-2xl font-semibold text-gray-100">Resultado Visual:</h3>
                    <div className="w-full overflow-auto border-2 border-gray-700 rounded-lg">
                        <canvas
                            ref={canvasRef}
                            width={canvasSize.width}
                            height={canvasSize.height}
                            className="bg-white max-w-none"
                        />
                    </div>
                    <p className="text-gray-400 text-sm">
                        Mostrando un canvas de {canvasSize.width}x{canvasSize.height}px.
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
    );
}