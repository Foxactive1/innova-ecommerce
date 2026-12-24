-- Etiqueta Melhor Envio: id, rastreio, status e link de impressão.
-- Rodar uma vez no Neon (após backup) ANTES do merge/deploy.
-- Banco novo já nasce com as colunas via create_all.
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS etiqueta_id VARCHAR(100);
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS codigo_rastreio VARCHAR(100);
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS etiqueta_status VARCHAR(50);
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS etiqueta_url VARCHAR(500);
