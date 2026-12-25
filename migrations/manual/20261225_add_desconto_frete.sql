-- Auditoria do frete grátis: valor do frete que deixou de ser cobrado
-- (cupom frete_gratis ou limiar de frete grátis).
-- Rodar uma vez no Neon (após backup) ANTES do merge/deploy do lote 4:
-- o código novo seleciona desconto_frete em toda consulta de pedidos.
-- Banco novo já nasce com a coluna via create_all.
ALTER TABLE pedidos
    ADD COLUMN IF NOT EXISTS desconto_frete NUMERIC(10, 2) NOT NULL DEFAULT 0;
