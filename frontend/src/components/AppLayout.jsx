import { Outlet, Link } from 'react-router-dom';
// 1. Importamos el logo
import logo from '../assets/logo_flexsaize.png';

export default function AppLayout() {
    return (
        // 2. Este DIV ahora controla el layout de TODA la página
        <div className="min-h-screen bg-BrandBlue text-white flex flex-col items-center p-8 font-sans">

            
            {/* 4. El "hueco" para las páginas */}
            <main className="w-full max-w-6xl mx-auto flex flex-col items-center">
                <Outlet />
            </main>

        </div>
    );
}