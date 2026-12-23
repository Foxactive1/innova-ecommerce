-- Produtos inseridos via SQL direto podem ter NULL em colunas com default
-- apenas no Python. Rodar uma vez no Neon (após backup).
UPDATE produtos SET estoque = 0 WHERE estoque IS NULL;
UPDATE produtos SET estoque_minimo = 5 WHERE estoque_minimo IS NULL;
UPDATE produtos SET ativo = TRUE WHERE ativo IS NULL;
UPDATE produtos SET destaque = FALSE WHERE destaque IS NULL;
