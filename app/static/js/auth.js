// auth.js - Módulo de autenticação JWT
// =============================================================
const Auth = (() => {
    const TOKEN_KEY = 'access_token';
    const USER_KEY = 'user_data';

    const getToken = () => localStorage.getItem(TOKEN_KEY);
    const setToken = (token) => localStorage.setItem(TOKEN_KEY, token);
    const clearToken = () => localStorage.removeItem(TOKEN_KEY);

    const getUser = () => {
        const data = localStorage.getItem(USER_KEY);
        return data ? JSON.parse(data) : null;
    };
    const setUser = (user) => localStorage.setItem(USER_KEY, JSON.stringify(user));
    const clearUser = () => localStorage.removeItem(USER_KEY);

    const authFetch = async (url, options = {}) => {
        const token = getToken();
        const headers = {
            'Content-Type': 'application/json',
            ...options.headers
        };
        if (token) {
            headers['Authorization'] = `Bearer ${token}`;
        }
        const response = await fetch(url, { ...options, headers });
        if (response.status === 401) {
            clearToken();
            clearUser();
            if (!window.location.pathname.includes('/login')) {
                window.location.href = '/login?redirect=' + encodeURIComponent(window.location.pathname);
            }
            throw new Error('Não autenticado');
        }
        return response.json();
    };

    const login = async (email, senha) => {
    const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, senha })
    });
    const data = await response.json();
    if (!data.success) throw new Error(data.message || 'Credenciais inválidas');
    setToken(data.data.access_token);
    setUser(data.data.usuario);
    return data.data;
};

    const register = async (nome, email, senha) => {
        const response = await fetch('/api/auth/registro', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ nome, email, senha })
        });
        const data = await response.json();
        if (!data.success) throw new Error(data.message || 'Erro no cadastro');
        return data;
    };

    const logout = () => {
        clearToken();
        clearUser();
        window.location.href = '/';
    };

    const isAuthenticated = () => !!getToken();

    return {
        getToken,
        setToken,
        clearToken,
        getUser,
        setUser,
        clearUser,
        authFetch,
        login,
        register,
        logout,
        isAuthenticated
    };
})();

window.Auth = Auth;