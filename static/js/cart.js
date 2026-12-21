// cart.js - Gerenciamento do carrinho

class ShoppingCart {
    constructor() {
        this.cartItems = JSON.parse(localStorage.getItem('cart')) || [];
        this.updateCartDisplay();
        this.setupEventListeners();
    }
    
    setupEventListeners() {
        // Atualizar quantidade
        document.addEventListener('click', (e) => {
            if (e.target.classList.contains('increase-quantity')) {
                const productId = e.target.dataset.productId;
                this.updateQuantity(productId, 1);
            }
            
            if (e.target.classList.contains('decrease-quantity')) {
                const productId = e.target.dataset.productId;
                this.updateQuantity(productId, -1);
            }
            
            if (e.target.classList.contains('remove-item')) {
                const productId = e.target.dataset.productId;
                this.removeItem(productId);
            }
        });
        
        // Atualizar frete
        const zipCodeInput = document.getElementById('zip-code');
        if (zipCodeInput) {
            zipCodeInput.addEventListener('blur', () => this.calculateShipping());
        }
        
        // Aplicar cupom
        const applyCouponBtn = document.getElementById('apply-coupon');
        if (applyCouponBtn) {
            applyCouponBtn.addEventListener('click', () => this.applyCoupon());
        }
        
        // Finalizar compra
        const checkoutBtn = document.getElementById('checkout-btn');
        if (checkoutBtn) {
            checkoutBtn.addEventListener('click', () => this.checkout());
        }
    }
    
    addItem(product) {
        const existingItem = this.cartItems.find(item => item.id === product.id);
        
        if (existingItem) {
            existingItem.quantity += 1;
        } else {
            this.cartItems.push({
                ...product,
                quantity: 1
            });
        }
        
        this.saveCart();
        this.updateCartDisplay();
        this.showNotification('Produto adicionado ao carrinho!', 'success');
    }
    
    updateQuantity(productId, change) {
        const item = this.cartItems.find(item => item.id === productId);
        
        if (item) {
            item.quantity += change;
            
            if (item.quantity <= 0) {
                this.removeItem(productId);
            } else {
                this.saveCart();
                this.updateCartDisplay();
            }
        }
    }
    
    removeItem(productId) {
        this.cartItems = this.cartItems.filter(item => item.id !== productId);
        this.saveCart();
        this.updateCartDisplay();
        this.showNotification('Produto removido do carrinho', 'info');
    }
    
    clearCart() {
        this.cartItems = [];
        this.saveCart();
        this.updateCartDisplay();
    }
    
    saveCart() {
        localStorage.setItem('cart', JSON.stringify(this.cartItems));
        this.updateCartCount();
    }
    
    updateCartDisplay() {
        const cartItemsContainer = document.getElementById('cart-items');
        const cartTotalElement = document.getElementById('cart-total');
        const cartCountElements = document.querySelectorAll('.cart-count');
        
        if (cartItemsContainer) {
            if (this.cartItems.length === 0) {
                cartItemsContainer.innerHTML = `
                    <div class="empty-cart">
                        <i class="fas fa-shopping-cart"></i>
                        <p>Seu carrinho está vazio</p>
                        <a href="/produtos" class="btn">Continuar Comprando</a>
                    </div>
                `;
            } else {
                let html = '';
                let total = 0;
                
                this.cartItems.forEach(item => {
                    const itemTotal = item.preco * item.quantity;
                    total += itemTotal;
                    
                    html += `
                        <div class="cart-item" data-product-id="${item.id}">
                            <div class="cart-item-image">
                                <img src="${item.imagem_url || '/static/images/placeholder.jpg'}" alt="${item.nome}">
                            </div>
                            <div class="cart-item-details">
                                <h4 class="cart-item-title">${item.nome}</h4>
                                <p class="cart-item-sku">SKU: ${item.sku || 'N/A'}</p>
                                <div class="cart-item-price">R$ ${item.preco.toFixed(2).replace('.', ',')}</div>
                            </div>
                            <div class="cart-item-quantity">
                                <button class="btn-icon decrease-quantity" data-product-id="${item.id}">
                                    <i class="fas fa-minus"></i>
                                </button>
                                <input type="number" value="${item.quantity}" min="1" readonly>
                                <button class="btn-icon increase-quantity" data-product-id="${item.id}">
                                    <i class="fas fa-plus"></i>
                                </button>
                            </div>
                            <div class="cart-item-total">
                                R$ ${itemTotal.toFixed(2).replace('.', ',')}
                            </div>
                            <button class="btn-icon remove-item" data-product-id="${item.id}">
                                <i class="fas fa-trash"></i>
                            </button>
                        </div>
                    `;
                });
                
                cartItemsContainer.innerHTML = html;
                
                if (cartTotalElement) {
                    cartTotalElement.textContent = `R$ ${total.toFixed(2).replace('.', ',')}`;
                }
            }
        }
        
        // Atualizar contador no cabeçalho
        const totalItems = this.cartItems.reduce((sum, item) => sum + item.quantity, 0);
        cartCountElements.forEach(element => {
            element.textContent = totalItems;
            element.style.display = totalItems > 0 ? 'inline-block' : 'none';
        });
    }
    
    updateCartCount() {
        const totalItems = this.cartItems.reduce((sum, item) => sum + item.quantity, 0);
        const cartCountElements = document.querySelectorAll('.cart-count');
        
        cartCountElements.forEach(element => {
            element.textContent = totalItems;
            element.style.display = totalItems > 0 ? 'inline-block' : 'none';
        });
        
        // Disparar evento para outros componentes
        document.dispatchEvent(new CustomEvent('cartUpdated', {
            detail: { count: totalItems }
        }));
    }
    
    async calculateShipping() {
        const zipCodeInput = document.getElementById('zip-code');
        const shippingElement = document.getElementById('shipping-cost');
        
        if (!zipCodeInput || !shippingElement) return;
        
        const zipCode = zipCodeInput.value.replace(/\D/g, '');
        
        if (zipCode.length !== 8) {
            shippingElement.textContent = 'CEP inválido';
            return;
        }
        
        try {
            // Simulação de cálculo de frete
            const shippingCost = 15.00; // Valor fixo para exemplo
            
            shippingElement.textContent = `R$ ${shippingCost.toFixed(2).replace('.', ',')}`;
            this.updateOrderTotal(shippingCost);
        } catch (error) {
            console.error('Erro ao calcular frete:', error);
            shippingElement.textContent = 'Erro no cálculo';
        }
    }
    
    async applyCoupon() {
        const couponCodeInput = document.getElementById('coupon-code');
        const couponMessageElement = document.getElementById('coupon-message');
        
        if (!couponCodeInput || !couponMessageElement) return;
        
        const couponCode = couponCodeInput.value.trim();
        
        if (!couponCode) {
            couponMessageElement.textContent = 'Digite um código de cupom';
            couponMessageElement.className = 'coupon-message error';
            return;
        }
        
        try {
            const response = await fetch(`/api/cupons/validar/${couponCode}`);
            const data = await response.json();
            
            if (data.success) {
                couponMessageElement.textContent = `Cupom aplicado: ${data.cupom.descricao}`;
                couponMessageElement.className = 'coupon-message success';
                
                // Atualizar total com desconto
                this.applyDiscount(data.cupom);
            } else {
                couponMessageElement.textContent = data.message;
                couponMessageElement.className = 'coupon-message error';
            }
        } catch (error) {
            console.error('Erro ao validar cupom:', error);
            couponMessageElement.textContent = 'Erro ao validar cupom';
            couponMessageElement.className = 'coupon-message error';
        }
    }
    
    applyDiscount(coupon) {
        const subtotal = this.cartItems.reduce((sum, item) => sum + (item.preco * item.quantity), 0);
        let discount = 0;
        
        if (coupon.tipo === 'percentual') {
            discount = subtotal * (coupon.valor / 100);
        } else if (coupon.tipo === 'valor_fixo') {
            discount = coupon.valor;
        }
        
        // Verifica valor mínimo
        if (coupon.valor_minimo && subtotal < coupon.valor_minimo) {
            this.showNotification(`Este cupom requer compra mínima de R$ ${coupon.valor_minimo.toFixed(2)}`, 'error');
            return;
        }
        
        const discountElement = document.getElementById('discount-amount');
        if (discountElement) {
            discountElement.textContent = `- R$ ${discount.toFixed(2).replace('.', ',')}`;
        }
        
        this.updateOrderTotal(0, discount);
    }
    
    updateOrderTotal(shipping = 0, discount = 0) {
        const subtotal = this.cartItems.reduce((sum, item) => sum + (item.preco * item.quantity), 0);
        const total = subtotal + shipping - discount;
        
        const orderTotalElement = document.getElementById('order-total');
        if (orderTotalElement) {
            orderTotalElement.textContent = `R$ ${total.toFixed(2).replace('.', ',')}`;
        }
    }
    
    async checkout() {
        if (this.cartItems.length === 0) {
            this.showNotification('Seu carrinho está vazio', 'error');
            return;
        }
        
        try {
            const orderData = {
                items: this.cartItems,
                total: this.cartItems.reduce((sum, item) => sum + (item.preco * item.quantity), 0),
                shipping: 15.00, // Exemplo
                discount: 0 // Exemplo
            };
            
            const response = await fetch('/api/pedidos', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(orderData)
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showNotification('Pedido realizado com sucesso!', 'success');
                this.clearCart();
                
                // Redirecionar para página de confirmação
                setTimeout(() => {
                    window.location.href = `/pedido/${data.pedido_id}`;
                }, 2000);
            } else {
                this.showNotification(data.message || 'Erro ao finalizar pedido', 'error');
            }
        } catch (error) {
            console.error('Erro no checkout:', error);
            this.showNotification('Erro ao processar pedido', 'error');
        }
    }
    
    showNotification(message, type = 'info') {
        if (typeof InNovaEcom !== 'undefined' && InNovaEcom.showNotification) {
            InNovaEcom.showNotification(message, type);
        } else {
            alert(message);
        }
    }
    
    getCartSummary() {
        return {
            items: this.cartItems.length,
            total: this.cartItems.reduce((sum, item) => sum + (item.preco * item.quantity), 0),
            itemsCount: this.cartItems.reduce((sum, item) => sum + item.quantity, 0)
        };
    }
}

// Inicializar carrinho quando o DOM estiver carregado
document.addEventListener('DOMContentLoaded', () => {
    window.cart = new ShoppingCart();
});