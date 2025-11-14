import React from 'react';
import { Routes, Route } from 'react-router-dom';
import AppLayout from './components/AppLayout.jsx'; // 1. Importamos el layout
import UploadPage from './pages/UploadPage.jsx'; 
import ResultPage from './pages/ResultPage.jsx'; 


function App() {
  return (
    <Routes>
      {/* 2. Creamos una "Ruta Contenedora" que usa el Layout */}
      <Route element={<AppLayout />}>
        
        {/* 3. Nuestras páginas ahora son "hijas" de ese layout */}
        <Route path="/" element={<UploadPage />} />
        <Route path="/resultado" element={<ResultPage />} />

      </Route>
    </Routes>
  );
}

export default App;
