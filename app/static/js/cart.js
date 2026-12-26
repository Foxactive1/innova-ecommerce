// cart.js - Carrinho persistido e controlado pelo backend.
(() => {
    "use strict";

    const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[char]);

    const money = (value) => new Intl.NumberFormat("pt-BR", {
        style: "currency", currency: "BRL"
    }).format(Number(value || 0));

    const safeImageUrl = (value) => {
        if (!value) return "/static/favicon.ico";
        try {
            const url = new URL(value, window.location.origin);
            return ["http:", "https:"].includes(url.protocol)
                ? url.href
                : "/static/favicon.ico";
        } catch {
            return "/static/favicon.ico";
        }
    };

    class ShoppingCart {
        constructor() {
            this.cartItems = [];
            this.bindEvents();
            this.refreshCart();
        }

        bindEvents() {
            document.addEventListener("click", (event) => {
                const actionButton = event.target.closest("[data-cart-action]");
                if (!actionButton) return;

                event.preventDefault();
                const itemId = Number(actionButton.dataset.itemId);
                const action = actionButton.dataset.cartAction;
                const item = this.cartItems.find((entry) => Number(entry.id) === itemId);
                if (!item) return;

                if (action === "increase") this.updateQuantity(itemId, item.quantidade + 1);
                if (action === "decrease") this.updateQuantity(itemId, item.quantidade - 1);
                if (action === "remove") this.removeItem(itemId);
            });

            document.addEventListener("click", (event) => {
                const checkoutButton = event.target.closest("#checkoutBtn, #checkout-btn");
                if (checkoutButton) {
                    event.preventDefault();
                    this.checkout();
                }
            });
        }

        async request(path, options = {}) {
            const response = await Auth.authFetch(path, options);
            if (!response || !response.success) {
                throw new Error(response?.message || "Não foi possível atualizar o carrinho.");
            }
            // Carrinho mudou: a chave de idempotência do checkout anterior
            // não vale para a nova compra.
            if ((options.method || "GET").toUpperCase() !== "GET") {
                sessionStorage.removeItem("innovaecom_checkout_key");
            }
            return response.data;
        }

        async refreshCart() {
            if (!Auth.isAuthenticated()) {
                this.cartItems = [];
                this.updateCartDisplay();
                return;
            }

            try {
                const data = await this.request("/api/carrinho/");
                this.cartItems = Array.isArray(data.itens) ? data.itens : [];
                this.updateCartDisplay();
                this.dispatchUpdate();
            } catch (error) {
                this.showNotification(error.message, "error");
            }
        }

        async addItem(product, quantity = 1) {
            if (!Auth.isAuthenticated()) {
                window.location.href = "/login?redirect=" + encodeURIComponent(window.location.pathname);
                return;
            }

            const productId = Number(product?.id);
            if (!Number.isInteger(productId) || productId <= 0) {
                this.showNotification("Produto inválido.", "error");
                return;
            }

            try {
                await this.request("/api/carrinho/", {
                    method: "POST",
                    body: JSON.stringify({
                        produto_id: productId,
                        quantidade: Math.min(Math.max(Number(quantity) || 1, 1), 99)
                    })
                });
                await this.refreshCart();
                this.showNotification("Produto adicionado ao carrinho.", "success");
            } catch (error) {
                this.showNotification(error.message, "error");
            }
        }

        async updateQuantity(itemId, quantity) {
            if (quantity <= 0) return this.removeItem(itemId);

            try {
                await this.request(`/api/carrinho/${Number(itemId)}`, {
                    method: "PUT",
                    body: JSON.stringify({ quantidade: Math.min(Number(quantity), 99) })
                });
                await this.refreshCart();
            } catch (error) {
                this.showNotification(error.message, "error");
            }
        }

        async removeItem(itemId) {
            try {
                await this.request(`/api/carrinho/${Number(itemId)}`, { method: "DELETE" });
                await this.refreshCart();
                this.showNotification("Item removido do carrinho.", "info");
            } catch (error) {
                this.showNotification(error.message, "error");
            }
        }

        async clearCart() {
            try {
                await this.request("/api/carrinho/limpar", { method: "DELETE" });
                await this.refreshCart();
            } catch (error) {
                this.showNotification(error.message, "error");
            }
        }

        getTotalItems() {
            return this.cartItems.reduce((total, item) => total + Number(item.quantidade || 0), 0);
        }

        getSubtotal() {
            return this.cartItems.reduce((total, item) => total + Number(item.subtotal || 0), 0);
        }

        dispatchUpdate() {
            document.dispatchEvent(new CustomEvent("cartUpdated", {
                detail: { count: this.getTotalItems(), subtotal: this.getSubtotal() }
            }));
        }

        updateCartDisplay() {
            const containers = [
                document.getElementById("cartItems"),
                document.getElementById("cart-items"),
                document.getElementById("cartItemsContainer")
            ].filter(Boolean);

            const emptyMarkup = `
                <div class="text-center py-5">
                    <i class="fa-solid fa-cart-shopping fa-3x text-muted mb-3"></i>
                    <p class="text-muted">Seu carrinho está vazio.</p>
                    ${Auth.isAuthenticated()
                        ? '<a href="/produtos" class="btn btn-primary">Continuar comprando</a>'
                        : '<a href="/login?redirect=%2Fcarrinho" class="btn btn-primary">Entre para utilizar o carrinho</a>'}
                </div>`;

            const markup = this.cartItems.length ? this.cartItems.map((item) => {
                const product = item.produto || {};
                const name = escapeHtml(product.nome || "Produto");
                const image = escapeHtml(safeImageUrl(product.imagem_principal || product.imagem_url));
                const quantity = Number(item.quantidade || 1);
                const itemId = Number(item.id);
                return `
                    <article class="cart-item d-flex align-items-center gap-3 border-bottom py-3">
                        <img src="${image}" alt="${name}" width="76" height="76"
                             class="rounded object-fit-contain" loading="lazy">
                        <div class="flex-grow-1">
                            <h6 class="mb-1">${name}</h6>
                            <small class="text-muted">${money(item.preco_unitario)} por unidade</small>
                            <div class="d-flex align-items-center gap-2 mt-2">
                                <button type="button" class="btn btn-sm btn-outline-secondary"
                                        data-cart-action="decrease" data-item-id="${itemId}" aria-label="Diminuir quantidade">−</button>
                                <span class="fw-semibold">${quantity}</span>
                                <button type="button" class="btn btn-sm btn-outline-secondary"
                                        data-cart-action="increase" data-item-id="${itemId}" aria-label="Aumentar quantidade">+</button>
                                <button type="button" class="btn btn-sm btn-outline-danger ms-2"
                                        data-cart-action="remove" data-item-id="${itemId}">Remover</button>
                            </div>
                        </div>
                        <strong class="text-nowrap">${money(item.subtotal)}</strong>
                    </article>`;
            }).join("") : emptyMarkup;

            containers.forEach((container) => { container.innerHTML = markup; });

            const subtotal = money(this.getSubtotal());
            ["subtotal", "cartTotal", "cart-total"].forEach((id) => {
                const element = document.getElementById(id);
                if (element) element.textContent = subtotal;
            });

            const total = document.getElementById("total");
            if (total) total.textContent = subtotal;
            const freight = document.getElementById("frete");
            if (freight) freight.textContent = "Calculado na finalização";
            const discount = document.getElementById("desconto");
            if (discount) discount.textContent = "Aplicado no checkout";

            const count = document.getElementById("cartItemsCount");
            if (count) count.textContent = `${this.getTotalItems()} item(ns)`;

            const checkoutButtons = document.querySelectorAll("#checkoutBtn, #checkout-btn");
            checkoutButtons.forEach((button) => {
                button.disabled = this.cartItems.length === 0;
            });

            document.querySelectorAll(".cart-count, #cartBadge").forEach((badge) => {
                badge.textContent = String(this.getTotalItems());
                badge.style.display = this.getTotalItems() ? "inline-block" : "none";
            });
        }

        checkout() {
            if (!Auth.isAuthenticated()) {
                window.location.href = "/login?redirect=%2Fcheckout";
                return;
            }
            if (!this.cartItems.length) {
                this.showNotification("Seu carrinho está vazio.", "error");
                return;
            }
            window.location.href = "/checkout";
        }

        showNotification(message, type = "info") {
            if (window.app?.showToast) window.app.showToast(message, type);
            else window.alert(message);
        }
    }

    document.addEventListener("DOMContentLoaded", () => {
        window.cart = new ShoppingCart();
        if (window.app) window.app.cart = window.cart;
    });
})();
