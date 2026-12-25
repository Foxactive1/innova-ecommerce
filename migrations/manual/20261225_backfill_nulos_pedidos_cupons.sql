-- Backfill opcional de NULLs legados (inserções via SQL direto).
-- O código já tolera None; isto só normaliza os dados. Rodar uma vez.
UPDATE pedidos SET desconto = 0 WHERE desconto IS NULL;
UPDATE pedidos SET frete = 0 WHERE frete IS NULL;
UPDATE pedidos SET subtotal = 0 WHERE subtotal IS NULL;
UPDATE cupons SET valor_minimo = 0 WHERE valor_minimo IS NULL;
UPDATE cupons SET usado = 0 WHERE usado IS NULL;
