// auth.js - Autenticação JWT com envio do token no header Authorization.
(() => {
    "use strict";

    const TOKEN_KEY = "access_token";
    const USER_KEY = "user_data";

    const getToken = () => localStorage.getItem(TOKEN_KEY);
    const setToken = (token) => localStorage.setItem(TOKEN_KEY, token);
    const clearToken = () => localStorage.removeItem(TOKEN_KEY);

    const getUser = () => {
        try {
            const raw = localStorage.getItem(USER_KEY);
            return raw ? JSON.parse(raw) : null;
        } catch {
            localStorage.removeItem(USER_KEY);
            return null;
        }
    };
    const setUser = (user) => localStorage.setItem(USER_KEY, JSON.stringify(user));
    const clearUser = () => localStorage.removeItem(USER_KEY);

    const parseResponse = async (response) => {
        try {
            const data = await response.json();
            if (data && typeof data === "object") data._status = response.status;
            return data;
        } catch {
            return { success: false, _status: response.status,
                     message: "Resposta inválida do servidor." };
        }
    };

    const authFetch = async (url, options = {}) => {
        const token = getToken();
        const headers = {
            "Content-Type": "application/json",
            ...options.headers
        };
        if (token) headers.Authorization = `Bearer ${token}`;

        const response = await fetch(url, { ...options, headers });
        if (response.status === 401) {
            clearToken();
            clearUser();
            if (!window.location.pathname.includes("/login")) {
                window.location.href = "/login?redirect=" + encodeURIComponent(
                    window.location.pathname + window.location.search
                );
            }
            throw new Error("Sessão expirada. Entre novamente.");
        }
        return parseResponse(response);
    };

    const login = async (email, senha) => {
        const response = await fetch("/api/auth/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, senha })
        });
        const data = await parseResponse(response);
        if (!response.ok || !data.success) {
            throw new Error(data.message || "Não foi possível entrar.");
        }
        setToken(data.data.access_token);
        setUser(data.data.usuario);
        return data.data;
    };

    const register = async (nome, email, senha, telefone, cpfCnpj) => {
        const response = await fetch("/api/auth/registro", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ nome, email, senha, telefone, cpf_cnpj: cpfCnpj })
        });
        const data = await parseResponse(response);
        if (!response.ok || !data.success) {
            throw new Error(data.message || "Não foi possível concluir o cadastro.");
        }
        return data;
    };

    const logout = async () => {
        const token = getToken();
        try {
            if (token) {
                await fetch("/api/auth/logout", {
                    method: "POST",
                    headers: { Authorization: `Bearer ${token}` }
                });
            }
        } catch (error) {
            console.warn("Não foi possível confirmar a revogação do token:", error);
        } finally {
            clearToken();
            clearUser();
            window.location.href = "/";
        }
    };

    const isAuthenticated = () => Boolean(getToken());

    window.Auth = {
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
