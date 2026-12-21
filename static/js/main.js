// static/js/main.js - Versão unificada
class InNovaEcomApp {
    constructor() {
        this.apiBase = '/api';
        this.token = localStorage.getItem('token');
        this.cart = JSON.parse(localStorage.getItem('cart')) || [];
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.loadCartCount();
        this.checkAuth();
        this.loadCategories();
    }
    
    setupEventListeners() {
        // Search
        const searchForm = document.getElementById('searchForm');
        if (searchForm) {
            searchForm.addEventListener('submit', (e) => this.handleSearch(e));
        }
        
        // Theme toggle
        const themeToggle = document.getElementById('themeToggle');
        if (themeToggle) {
            themeToggle.addEventListener('click', () => this.toggleTheme());
        }
        
        // Cart modal
        const cartModal = document.getElementById('cartModal');
        if (cartModal) {
            cartModal.addEventListener('show.bs.modal', () => this.loadCartModal());
        }
    }
    
    async handleSearch(e) {
        e.preventDefault();
        const input = document.getElementById('searchInput');
        if (input && input.value.trim()) {
            window.location.href = `/produtos?q=${encodeURIComponent(input.value.trim())}`;
        }
    }
    
    toggleTheme() {
        const currentTheme = document.documentElement.getAttribute('data-bs-theme');
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
        
        document.documentElement.setAttribute('data-bs-theme', newTheme);
        localStorage.setItem('theme', newTheme);
        
        const icon = document.getElementById('themeIcon');
        if (icon) {
            icon.className = newTheme === 'dark' ? 'fa-solid fa-sun' : 'fa-solid fa-moon';
        }
    }
    
    async loadCartCount() {
        try {
            const response = await fetch(`${this.apiBase}/carrinho/completo`, {
                headers: this.token ? { 'Authorization': `Bearer ${this.token}` } : {}
            });
            
            if (response.ok) {
                const data = await response.json();
                const count = data.total_itens || 0;
                this.updateCartBadge(count);
            }
        } catch (error) {
            console.error('Erro ao carregar carrinho:', error);
            // Usar localStorage como fallback
            const count = this.cart.reduce((sum, item) => sum + item.quantity, 0);
            this.updateCartBadge(count);
        }
    }
    
    updateCartBadge(count) {
        const badges = document.querySelectorAll('.cart-count, #cartBadge');
        badges.forEach(badge => {
            badge.textContent = count;
            badge.style.display = count > 0 ? 'inline-block' : 'none';
        });
    }
    // Adicione este método após o método init() na classe InNovaEcomApp
async login(email, senha) {
    try {
        const response = await fetch(`${this.apiBase}/auth/login`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                email: email,
                senha: senha
            })
        });

        const data = await response.json();

        if (data.success) {
            // Salvar token no localStorage
            this.token = data.token;
            localStorage.setItem('token', data.token);
            localStorage.setItem('user', JSON.stringify(data.user));
            
            // Atualizar UI
            this.updateAuthUI(data.user);
            this.showToast('Login realizado com sucesso!', 'success');
            
            // Redirecionar após breve delay
            setTimeout(() => {
                // Verificar se há URL de redirecionamento
                const urlParams = new URLSearchParams(window.location.search);
                const redirect = urlParams.get('redirect') || '/';
                window.location.href = redirect;
            }, 1000);
            
            return true;
        } else {
            this.showToast(data.message || 'Email ou senha incorretos', 'error');
            return false;
        }
        
    } catch (error) {
        console.error('Erro no login:', error);
        this.showToast('Erro de conexão. Tente novamente.', 'error');
        return false;
    }
}

// Adicione também este método (opcional, para registro)
async register(nome, email, senha) {
    try {
        const response = await fetch(`${this.apiBase}/auth/registro`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                nome: nome,
                email: email,
                senha: senha
            })
        });

        const data = await response.json();

        if (data.success) {
            this.showToast('Cadastro realizado com sucesso! Faça login.', 'success');
            setTimeout(() => {
                window.location.href = '/login';
            }, 2000);
            return true;
        } else {
            this.showToast('Erro: ' + data.message, 'error');
            return false;
        }
    } catch (error) {
        console.error('Erro:', error);
        this.showToast('Erro de conexão', 'error');
        return false;
    }
}
    
    async loadCartModal() {
        const container = document.getElementById('cartItemsContainer');
        const totalEl = document.getElementById('cartTotal');
        const countEl = document.getElementById('cartItemsCount');
        const checkoutBtn = document.getElementById('checkoutBtn');
        
        try {
            const response = await fetch(`${this.apiBase}/carrinho/completo`, {
                headers: this.token ? { 'Authorization': `Bearer ${this.token}` } : {}
            });
            
            if (response.ok) {
                const data = await response.json();
                
                if (data.carrinho && data.carrinho.length > 0) {
                    let html = '';
                    data.carrinho.forEach(item => {
                        html += `
                            <div class="d-flex align-items-center mb-3">
                                <img src="https://picsum.photos/60/60?random=${item.produto_id}" 
                                     class="rounded me-3" 
                                     alt="${item.nome}">
                                <div class="flex-grow-1">
                                    <h6 class="mb-0">${item.nome}</h6>
                                    <small class="text-muted">Qtd: ${item.quantidade}</small>
                                </div>
                                <div class="text-end">
                                    <p class="mb-0 fw-bold">R$ ${item.subtotal.toFixed(2).replace('.', ',')}</p>
                                    <button class="btn btn-sm btn-danger" onclick="app.removeFromCart(${item.id})">
                                        <i class="fa-solid fa-trash"></i>
                                    </button>
                                </div>
                            </div>
                        `;
                    });
                    
                    container.innerHTML = html;
                    totalEl.textContent = `R$ ${data.total_valor.toFixed(2).replace('.', ',')}`;
                    countEl.textContent = `${data.total_itens} itens`;
                    checkoutBtn.disabled = false;
                } else {
                    container.innerHTML = `
                        <div class="text-center py-5">
                            <i class="fa-solid fa-cart-shopping fa-3x text-muted mb-3"></i>
                            <p class="text-muted">Seu carrinho está vazio</p>
                        </div>
                    `;
                    totalEl.textContent = 'R$ 0,00';
                    countEl.textContent = '0 itens';
                    checkoutBtn.disabled = true;
                }
            }
        } catch (error) {
            console.error('Erro ao carregar carrinho modal:', error);
            container.innerHTML = '<p class="text-danger">Erro ao carregar carrinho</p>';
        }
    }
    
    async removeFromCart(itemId) {
        try {
            const response = await fetch(`${this.apiBase}/carrinho/${itemId}`, {
                method: 'DELETE',
                headers: this.token ? { 'Authorization': `Bearer ${this.token}` } : {}
            });
            
            if (response.ok) {
                this.loadCartModal();
                this.loadCartCount();
            }
        } catch (error) {
            console.error('Erro ao remover item:', error);
            alert('Erro ao remover item do carrinho');
        }
    }
    
    async checkAuth() {
        if (this.token) {
            try {
                const response = await fetch(`${this.apiBase}/usuario/me`, {
                    headers: { 'Authorization': `Bearer ${this.token}` }
                });
                
                if (response.ok) {
                    const data = await response.json();
                    this.updateAuthUI(data.usuario);
                } else {
                    localStorage.removeItem('token');
                    this.token = null;
                    this.updateAuthUI(null);
                }
            } catch (error) {
                console.error('Erro ao verificar autenticação:', error);
            }
        }
    }
    
    updateAuthUI(user) {
    const userMenu = document.getElementById('userMenu');
    const accountDropdown = document.getElementById('accountDropdown');
    
    if (userMenu && user) {
        // Atualizar o texto do menu de usuário
        const userText = userMenu.querySelector('.fa-user')?.nextSibling;
        if (userText) {
            userText.textContent = ` ${user.nome.split(' ')[0]}`;
        }
    }
    
    if (accountDropdown) {
        if (user) {
            accountDropdown.innerHTML = `
                <li><h6 class="dropdown-header">Olá, ${user.nome}</h6></li>
                <li><a class="dropdown-item" href="/minha-conta">
                    <i class="fa-solid fa-user-gear me-2"></i>Minha Conta</a></li>
                <li><a class="dropdown-item" href="/meus-pedidos">
                    <i class="fa-solid fa-receipt me-2"></i>Meus Pedidos</a></li>
                <li><a class="dropdown-item" href="/enderecos">
                    <i class="fa-solid fa-location-dot me-2"></i>Endereços</a></li>
                <li><hr class="dropdown-divider"></li>
                <li><a class="dropdown-item text-danger" href="#" onclick="app.logout()">
                    <i class="fa-solid fa-right-from-bracket me-2"></i>Sair</a></li>
            `;
        } else {
            accountDropdown.innerHTML = `
                <li><a class="dropdown-item" href="/login">
                    <i class="fa-solid fa-right-to-bracket me-2"></i>Entrar</a></li>
                <li><a class="dropdown-item" href="/cadastro">
                    <i class="fa-solid fa-user-plus me-2"></i>Criar Conta</a></li>
            `;
        }
    }
}
    
    async logout() {
        localStorage.removeItem('token');
        this.token = null;
        this.updateAuthUI(null);
        window.location.href = '/';
    }
    
    async loadCategories() {
        try {
            const response = await fetch(`${this.apiBase}/categorias`);
            const data = await response.json();
            
            if (data.categorias) {
                this.updateCategoriesUI(data.categorias);
            }
        } catch (error) {
            console.error('Erro ao carregar categorias:', error);
        }
    }
    
    updateCategoriesUI(categories) {
        // Navbar dropdown
        const dropdown = document.getElementById('categoriesDropdown');
        if (dropdown) {
            let html = '';
            categories.slice(0, 8).forEach(cat => {
                html += `
                    <li><a class="dropdown-item" href="/produtos?categoria=${cat.id}">
                        ${cat.nome}
                    </a></li>
                `;
            });
            dropdown.innerHTML = html;
        }
        
        // Footer categories
        const footer = document.getElementById('footerCategories');
        if (footer) {
            let html = '';
            categories.slice(0, 5).forEach(cat => {
                html += `
                    <li class="mb-2">
                        <a href="/produtos?categoria=${cat.id}" class="text-light text-decoration-none">
                            ${cat.nome}
                        </a>
                    </li>
                `;
            });
            footer.innerHTML = html;
        }
    }
    
    // Métodos utilitários
    showToast(message, type = 'info') {
        const toast = document.createElement('div');
        toast.className = `toast align-items-center text-white bg-${type} border-0`;
        toast.setAttribute('role', 'alert');
        toast.setAttribute('aria-live', 'assertive');
        toast.setAttribute('aria-atomic', 'true');
        
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">
                    ${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        `;
        
        const container = document.getElementById('toast-container') || this.createToastContainer();
        container.appendChild(toast);
        
        const bsToast = new bootstrap.Toast(toast);
        bsToast.show();
        
        setTimeout(() => toast.remove(), 5000);
    }
    
    createToastContainer() {
        const container = document.createElement('div');
        container.id = 'toast-container';
        container.style.position = 'fixed';
        container.style.top = '20px';
        container.style.right = '20px';
        container.style.zIndex = '1060';
        document.body.appendChild(container);
        return container;
    }
}

// Inicializar app global
document.addEventListener('DOMContentLoaded', () => {
    window.app = new InNovaEcomApp();
});