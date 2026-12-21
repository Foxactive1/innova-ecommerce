// cart.js - Gerenciamento do carrinho de compras
// =============================================================
class ShoppingCart {
    constructor() {
        this.cartItems = JSON.parse(localStorage.getItem('cart')) || [];
        this.updateCartDisplay();
        this.setupEventListeners();
    }

    setupEventListeners() {
        document.addEventListener('click', (e) => {
            if (e.target.closest('.increase-quantity')) {
                const btn = e.target.closest('.increase-quantity');
                this.updateQuantity(btn.dataset.productId, 1);
            }
            if (e.target.closest('.decrease-quantity')) {
                const btn = e.target.closest('.decrease-quantity');
                this.updateQuantity(btn.dataset.productId, -1);
            }
            if (e.target.closest('.remove-item')) {
                const btn = e.target.closest('.remove-item');
                this.removeItem(btn.dataset.productId);
            }
        });

        const checkoutBtn = document.getElementById('checkout-btn');
        if (checkoutBtn) checkoutBtn.addEventListener('click', () => this.checkout());

        const applyCouponBtn = document.getElementById('apply-coupon');
        if (applyCouponBtn) applyCouponBtn.addEventListener('click', () => this.applyCoupon());
    }

    addItem(product) {
        const existing = this.cartItems.find(item => item.id == product.id);
        if (existing) {
            existing.quantity += 1;
        } else {
            this.cartItems.push({ ...product, quantity: 1 });
        }
        this.saveCart();
        this.updateCartDisplay();
        this.showNotification('Produto adicionado!', 'success');
    }

    updateQuantity(productId, change) {
        const item = this.cartItems.find(item => item.id == productId);
        if (!item) return;
        item.quantity += change;
        if (item.quantity <= 0) {
            this.removeItem(productId);
        } else {
            this.saveCart();
            this.updateCartDisplay();
        }
    }

    removeItem(productId) {
        this.cartItems = this.cartItems.filter(item => item.id != productId);
        this.saveCart();
        this.updateCartDisplay();
        this.showNotification('Item removido', 'info');
    }

    clearCart() {
        this.cartItems = [];
        this.saveCart();
        this.updateCartDisplay();
    }

    saveCart() {
        localStorage.setItem('cart', JSON.stringify(this.cartItems));
        this.updateCartCount();
        document.dispatchEvent(new CustomEvent('cartUpdated', { detail: { count: this.getTotalItems() } }));
    }

    getTotalItems() {
        return this.cartItems.reduce((sum, item) => sum + item.quantity, 0);
    }

    updateCartCount() {
        const badges = document.querySelectorAll('.cart-count, #cartBadge');
        const count = this.getTotalItems();
        badges.forEach(el => {
            el.textContent = count;
            el.style.display = count > 0 ? 'inline-block' : 'none';
        });
    }

    updateCartDisplay() {
        const container = document.getElementById('cart-items');
        const totalEl = document.getElementById('cart-total');
        if (!container) return;

        if (this.cartItems.length === 0) {
            container.innerHTML = `
                <div class="empty-cart text-center py-5">
                    <i class="fas fa-shopping-cart fa-3x text-muted mb-3"></i>
                    <p>Seu carrinho está vazio</p>
                    <a href="/produtos" class="btn btn-primary">Continuar Comprando</a>
                </div>`;
            if (totalEl) totalEl.textContent = 'R$ 0,00';
            return;
        }

        let html = '';
        let subtotal = 0;
        this.cartItems.forEach(item => {
            const itemTotal = item.preco * item.quantity;
            subtotal += itemTotal;
            html += `
                <div class="cart-item d-flex align-items-center border-bottom pb-3 mb-3">
                    <img src="${item.imagem_url || 'https://picsum.photos/60/60?random=' + item.id}" class="rounded me-3" width="60" alt="${item.nome}">
                    <div class="flex-grow-1">
                        <h6 class="mb-0">${item.nome}</h6>
                        <small class="text-muted">Qtd: ${item.quantity}</small>
                    </div>
                    <div class="text-end">
                        <p class="mb-0 fw-bold">R$ ${itemTotal.toFixed(2).replace('.', ',')}</p>
                        <div class="btn-group btn-group-sm">
                            <button class="btn btn-outline-secondary decrease-quantity" data-product-id="${item.id}">-</button>
                            <button class="btn btn-outline-secondary increase-quantity" data-product-id="${item.id}">+</button>
                            <button class="btn btn-outline-danger remove-item" data-product-id="${item.id}"><i class="fa fa-trash"></i></button>
                        </div>
                    </div>
                </div>`;
        });
        container.innerHTML = html;
        if (totalEl) totalEl.textContent = `R$ ${subtotal.toFixed(2).replace('.', ',')}`;
        this.updateCartCount();
    }

    async checkout() {
        if (this.cartItems.length === 0) {
            this.showNotification('Carrinho vazio', 'error');
            return;
        }
        if (!Auth.isAuthenticated()) {
            window.location.href = '/login?redirect=/checkout';
            return;
        }

        const endereco = {
            cep: '01001000',
            logradouro: 'Praça da Sé',
            numero: 's/n',
            bairro: 'Sé',
            cidade: 'São Paulo',
            estado: 'SP'
        };

        try {
            const data = await Auth.authFetch('/api/pedidos', {
                method: 'POST',
                body: JSON.stringify({
                    endereco_entrega: endereco,
                    metodo_pagamento: 'cartao'
                })
            });
            if (data.success) {
                this.showNotification('Pedido realizado!', 'success');
                this.clearCart();
                setTimeout(() => window.location.href = `/pedido/sucesso?pedido_id=${data.data.id}`, 1500);
            } else {
                this.showNotification(data.message || 'Erro no pedido', 'error');
            }
        } catch (error) {
            this.showNotification('Erro no checkout', 'error');
        }
    }

    async applyCoupon() {
        // Implementação básica (pode ser expandida)
        const codeInput = document.getElementById('coupon-code');
        const msgEl = document.getElementById('coupon-message');
        if (!codeInput || !msgEl) return;
        const code = codeInput.value.trim();
        if (!code) return;
        const subtotal = this.cartItems.reduce((sum, item) => sum + (item.preco * item.quantity), 0);
        try {
            const response = await fetch(`/api/cupons/validar/${code}?valor=${subtotal}`);
            const data = await response.json();
            if (data.success) {
                msgEl.textContent = `Cupom aplicado: ${data.data.descricao}`;
                msgEl.className = 'text-success';
            } else {
                msgEl.textContent = data.message;
                msgEl.className = 'text-danger';
            }
        } catch (error) {
            msgEl.textContent = 'Erro ao validar cupom';
        }
    }

    showNotification(message, type = 'info') {
        if (window.app && window.app.showToast) {
            window.app.showToast(message, type);
        } else {
            alert(message);
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.cart = new ShoppingCart();
    if (window.app) window.app.cart = window.cart;
});