// main.js - Interface principal do InNovaEcom.
(() => {
    "use strict";

    const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[char]);

    const safeImageUrl = (value) => {
        if (!value) return "/static/favicon.ico";
        try {
            const url = new URL(value, window.location.origin);
            if (url.protocol !== "https:" && url.protocol !== "http:") return "/static/favicon.ico";
            return url.href;
        } catch {
            return "/static/favicon.ico";
        }
    };

    class InNovaEcomApp {
        constructor() {
            this.apiBase = "/api";
            this.token = Auth.getToken();
            this.user = Auth.getUser();
            this.cart = null;
            if (document.readyState === "loading") {
                document.addEventListener("DOMContentLoaded", () => this.onDomReady(), { once: true });
            } else {
                this.onDomReady();
            }
        }

        onDomReady() {
            this.setupEventListeners();
            this.checkAuth();
            this.loadCategories();

            if (document.getElementById("productsContainer")) {
                const params = new URLSearchParams(window.location.search);
                this.loadProducts(params.get("categoria") || "", params.get("q") || "");
            }
            if (document.getElementById("featuredProducts") || document.getElementById("heroProducts")) {
                this.loadFeaturedProducts();
            }
        }

        setupEventListeners() {
            const performSearch = (term) => {
                const normalized = String(term || "").trim();
                if (normalized) window.location.href = `/produtos?q=${encodeURIComponent(normalized)}`;
            };
            document.getElementById("searchForm")?.addEventListener("submit", (event) => {
                event.preventDefault();
                performSearch(document.getElementById("searchInput")?.value);
            });
            document.getElementById("mobileSearchForm")?.addEventListener("submit", (event) => {
                event.preventDefault();
                performSearch(document.getElementById("mobileSearchInput")?.value);
            });

            document.getElementById("themeToggle")?.addEventListener("click", () => {
                const root = document.documentElement;
                const nextTheme = root.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
                root.setAttribute("data-bs-theme", nextTheme);
                try { localStorage.setItem("theme", nextTheme); } catch (_) { /* armazenamento opcional */ }
                const icon = document.getElementById("themeIcon");
                if (icon) icon.className = nextTheme === "dark" ? "fa-solid fa-sun" : "fa-solid fa-moon";
            });

            document.addEventListener("cartUpdated", (event) => {
                this.updateCartBadge(event.detail?.count || 0);
            });

            document.getElementById("cartModal")?.addEventListener("show.bs.modal", () => {
                window.cart?.updateCartDisplay();
            });

            document.getElementById("categoryFilter")?.addEventListener("change", (event) => {
                const term = document.getElementById("searchInput")?.value || "";
                this.loadProducts(event.target.value, term);
            });

            document.getElementById("searchBtn")?.addEventListener("click", () => {
                this.loadProducts(
                    document.getElementById("categoryFilter")?.value || "",
                    document.getElementById("searchInput")?.value || ""
                );
            });

            document.getElementById("searchInput")?.addEventListener("keydown", (event) => {
                if (event.key === "Enter") {
                    event.preventDefault();
                    this.loadProducts(
                        document.getElementById("categoryFilter")?.value || "",
                        event.target.value
                    );
                }
            });

            document.addEventListener("click", (event) => {
                const addButton = event.target.closest("[data-product-id]");
                if (!addButton || !addButton.classList.contains("add-to-cart")) return;
                event.preventDefault();
                window.cart?.addItem({ id: addButton.dataset.productId });
            });
        }

        updateCartBadge(count) {
            document.querySelectorAll(".cart-count, #cartBadge").forEach((badge) => {
                badge.textContent = String(count);
                badge.style.display = count > 0 ? "inline-block" : "none";
            });
        }

        async checkAuth() {
            if (!Auth.isAuthenticated()) {
                this.updateAuthUI(null);
                return;
            }

            try {
                const response = await Auth.authFetch(`${this.apiBase}/usuario/perfil`);
                if (!response.success) throw new Error(response.message || "Sessão inválida");
                this.user = response.data;
                Auth.setUser(response.data);
                this.updateAuthUI(response.data);
            } catch (error) {
                this.updateAuthUI(null);
                console.warn("Não foi possível validar a sessão:", error.message);
            }
        }

        updateAuthUI(user) {
            const dropdown = document.getElementById("accountDropdown");
            if (!dropdown) return;

            if (user) {
                const firstName = escapeHtml(user.nome?.split(" ")[0] || "Usuário");
                dropdown.innerHTML = `
                    <li><h6 class="dropdown-header">Olá, ${firstName}</h6></li>
                    <li><a class="dropdown-item" href="/minha-conta">Minha Conta</a></li>
                    <li><a class="dropdown-item" href="/meus-pedidos">Meus Pedidos</a></li>
                    <li><a class="dropdown-item" href="/enderecos">Endereços</a></li>
                    <li><hr class="dropdown-divider"></li>
                    <li><button type="button" class="dropdown-item text-danger" id="logoutButton">Sair</button></li>`;
                dropdown.querySelector("#logoutButton")?.addEventListener("click", () => Auth.logout());
            } else {
                dropdown.innerHTML = `
                    <li><a class="dropdown-item" href="/login">Entrar</a></li>
                    <li><a class="dropdown-item" href="/cadastro">Criar Conta</a></li>`;
            }
        }

        async login(email, senha) {
            try {
                const result = await Auth.login(email, senha);
                this.token = result.access_token;
                this.user = result.usuario;
                this.updateAuthUI(this.user);
                this.showToast("Login realizado com sucesso.", "success");
                window.location.href = "/";
                return true;
            } catch (error) {
                this.showToast(error.message, "error");
                return false;
            }
        }

        async register(nome, email, senha) {
            try {
                await Auth.register(nome, email, senha);
                this.showToast("Cadastro realizado. Faça login.", "success");
                window.location.href = "/login";
                return true;
            } catch (error) {
                this.showToast(error.message, "error");
                return false;
            }
        }

        async loadCategories() {
            try {
                const response = await fetch(`${this.apiBase}/categorias/`);
                if (!response.ok) throw new Error("Falha ao carregar categorias.");
                const payload = await response.json();
                const categories = Array.isArray(payload.data) ? payload.data : [];
                this.updateCategoriesUI(categories);
            } catch (error) {
                console.error("Erro ao carregar categorias:", error);
            }
        }

        updateCategoriesUI(categories) {
            const links = categories.slice(0, 8).map((category) =>
                `<li><a class="dropdown-item" href="/produtos?categoria=${Number(category.id)}">${escapeHtml(category.nome)}</a></li>`
            ).join("");
            const dropdown = document.getElementById("categoriesDropdown");
            if (dropdown) dropdown.innerHTML = links || '<li class="dropdown-item text-muted">Sem categorias</li>';

            const footer = document.getElementById("footerCategories");
            if (footer) {
                footer.innerHTML = categories.slice(0, 5).map((category) =>
                    `<li class="mb-2"><a class="text-light text-decoration-none" href="/produtos?categoria=${Number(category.id)}">${escapeHtml(category.nome)}</a></li>`
                ).join("");
            }

            const select = document.getElementById("categoryFilter");
            if (select) {
                select.innerHTML = '<option value="">Todas as categorias</option>' +
                    categories.map((category) =>
                        `<option value="${Number(category.id)}">${escapeHtml(category.nome)}</option>`
                    ).join("");
                const categoryId = new URLSearchParams(window.location.search).get("categoria");
                if (categoryId) select.value = categoryId;
            }

            const grid = document.getElementById("categoriesGrid");
            if (grid) {
                const categoryIcon = (name) => {
                    const value = String(name || "").toLowerCase();
                    if (/eletr|inform|tecn|comput/.test(value)) return "fa-laptop";
                    if (/moda|roup|vest|cal[cç]/.test(value)) return "fa-shirt";
                    if (/casa|decor|m[oó]vel/.test(value)) return "fa-house";
                    if (/beleza|cosm|perf/.test(value)) return "fa-wand-magic-sparkles";
                    if (/esport|fitness/.test(value)) return "fa-dumbbell";
                    if (/livro|papel|escrit/.test(value)) return "fa-book";
                    if (/mercado|alimento|comida/.test(value)) return "fa-basket-shopping";
                    return "fa-tag";
                };
                grid.innerHTML = categories.slice(0, 8).map((category) => `
                    <div class="col-6 col-md-3">
                        <a class="category-tile" href="/produtos?categoria=${Number(category.id)}">
                            <span class="category-icon"><i class="fa-solid ${categoryIcon(category.nome)}"></i></span>
                            <span>${escapeHtml(category.nome)}</span>
                            <i class="fa-solid fa-arrow-up-right-from-square ms-auto small text-muted"></i>
                        </a>
                    </div>`).join("");
            }
        }

        async loadProducts(categoryId = "", term = "") {
            const container = document.getElementById("productsContainer");
            if (!container) return;

            container.innerHTML = '<div class="col-12 text-center py-5"><div class="spinner-border text-primary" role="status"></div></div>';
            const params = new URLSearchParams();
            if (categoryId) params.set("categoria", categoryId);
            if (term) params.set("q", term);

            try {
                const response = await fetch(`${this.apiBase}/produtos/?${params.toString()}`);
                if (!response.ok) throw new Error("Falha ao carregar produtos.");
                const payload = await response.json();
                const products = payload.data?.produtos || [];
                this.renderProducts(products, "productsContainer");
            } catch (error) {
                container.textContent = "Não foi possível carregar os produtos. Tente novamente.";
                console.error(error);
            }
        }

        async loadFeaturedProducts() {
            try {
                const response = await fetch(`${this.apiBase}/produtos/destaques?limite=10`);
                if (!response.ok) throw new Error("Falha ao carregar destaques.");
                const payload = await response.json();
                const products = Array.isArray(payload.data) ? payload.data : [];
                this.renderProducts(products.slice(0, 8), "featuredProducts");
                this.renderProducts(products.slice(0, 2), "heroProducts", "col-6");
            } catch (error) {
                console.error("Erro ao carregar destaques:", error);
            }
        }

        renderProducts(products, containerId, columnClass = "col-md-3 col-6 mb-4") {
            const container = document.getElementById(containerId);
            if (!container) return;
            if (!products.length) {
                container.innerHTML = '<div class="col-12 text-center py-5"><i class="fa-solid fa-box-open fs-2 text-muted mb-3"></i><p class="text-muted mb-0">Nenhum produto disponível no momento.</p></div>';
                return;
            }
            container.innerHTML = products.map((product) => {
                const productId = Number(product.id);
                const name = escapeHtml(product.nome || "Produto");
                const image = escapeHtml(safeImageUrl(product.imagem_principal || product.imagem_url));
                const description = escapeHtml(product.descricao_curta || "Confira os detalhes deste produto.");
                const price = Number(product.preco_final ?? product.preco ?? 0);
                const formattedPrice = new Intl.NumberFormat("pt-BR", {style:"currency",currency:"BRL"}).format(price);
                return `
                    <div class="${columnClass}">
                        <article class="card product-card h-100">
                            <a class="product-card-media" href="/produtos/${productId}" aria-label="Ver ${name}">
                                <img src="${image}" alt="${name}" loading="lazy">
                                <span class="product-card-tag"><i class="fa-solid fa-check-circle me-1"></i>Disponível no catálogo</span>
                            </a>
                            <div class="card-body d-flex flex-column">
                                <div class="product-card-kicker">INNOVA SELECTION</div>
                                <h3 class="product-card-title"><a href="/produtos/${productId}">${name}</a></h3>
                                <p class="product-card-description">${description}</p>
                                <div class="mt-auto">
                                    <div class="product-card-price">${formattedPrice}</div>
                                    <div class="d-flex gap-2 mt-3">
                                        <a href="/produtos/${productId}" class="btn btn-light flex-grow-1 product-details-btn">Detalhes</a>
                                        <button type="button" class="btn btn-primary product-add-btn add-to-cart" data-product-id="${productId}" aria-label="Adicionar ${name} ao carrinho"><i class="fa-solid fa-cart-plus"></i><span class="d-none d-xl-inline ms-1">Adicionar</span></button>
                                    </div>
                                </div>
                            </div>
                        </article>
                    </div>`;
            }).join("");
        }

        showToast(message, type = "info") {
            // Substituir alert() por uma notificação simples e acessível.
            let region = document.getElementById("appNotifications");
            if (!region) {
                region = document.createElement("div");
                region.id = "appNotifications";
                region.className = "toast-container";
                region.setAttribute("aria-live", "polite");
                document.body.appendChild(region);
            }
            const alert = document.createElement("div");
            const styles = { success: "success", error: "danger", danger: "danger", warning: "warning", info: "info" };
            alert.className = `alert alert-${styles[type] || "info"} shadow-sm`;
            alert.textContent = message;
            region.appendChild(alert);
            window.setTimeout(() => alert.remove(), 4000);
        }
    }

    window.app = new InNovaEcomApp();
})();
