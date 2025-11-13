import React from 'react';
import { Routes, Route } from 'react-router-dom';
import UploadPage from './pages/UploadPage.jsx'; 
import ResultPage from './pages/ResultPage.jsx'; 


function App() {
  return (
    <Routes>
      {/* Ruta Raíz: Muestra el formulario de subida */}
      <Route path="/" element={<UploadPage />} />
      
      {/* Ruta de Resultado: Muestra el canvas con los resultados */}
      <Route path="/resultado" element={<ResultPage />} />
    </Routes>
  );
}

export default App;
