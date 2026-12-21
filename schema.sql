-- schema_updated.sql - Esquema atualizado para os novos modelos

-- Tabela de usuários (atualizada)
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome VARCHAR(100) NOT NULL,
    email VARCHAR(120) UNIQUE NOT NULL,
    senha_hash VARCHAR(255) NOT NULL,
    telefone VARCHAR(20),
    cpf VARCHAR(14) UNIQUE,
    data_nascimento DATE,
    ativo BOOLEAN DEFAULT 1,
    email_verificado BOOLEAN DEFAULT 0,
    admin BOOLEAN DEFAULT 0,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    CHECK (LENGTH(nome) >= 2),
    CHECK (LENGTH(TRIM(nome)) = LENGTH(nome))
);

-- Tabela de endereços (nova)
CREATE TABLE IF NOT EXISTS enderecos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL,
    nome VARCHAR(100) NOT NULL,
    cep VARCHAR(10) NOT NULL,
    logradouro VARCHAR(200) NOT NULL,
    numero VARCHAR(20) NOT NULL,
    complemento VARCHAR(100),
    bairro VARCHAR(100) NOT NULL,
    cidade VARCHAR(100) NOT NULL,
    estado VARCHAR(2) NOT NULL,
    principal BOOLEAN DEFAULT 0,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    CHECK (LENGTH(cep) >= 8),
    CHECK (estado IN ('AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 
                     'MA', 'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 
                     'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'))
);

-- Tabela de categorias
CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome VARCHAR(80) UNIQUE NOT NULL,
    descricao TEXT,
    imagem_url VARCHAR(500),
    ativa BOOLEAN DEFAULT 1,
    ordem INTEGER DEFAULT 0,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    CHECK (ordem >= 0),
    CHECK (LENGTH(nome) >= 2)
);

-- Tabela de produtos (atualizada)
CREATE TABLE IF NOT EXISTS produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome VARCHAR(200) NOT NULL,
    descricao TEXT,
    descricao_curta VARCHAR(500),
    preco DECIMAL(10,2) NOT NULL,
    preco_promocional DECIMAL(10,2),
    custo DECIMAL(10,2),
    estoque INTEGER DEFAULT 0,
    estoque_minimo INTEGER DEFAULT 5,
    categoria_id INTEGER NOT NULL,
    sku VARCHAR(50) UNIQUE NOT NULL,
    peso DECIMAL(8,3),
    dimensoes JSON,
    tags VARCHAR(500),
    ativo BOOLEAN DEFAULT 1,
    destaque BOOLEAN DEFAULT 0,
    marca VARCHAR(100),
    modelo VARCHAR(100),
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (categoria_id) REFERENCES categorias(id),
    CHECK (preco > 0),
    CHECK (estoque >= 0),
    CHECK (estoque_minimo >= 0),
    CHECK (preco_promocional IS NULL OR preco_promocional > 0),
    CHECK (custo IS NULL OR custo >= 0),
    CHECK (peso IS NULL OR peso > 0)
);

-- Tabela de imagens de produtos
CREATE TABLE IF NOT EXISTS imagem_produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL,
    url VARCHAR(500) NOT NULL,
    alt_text VARCHAR(200),
    ordem INTEGER DEFAULT 0,
    principal BOOLEAN DEFAULT 0,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE,
    CHECK (ordem >= 0)
);

-- Tabela de carrinho (atualizada)
CREATE TABLE IF NOT EXISTS carrinho_itens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL,
    produto_id INTEGER NOT NULL,
    quantidade INTEGER NOT NULL DEFAULT 1,
    preco_unitario DECIMAL(10,2) NOT NULL,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE,
    UNIQUE(usuario_id, produto_id),
    CHECK (quantidade > 0),
    CHECK (preco_unitario > 0)
);

-- Tabela de pedidos (nova estrutura)
CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_pedido VARCHAR(50) UNIQUE NOT NULL,
    usuario_id INTEGER NOT NULL,
    status VARCHAR(50) DEFAULT 'pendente',
    status_pagamento VARCHAR(50) DEFAULT 'pendente',
    subtotal DECIMAL(10,2) NOT NULL,
    desconto DECIMAL(10,2) DEFAULT 0,
    frete DECIMAL(10,2) DEFAULT 0,
    total DECIMAL(10,2) NOT NULL,
    endereco_entrega JSON NOT NULL,
    metodo_entrega VARCHAR(50),
    prazo_entrega INTEGER,
    codigo_rastreamento VARCHAR(100),
    data_envio DATETIME,
    data_entrega DATETIME,
    metodo_pagamento VARCHAR(50),
    data_pagamento DATETIME,
    transacao_id VARCHAR(100),
    cupom_id INTEGER,
    cupom_codigo VARCHAR(50),
    observacoes TEXT,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    FOREIGN KEY (cupom_id) REFERENCES cupons(id),
    CHECK (subtotal >= 0),
    CHECK (desconto >= 0),
    CHECK (frete >= 0),
    CHECK (total >= 0),
    CHECK (status IN ('pendente', 'confirmado', 'processando', 'enviado', 'entregue', 'cancelado')),
    CHECK (status_pagamento IN ('pendente', 'pago', 'falha', 'reembolsado'))
);

-- Tabela de itens do pedido
CREATE TABLE IF NOT EXISTS pedido_itens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL,
    produto_id INTEGER NOT NULL,
    quantidade INTEGER NOT NULL,
    preco_unitario DECIMAL(10,2) NOT NULL,
    subtotal DECIMAL(10,2) NOT NULL,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id) ON DELETE CASCADE,
    FOREIGN KEY (produto_id) REFERENCES produtos(id),
    CHECK (quantidade > 0),
    CHECK (preco_unitario > 0),
    CHECK (subtotal > 0)
);

-- Tabela de avaliações
CREATE TABLE IF NOT EXISTS avaliacoes_produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL,
    produto_id INTEGER NOT NULL,
    pedido_item_id INTEGER,
    nota INTEGER NOT NULL,
    titulo VARCHAR(200),
    comentario TEXT,
    recomenda BOOLEAN,
    verificada BOOLEAN DEFAULT 0,
    util INTEGER DEFAULT 0,
    inutil INTEGER DEFAULT 0,
    moderada BOOLEAN DEFAULT 0,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE,
    FOREIGN KEY (pedido_item_id) REFERENCES pedido_itens(id),
    UNIQUE(usuario_id, produto_id),
    CHECK (nota >= 1 AND nota <= 5),
    CHECK (LENGTH(titulo) <= 200)
);

-- Tabela de cupons
CREATE TABLE IF NOT EXISTS cupons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo VARCHAR(50) UNIQUE NOT NULL,
    descricao VARCHAR(200),
    tipo VARCHAR(20) NOT NULL,
    valor DECIMAL(10,2) NOT NULL,
    valor_minimo DECIMAL(10,2) DEFAULT 0,
    valor_maximo_desconto DECIMAL(10,2),
    data_inicio DATETIME NOT NULL,
    data_fim DATETIME NOT NULL,
    limite_uso INTEGER,
    usado INTEGER DEFAULT 0,
    limite_por_usuario INTEGER DEFAULT 1,
    ativo BOOLEAN DEFAULT 1,
    produtos_ids JSON,
    categorias_ids JSON,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    CHECK (valor >= 0),
    CHECK (valor_minimo >= 0),
    CHECK (valor_maximo_desconto IS NULL OR valor_maximo_desconto >= 0),
    CHECK (limite_uso IS NULL OR limite_uso > 0),
    CHECK (limite_por_usuario > 0),
    CHECK (usado >= 0),
    CHECK (data_fim > data_inicio),
    CHECK (tipo IN ('percentual', 'valor_fixo', 'frete_gratis'))
);

-- Tabelas de logs (novas)
CREATE TABLE IF NOT EXISTS logs_auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER,
    acao VARCHAR(100) NOT NULL,
    tabela VARCHAR(50),
    registro_id INTEGER,
    dados_anteriores JSON,
    dados_novos JSON,
    ip VARCHAR(45),
    user_agent VARCHAR(500),
    descricao TEXT,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
);

CREATE TABLE IF NOT EXISTS logs_pedido (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL,
    status_anterior VARCHAR(50),
    status_novo VARCHAR(50) NOT NULL,
    observacao TEXT,
    usuario_id INTEGER,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id) ON DELETE CASCADE,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
);

CREATE TABLE IF NOT EXISTS logs_uso_cupom (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cupom_id INTEGER NOT NULL,
    pedido_id INTEGER NOT NULL,
    usuario_id INTEGER NOT NULL,
    valor_desconto DECIMAL(10,2),
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cupom_id) REFERENCES cupons(id),
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id),
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
);

-- Tabela de movimentação de estoque
CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL,
    tipo VARCHAR(20) NOT NULL,
    quantidade INTEGER NOT NULL,
    estoque_anterior INTEGER NOT NULL,
    estoque_atual INTEGER NOT NULL,
    motivo VARCHAR(200) NOT NULL,
    usuario_id INTEGER,
    pedido_item_id INTEGER,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
    FOREIGN KEY (pedido_item_id) REFERENCES pedido_itens(id),
    CHECK (tipo IN ('entrada', 'saida', 'ajuste_entrada', 'ajuste_saida')),
    CHECK (quantidade > 0)
);

-- Tabela de configurações do sistema
CREATE TABLE IF NOT EXISTS configuracoes_sistema (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chave VARCHAR(100) UNIQUE NOT NULL,
    valor TEXT,
    tipo VARCHAR(20) DEFAULT 'string',
    descricao VARCHAR(500),
    categoria VARCHAR(50) DEFAULT 'geral',
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ÍNDICES PARA PERFORMANCE
CREATE INDEX IF NOT EXISTS idx_usuarios_email ON usuarios(email);
CREATE INDEX IF NOT EXISTS idx_produto_categoria_ativo ON produtos(categoria_id, ativo);
CREATE INDEX IF NOT EXISTS idx_produto_destaque ON produtos(destaque, ativo);
CREATE INDEX IF NOT EXISTS idx_produto_sku ON produtos(sku);
CREATE INDEX IF NOT EXISTS idx_carrinho_usuario ON carrinho_itens(usuario_id);
CREATE INDEX IF NOT EXISTS idx_carrinho_usuario_produto ON carrinho_itens(usuario_id, produto_id);
CREATE INDEX IF NOT EXISTS idx_pedidos_numero ON pedidos(numero_pedido);
CREATE INDEX IF NOT EXISTS idx_pedidos_usuario_status ON pedidos(usuario_id, status);
CREATE INDEX IF NOT EXISTS idx_pedidos_data ON pedidos(data_criacao);
CREATE INDEX IF NOT EXISTS idx_avaliacoes_produto ON avaliacoes_produtos(produto_id, nota);
CREATE INDEX IF NOT EXISTS idx_cupons_codigo_ativo ON cupons(codigo, ativo);
CREATE INDEX IF NOT EXISTS idx_log_auditoria_data ON logs_auditoria(data_criacao);
CREATE INDEX IF NOT EXISTS idx_log_pedido_pedido ON logs_pedido(pedido_id);
CREATE INDEX IF NOT EXISTS idx_movimentacao_produto ON movimentacoes_estoque(produto_id, data_criacao);
CREATE INDEX IF NOT EXISTS idx_configuracao_chave ON configuracoes_sistema(chave);

-- Inserir configurações padrão do sistema
INSERT OR IGNORE INTO configuracoes_sistema (chave, valor, tipo, descricao, categoria) VALUES 
('sistema.nome', 'InNovaEcom', 'string', 'Nome do sistema', 'geral'),
('sistema.email_contato', 'contato@innovaecom.com', 'string', 'Email de contato', 'geral'),
('pedido.status_pendente', 'pendente', 'string', 'Status inicial do pedido', 'pedidos'),
('pedido.status_confirmado', 'confirmado', 'string', 'Status de pedido confirmado', 'pedidos'),
('pedido.status_cancelado', 'cancelado', 'string', 'Status de pedido cancelado', 'pedidos'),
('frete.valor_fixo', '15.00', 'float', 'Valor fixo do frete', 'frete'),
('frete.ativo', 'true', 'boolean', 'Se o sistema de frete está ativo', 'frete'),
('pagamento.metodos', '["cartao", "boleto", "pix"]', 'json', 'Métodos de pagamento disponíveis', 'pagamento'),
('estoque.ativo', 'true', 'boolean', 'Controle de estoque ativo', 'estoque'),
('notificacao.email_pedido', 'true', 'boolean', 'Enviar email de confirmação de pedido', 'notificacao'),
('site.manutencao', 'false', 'boolean', 'Modo manutenção do site', 'site');

-- Criar usuário admin padrão
INSERT OR IGNORE INTO usuarios (nome, email, senha_hash, admin, email_verificado, ativo) 
VALUES ('Administrador', 'admin@innovaecom.com', 'pbkdf2:sha256:260000$salt$hash', 1, 1, 1);

-- Inserir categorias padrão
INSERT OR IGNORE INTO categorias (nome, descricao, ordem, ativa) VALUES
('Eletrônicos', 'Produtos eletrônicos e tecnologia', 1, 1),
('Moda', 'Roupas e acessórios', 2, 1),
('Casa & Decoração', 'Itens para casa e decoração', 3, 1),
('Esportes', 'Artigos esportivos e fitness', 4, 1),
('Livros', 'Livros e materiais educativos', 5, 1),
('Beleza', 'Produtos de beleza e cuidados pessoais', 6, 1),
('Brinquedos', 'Brinquedos e jogos', 7, 1),
('Automotivo', 'Produtos para automóveis', 8, 1);

-- Triggers para atualização automática
CREATE TRIGGER IF NOT EXISTS atualizar_carrinho_timestamp 
    AFTER UPDATE ON carrinho_itens
BEGIN
    UPDATE carrinho_itens 
    SET data_atualizacao = CURRENT_TIMESTAMP 
    WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS atualizar_produto_timestamp 
    AFTER UPDATE ON produtos
BEGIN
    UPDATE produtos 
    SET data_atualizacao = CURRENT_TIMESTAMP 
    WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS atualizar_usuario_timestamp 
    AFTER UPDATE ON usuarios
BEGIN
    UPDATE usuarios 
    SET data_atualizacao = CURRENT_TIMESTAMP 
    WHERE id = NEW.id;
END;

-- Trigger para atualizar estoque quando item é adicionado ao pedido
CREATE TRIGGER IF NOT EXISTS atualizar_estoque_pedido
    AFTER INSERT ON pedido_itens
BEGIN
    UPDATE produtos 
    SET estoque = estoque - NEW.quantidade
    WHERE id = NEW.produto_id;
    
    -- Registrar movimentação de estoque
    INSERT INTO movimentacoes_estoque 
    (produto_id, tipo, quantidade, estoque_anterior, estoque_atual, motivo, pedido_item_id)
    VALUES (
        NEW.produto_id,
        'saida',
        NEW.quantidade,
        (SELECT estoque + NEW.quantidade FROM produtos WHERE id = NEW.produto_id),
        (SELECT estoque FROM produtos WHERE id = NEW.produto_id),
        'Venda - Pedido ' || (SELECT numero_pedido FROM pedidos WHERE id = NEW.pedido_id),
        NEW.id
    );
END;

-- Trigger para devolver estoque quando pedido é cancelado
CREATE TRIGGER IF NOT EXISTS devolver_estoque_cancelamento
    AFTER UPDATE OF status ON pedidos
    WHEN NEW.status = 'cancelado' AND OLD.status != 'cancelado'
BEGIN
    UPDATE produtos
    SET estoque = estoque + (
        SELECT quantidade 
        FROM pedido_itens 
        WHERE pedido_id = NEW.id AND produto_id = produtos.id
    )
    WHERE id IN (SELECT produto_id FROM pedido_itens WHERE pedido_id = NEW.id);
    
    -- Registrar movimentação de estoque
    INSERT INTO movimentacoes_estoque 
    (produto_id, tipo, quantidade, estoque_anterior, estoque_atual, motivo, pedido_item_id)
    SELECT 
        pi.produto_id,
        'entrada',
        pi.quantidade,
        p.estoque - pi.quantidade,
        p.estoque,
        'Cancelamento - Pedido ' || NEW.numero_pedido,
        pi.id
    FROM pedido_itens pi
    JOIN produtos p ON p.id = pi.produto_id
    WHERE pi.pedido_id = NEW.id;
END;

-- Comentários sobre as tabelas
/*
usuarios: Armazena informações dos usuários com validações aprimoradas
enderecos: Endereços dos usuários com validação de CEP e estado
produtos: Produtos com controle de estoque, custo e margem
carrinho_itens: Itens no carrinho com preços atualizados
pedidos: Pedidos com fluxo completo de status
cupons: Sistema avançado de cupons com limites
logs_*: Sistema completo de logs para auditoria
configuracoes_sistema: Configurações dinâmicas do sistema
*/