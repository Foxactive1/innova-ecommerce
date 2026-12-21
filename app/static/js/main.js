// main.js - Aplicação principal InNovaEcom
// =============================================================
class InNovaEcomApp {
    constructor() {
        this.apiBase = '/api';
        this.token = Auth.getToken();
        this.user = Auth.getUser();
        this.cart = null; // Será vinculado depois
        this.init();
    }

    init() {
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.onDomReady());
        } else {
            this.onDomReady();
        }
    }

    onDomReady() {
        this.setupEventListeners();
        this.loadCartCount();
        this.checkAuth();
        this.loadCategories();

        // Se estiver na página de produtos, carregar automaticamente
        if (document.getElementById('productsContainer')) {
            const urlParams = new URLSearchParams(window.location.search);
            this.loadProducts(urlParams.get('categoria') || '', urlParams.get('q') || '');
        }
    }

    setupEventListeners() {
        const searchForm = document.getElementById('searchForm');
        if (searchForm) {
            searchForm.addEventListener('submit', (e) => {
                e.preventDefault();
                const input = document.getElementById('searchInput');
                if (input && input.value.trim()) {
                    window.location.href = `/produtos?q=${encodeURIComponent(input.value.trim())}`;
                }
            });
        }

        document.addEventListener('cartUpdated', (e) => this.updateCartBadge(e.detail.count));

        const cartModal = document.getElementById('cartModal');
        if (cartModal) cartModal.addEventListener('show.bs.modal', () => this.loadCartModal());

        // Filtros na página de produtos
        const categoryFilter = document.getElementById('categoryFilter');
        if (categoryFilter) {
            categoryFilter.addEventListener('change', (e) => this.loadProducts(e.target.value));
        }
        const searchBtn = document.getElementById('searchBtn');
        if (searchBtn) {
            searchBtn.addEventListener('click', () => {
                const cat = document.getElementById('categoryFilter')?.value || '';
                const term = document.getElementById('searchInput')?.value || '';
                this.loadProducts(cat, term);
            });
        }
    }

    // ==================== CARRINHO ====================
    loadCartCount() {
        const count = window.cart ? window.cart.getTotalItems() : 0;
        this.updateCartBadge(count);
    }

    updateCartBadge(count) {
        const badges = document.querySelectorAll('.cart-count, #cartBadge');
        badges.forEach(el => {
            el.textContent = count;
            el.style.display = count > 0 ? 'inline-block' : 'none';
        });
    }

    async loadCartModal() {
        const container = document.getElementById('cartItemsContainer');
        const totalEl = document.getElementById('cartTotal');
        const countEl = document.getElementById('cartItemsCount');
        const checkoutBtn = document.getElementById('checkoutBtn');
        if (!container) return;

        const cart = window.cart;
        if (!cart) return;

        const items = cart.cartItems;
        const total = items.reduce((sum, i) => sum + (i.preco * i.quantity), 0);
        const totalItens = cart.getTotalItems();

        if (items.length === 0) {
            container.innerHTML = `<div class="text-center py-5"><i class="fa-solid fa-cart-shopping fa-3x text-muted mb-3"></i><p class="text-muted">Carrinho vazio</p></div>`;
            totalEl.textContent = 'R$ 0,00';
            countEl.textContent = '0 itens';
            if (checkoutBtn) checkoutBtn.disabled = true;
            return;
        }

        let html = '';
        items.forEach(item => {
            const subtotal = item.preco * item.quantity;
            html += `
                <div class="d-flex align-items-center mb-3">
                    <img src="${item.imagem_url || 'https://picsum.photos/60/60?random=' + item.id}" class="rounded me-3" width="60" alt="${item.nome}">
                    <div class="flex-grow-1">
                        <h6 class="mb-0">${item.nome}</h6>
                        <small class="text-muted">Qtd: ${item.quantity}</small>
                    </div>
                    <div class="text-end">
                        <p class="mb-0 fw-bold">R$ ${subtotal.toFixed(2).replace('.', ',')}</p>
                        <button class="btn btn-sm btn-danger" onclick="window.cart.removeItem('${item.id}')"><i class="fa-solid fa-trash"></i></button>
                    </div>
                </div>`;
        });
        container.innerHTML = html;
        totalEl.textContent = `R$ ${total.toFixed(2).replace('.', ',')}`;
        countEl.textContent = `${totalItens} itens`;
        if (checkoutBtn) checkoutBtn.disabled = false;
    }

    // ==================== AUTENTICAÇÃO ====================
    async checkAuth() {
        if (Auth.isAuthenticated()) {
            try {
                const data = await Auth.authFetch(`${this.apiBase}/usuario/perfil`);
                this.user = data.data;
                Auth.setUser(data.data);
                this.updateAuthUI(data.data);
            } catch {
                Auth.logout();
                this.updateAuthUI(null);
            }
        } else {
            this.updateAuthUI(null);
        }
    }

    updateAuthUI(user) {
        const accountDropdown = document.getElementById('accountDropdown');
        if (!accountDropdown) return;
        if (user) {
            const primeiroNome = user.nome ? user.nome.split(' ')[0] : 'Usuário';
            accountDropdown.innerHTML = `
                <li><h6 class="dropdown-header">Olá, ${primeiroNome}</h6></li>
                <li><a class="dropdown-item" href="/minha-conta"><i class="fa-solid fa-user-gear me-2"></i>Minha Conta</a></li>
                <li><a class="dropdown-item" href="/meus-pedidos"><i class="fa-solid fa-receipt me-2"></i>Meus Pedidos</a></li>
                <li><a class="dropdown-item" href="/enderecos"><i class="fa-solid fa-location-dot me-2"></i>Endereços</a></li>
                <li><hr class="dropdown-divider"></li>
                <li><a class="dropdown-item text-danger" href="#" onclick="Auth.logout()"><i class="fa-solid fa-right-from-bracket me-2"></i>Sair</a></li>`;
        } else {
            accountDropdown.innerHTML = `
                <li><a class="dropdown-item" href="/login"><i class="fa-solid fa-right-to-bracket me-2"></i>Entrar</a></li>
                <li><a class="dropdown-item" href="/cadastro"><i class="fa-solid fa-user-plus me-2"></i>Criar Conta</a></li>`;
        }
    }

    async login(email, senha) {
    try {
        const result = await Auth.login(email, senha);
        this.token = result.access_token;
        this.user = result.usuario;
        this.updateAuthUI(this.user);
        this.showToast('Login realizado!', 'success');
        setTimeout(() => window.location.href = '/', 1000);
        return true;
    } catch (error) {
        this.showToast(error.message, 'error');
        return false;
    }
}

    async register(nome, email, senha) {
        try {
            await Auth.register(nome, email, senha);
            this.showToast('Cadastro realizado! Faça login.', 'success');
            setTimeout(() => window.location.href = '/login', 2000);
            return true;
        } catch (error) {
            this.showToast(error.message, 'error');
            return false;
        }
    }

    // ==================== CATEGORIAS ====================
    async loadCategories() {
        try {
            const response = await fetch(`${this.apiBase}/categorias/`);
            const data = await response.json();
            if (data.success) this.updateCategoriesUI(data.data);
        } catch (error) {
            console.error('Erro ao carregar categorias:', error);
        }
    }

    updateCategoriesUI(categories) {
        const dropdown = document.getElementById('categoriesDropdown');
        if (dropdown) {
            dropdown.innerHTML = categories.slice(0, 8).map(c => `<li><a class="dropdown-item" href="/produtos?categoria=${c.id}">${c.nome}</a></li>`).join('');
        }
        const footer = document.getElementById('footerCategories');
        if (footer) {
            footer.innerHTML = categories.slice(0, 5).map(c => `<li class="mb-2"><a href="/produtos?categoria=${c.id}" class="text-light text-decoration-none">${c.nome}</a></li>`).join('');
        }
        const filterSelect = document.getElementById('categoryFilter');
        if (filterSelect) {
            let options = '<option value="">Todas categorias</option>';
            categories.forEach(c => options += `<option value="${c.id}">${c.nome}</option>`);
            filterSelect.innerHTML = options;
            // Manter seleção via URL
            const urlParams = new URLSearchParams(window.location.search);
            const catId = urlParams.get('categoria');
            if (catId) filterSelect.value = catId;
        }
    }

    // ==================== PRODUTOS ====================
    async loadProducts(categoriaId = '', termo = '') {
        const container = document.getElementById('productsContainer');
        if (!container) return;
        container.innerHTML = `<div class="col-12 text-center py-5"><div class="spinner-border text-primary"></div></div>`;

        let url = `${this.apiBase}/produtos/`;
        const params = new URLSearchParams();
        if (categoriaId) params.append('categoria', categoriaId);
        if (termo) params.append('q', termo);
        if (params.toString()) url += '?' + params.toString();

        try {
            const response = await fetch(url);
            const data = await response.json();
            let produtos = data.success ? (data.data?.produtos || []) : (data.produtos || []);
            this.renderProducts(produtos);
        } catch (error) {
            container.innerHTML = `<div class="col-12 text-center py-5 text-danger">Erro ao carregar produtos</div>`;
        }
    }

    renderProducts(produtos) {
        const container = document.getElementById('productsContainer');
        if (!container) return;
        if (!produtos.length) {
            container.innerHTML = `<div class="col-12 text-center py-5"><i class="fa-solid fa-box-open fa-3x text-muted mb-3"></i><p class="text-muted">Nenhum produto encontrado</p></div>`;
            return;
        }
        let html = '';
        produtos.forEach(p => {
            const preco = parseFloat(p.preco_final || p.preco).toFixed(2).replace('.', ',');
            const imagem = p.imagem_principal || p.imagem_url || `https://picsum.photos/300/200?random=${p.id}`;
            html += `
                <div class="col-md-3 col-6 mb-4">
                    <div class="card product-card h-100">
                        <img src="${imagem}" class="card-img-top" alt="${p.nome}">
                        <div class="card-body">
                            <h6 class="card-title">${p.nome}</h6>
                            <p class="card-text text-muted small">${p.descricao_curta || ''}</p>
                            <p class="fw-bold text-primary">R$ ${preco}</p>
                            <button class="btn btn-sm btn-outline-primary w-100 add-to-cart" data-id="${p.id}" data-nome="${p.nome}" data-preco="${p.preco_final || p.preco}" data-imagem="${imagem}">
                                <i class="fa-solid fa-cart-plus me-1"></i> Adicionar
                            </button>
                            <a href="/produtos/${p.id}" class="btn btn-sm btn-primary w-100 mt-2">Ver Detalhes</a>
                        </div>
                    </div>
                </div>`;
        });
        container.innerHTML = html;
        document.querySelectorAll('.add-to-cart').forEach(btn => {
            btn.addEventListener('click', () => {
                if (window.cart) {
                    window.cart.addItem({
                        id: btn.dataset.id,
                        nome: btn.dataset.nome,
                        preco: parseFloat(btn.dataset.preco),
                        imagem_url: btn.dataset.imagem
                    });
                }
            });
        });
    }

    showToast(message, type = 'info') {
        alert(message); // Simplificado
    }
}

window.app = new InNovaEcomApp();