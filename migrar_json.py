import json
from datetime import datetime

def migrar_produtos(produtos_antigos):
    novos_produtos = []
    for produto in produtos_antigos:
        novo_produto = {
            **produto,
            "avaliacoes": [],
            "imagens_adicionais": [],
            "variacoes": [],
            "frete": {
                "peso": 0.5,  # Valor padrão, ajustar conforme necessário
                "dimensoes": {"altura": 20, "largura": 10, "profundidade": 5},
                "tipo": "expresso"
            },
            "data_cadastro": datetime.now().strftime("%Y-%m-%d"),
            "disponivel": True,
            "destaque": False
        }
        
        # Converter especificações para o novo formato
        if "especificacoes" in produto and isinstance(produto["especificacoes"], dict):
            novo_produto["especificacoes"] = [
                {"nome": k, "valor": v} 
                for k, v in produto["especificacoes"].items()
            ]
            
        novos_produtos.append(novo_produto)
    return novos_produtos

# Carregar arquivo atual
with open('produtos.json', 'r', encoding='utf-8') as f:
    produtos = json.load(f)

# Migrar para novo formato
novos_produtos = migrar_produtos(produtos)

# Salvar novo arquivo
with open('produtos_novo.json', 'w', encoding='utf-8') as f:
    json.dump(novos_produtos, f, indent=2, ensure_ascii=False)