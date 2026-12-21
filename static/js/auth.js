// auth.js // ============================================================= // InNovaEcom | Auth Frontend (JWT ONLY) // InNovaIdeia Mode | Produção // =============================================================

const Auth = (() => { const TOKEN_KEY = 'access_token';

// ============================= // TOKEN STORAGE // ============================= const getToken = () => localStorage.getItem(TOKEN_KEY); const setToken = (token) => localStorage.setItem(TOKEN_KEY, token); const clearToken = () => localStorage.removeItem(TOKEN_KEY);

// ============================= // FETCH WRAPPER // ============================= const authFetch = async (url, options = {}) => { const headers = options.headers || {};

const token = getToken();
if (token) {
  headers['Authorization'] = `Bearer ${token}`;
}

headers['Content-Type'] = 'application/json';

const response = await fetch(url, {
  ...options,
  headers,
});

if (response.status === 401) {
  clearToken();
  redirectToLogin();
  throw new Error('Não autenticado');
}

return response.json();

};

// ============================= // LOGIN / LOGOUT // ============================= const login = async (email, senha) => { const response = await fetch('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, senha }), });

const data = await response.json();

if (!data.sucesso) {
  throw new Error(data.mensagem || 'Falha no login');
}

setToken(data.dados.access_token);
return data;

};

const logout = () => { clearToken(); redirectToLogin(); };

// ============================= // PROTEÇÃO DE PÁGINAS // ============================= const isAuthenticated = () => !!getToken();

const protectPage = () => { if (!isAuthenticated()) { redirectToLogin(); } };

const redirectToLogin = () => { if (!window.location.pathname.includes('login')) { window.location.href = '/login'; } };

return { authFetch, login, logout, protectPage, isAuthenticated, }; })();

// ============================================================= // AUTO PROTECT (opcional) // ============================================================= // Em páginas privadas, chame: // Auth.protectPage();