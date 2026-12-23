-- Cotação de frete Melhor Envio: opção escolhida no checkout.
-- Rodar uma vez no Neon (após backup). Banco novo já nasce com as colunas.
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS tipo_frete VARCHAR(100);
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS frete_servico_id VARCHAR(50);
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS prazo_entrega_dias INTEGER;
