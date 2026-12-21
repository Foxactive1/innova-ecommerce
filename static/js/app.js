// app.js - JavaScript principal do InNovaEcom

document.addEventListener('DOMContentLoaded', function() {
    console.log('InNovaEcom iniciado');
    
    // Inicializar componentes
    initCart();
    initProductFilters();
    initFormValidations();
    
    // Mostrar mensagens flash
    showFlashMessages();
    
    // Configurar interceptors para API
    setupAPIInterceptors();
});

// Gerenciamento do carrinho
function initCart() {
    const cartButtons = document.querySelectorAll('.add-to-cart');
    
    cartButtons.forEach(button => {
        button.addEventListener('click', async function(e) {
            e.preventDefault();
            const productId = this.dataset.productId;
            
            try {
                const response = await fetch('/api/carrinho', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ productId: productId })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showNotification('Produto adicionado ao carrinho!', 'success');
                    updateCartCount(data.cartCount || 1);
                } else {
                    showNotification(data.message || 'Erro ao adicionar ao carrinho', 'error');
                }
            } catch (error) {
                console.error('Erro:', error);
                showNotification('Erro de conexão', 'error');
            }
        });
    });
}

// Filtros de produtos
function initProductFilters() {
    const filterForm = document.getElementById('product-filters');
    const categorySelect = document.getElementById('category-filter');
    
    if (filterForm) {
        filterForm.addEventListener('submit', function(e) {
            e.preventDefault();
            applyFilters();
        });
    }
    
    if (categorySelect) {
        categorySelect.addEventListener('change', function() {
            applyFilters();
        });
    }
}

// Validação de formulários
function initFormValidations() {
    const forms = document.querySelectorAll('form[data-validate]');
    
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (!validateForm(this)) {
                e.preventDefault();
            }
        });
    });
}

// Aplicar filtros de produtos
async function applyFilters() {
    const category = document.getElementById('category-filter')?.value;
    const priceMin = document.getElementById('price-min')?.value;
    const priceMax = document.getElementById('price-max')?.value;
    
    let url = '/api/produtos?';
    const params = [];
    
    if (category) params.push(`categoria=${category}`);
    if (priceMin) params.push(`preco_min=${priceMin}`);
    if (priceMax) params.push(`preco_max=${priceMax}`);
    
    if (params.length > 0) {
        url += params.join('&');
        
        try {
            const response = await fetch(url);
            const data = await response.json();
            
            if (data.success) {
                updateProductList(data.produtos);
            }
        } catch (error) {
            console.error('Erro ao filtrar produtos:', error);
        }
    }
}

// Atualizar lista de produtos
function updateProductList(products) {
    const productGrid = document.getElementById('product-grid');
    
    if (productGrid) {
        productGrid.innerHTML = '';
        
        if (products.length === 0) {
            productGrid.innerHTML = '<p class="no-products">Nenhum produto encontrado.</p>';
            return;
        }
        
        products.forEach(product => {
            const productCard = createProductCard(product);
            productGrid.appendChild(productCard);
        });
    }
}

// Criar card de produto
function createProductCard(product) {
    const div = document.createElement('div');
    div.className = 'product-card fade-in';
    
    div.innerHTML = `
        <div class="product-image">
            <img src="${product.imagem_url || '/static/images/placeholder.jpg'}" alt="${product.nome}">
        </div>
        <div class="product-info">
            <h3 class="product-title">${product.nome}</h3>
            <p class="product-description">${product.descricao_curta || ''}</p>
            <div class="product-price">R$ ${parseFloat(product.preco).toFixed(2).replace('.', ',')}</div>
            <button class="btn add-to-cart" data-product-id="${product.id}">
                Adicionar ao Carrinho
            </button>
            <a href="/produto/${product.id}" class="btn btn-outline">Ver Detalhes</a>
        </div>
    `;
    
    return div;
}

// Validar formulário
function validateForm(form) {
    let isValid = true;
    const inputs = form.querySelectorAll('input[required], select[required], textarea[required]');
    
    inputs.forEach(input => {
        if (!input.value.trim()) {
            markInvalid(input, 'Este campo é obrigatório');
            isValid = false;
        } else {
            markValid(input);
            
            // Validação de email
            if (input.type === 'email') {
                const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
                if (!emailRegex.test(input.value)) {
                    markInvalid(input, 'Email inválido');
                    isValid = false;
                }
            }
            
            // Validação de senha
            if (input.type === 'password' && input.minLength) {
                if (input.value.length < input.minLength) {
                    markInvalid(input, `A senha deve ter pelo menos ${input.minLength} caracteres`);
                    isValid = false;
                }
            }
        }
    });
    
    return isValid;
}

// Marcar campo como inválido
function markInvalid(input, message) {
    input.classList.add('invalid');
    input.classList.remove('valid');
    
    let errorDiv = input.parentNode.querySelector('.error-message');
    if (!errorDiv) {
        errorDiv = document.createElement('div');
        errorDiv.className = 'error-message';
        input.parentNode.appendChild(errorDiv);
    }
    errorDiv.textContent = message;
    errorDiv.style.display = 'block';
}

// Marcar campo como válido
function markValid(input) {
    input.classList.remove('invalid');
    input.classList.add('valid');
    
    const errorDiv = input.parentNode.querySelector('.error-message');
    if (errorDiv) {
        errorDiv.style.display = 'none';
    }
}

// Mostrar notificação
function showNotification(message, type = 'info') {
    // Remove notificações antigas
    const oldNotifications = document.querySelectorAll('.notification');
    oldNotifications.forEach(notif => notif.remove());
    
    // Cria nova notificação
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <div class="notification-content">
            ${message}
        </div>
        <button class="notification-close">&times;</button>
    `;
    
    // Adiciona ao documento
    document.body.appendChild(notification);
    
    // Adiciona estilos
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 15px 20px;
        background: ${type === 'success' ? '#4CAF50' : type === 'error' ? '#f44336' : '#2196F3'};
        color: white;
        border-radius: 5px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        z-index: 1000;
        display: flex;
        align-items: center;
        gap: 10px;
        animation: slideIn 0.3s ease;
    `;
    
    // Botão de fechar
    const closeBtn = notification.querySelector('.notification-close');
    closeBtn.style.cssText = `
        background: none;
        border: none;
        color: white;
        font-size: 20px;
        cursor: pointer;
        padding: 0;
        margin: 0;
    `;
    
    closeBtn.addEventListener('click', () => {
        notification.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => notification.remove(), 300);
    });
    
    // Remove automaticamente após 5 segundos
    setTimeout(() => {
        if (notification.parentNode) {
            notification.style.animation = 'slideOut 0.3s ease';
            setTimeout(() => notification.remove(), 300);
        }
    }, 5000);
    
    // Adiciona animações CSS
    if (!document.querySelector('#notification-styles')) {
        const style = document.createElement('style');
        style.id = 'notification-styles';
        style.textContent = `
            @keyframes slideIn {
                from {
                    transform: translateX(100%);
                    opacity: 0;
                }
                to {
                    transform: translateX(0);
                    opacity: 1;
                }
            }
            
            @keyframes slideOut {
                from {
                    transform: translateX(0);
                    opacity: 1;
                }
                to {
                    transform: translateX(100%);
                    opacity: 0;
                }
            }
        `;
        document.head.appendChild(style);
    }
}

// Atualizar contador do carrinho
function updateCartCount(count) {
    const cartCountElements = document.querySelectorAll('.cart-count');
    
    cartCountElements.forEach(element => {
        element.textContent = count;
        element.style.display = count > 0 ? 'inline-block' : 'none';
    });
}

// Mostrar mensagens flash
function showFlashMessages() {
    const flashMessages = document.querySelectorAll('.flash-message');
    
    flashMessages.forEach(message => {
        const type = message.dataset.type || 'info';
        showNotification(message.textContent, type);
        
        // Remove após mostrar
        setTimeout(() => message.remove(), 100);
    });
}

// Configurar interceptors para API
function setupAPIInterceptors() {
    const originalFetch = window.fetch;
    
    window.fetch = async function(...args) {
        try {
            const response = await originalFetch(...args);
            
            // Verifica se a resposta é 401 (não autorizado)
            if (response.status === 401) {
                showNotification('Sessão expirada. Por favor, faça login novamente.', 'error');
                setTimeout(() => {
                    window.location.href = '/login';
                }, 2000);
                return response;
            }
            
            // Verifica se a resposta é 403 (proibido)
            if (response.status === 403) {
                showNotification('Acesso negado.', 'error');
                return response;
            }
            
            return response;
        } catch (error) {
            console.error('Erro na requisição:', error);
            showNotification('Erro de conexão com o servidor', 'error');
            throw error;
        }
    };
}

// Utilitário para formatar moeda
function formatCurrency(value) {
    return new Intl.NumberFormat('pt-BR', {
        style: 'currency',
        currency: 'BRL'
    }).format(value);
}

// Utilitário para formatar data
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('pt-BR', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric'
    });
}

// Exportar funções para uso global
window.InNovaEcom = {
    showNotification,
    formatCurrency,
    formatDate,
    updateCartCount
};