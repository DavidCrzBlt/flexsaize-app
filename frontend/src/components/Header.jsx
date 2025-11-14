import logo from '../assets/logo_flexsaize.png';


import { Outlet, Link } from 'react-router-dom';


export default function Header() {
    return (
        // 2. Este DIV ahora controla el layout de TODA la página
        <div className="w-full flex items-center justify-center h-20 px-4 mb-4">
            <Link to="/" className="flex items-center gap-3">
                <img src={logo} alt="Flexsaize Logo" className="h-16 w-auto" />
            </Link>
        </div>
    );
}