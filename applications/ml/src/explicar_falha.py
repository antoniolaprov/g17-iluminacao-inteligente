"""
Por que cada luminária está em risco: explicação das previsões do modelo de falha em 14 dias.

Para cada luminária, o modelo soma a contribuição de cada atributo (em log-odds) ao risco de base do
parque. Contribuição positiva aumenta o risco; negativa reduz. No XGBoost, essas contribuições são os
valores SHAP de árvore calculados pela própria biblioteca (pred_contribs), sem dependência nova. No
Random Forest, usa a decomposição dos caminhos das árvores (a contribuição de cada divisão vai para o
atributo usado nela).

As contribuições explicam a ordem do risco do modelo antes da calibração. A calibração só muda a
escala (é monotônica), então os fatores que mais pesam continuam os mesmos.

Uso (no código):
    from explicar_falha import explicar
    explicacoes = explicar(modelo, linhas)   # linhas = DataFrame com id_luminaria + FEATURES
"""

import numpy as np
import pandas as pd

from parque_features import features_do_modelo


def num(valor: float, casas: int = 1, sinal: bool = False) -> str:
    """Número no formato brasileiro: 1.234,5 (com + na frente se sinal=True)."""
    texto = f"{valor:{'+' if sinal else ''},.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _direcao(v: float) -> str:
    return "subindo" if v > 0 else "caindo"


# Frase para cada atributo, no formato que o gestor entende. v é o valor do atributo.
TEXTOS = {
    "dias_cintilando_30d": lambda v: f"cintilou em {num(v, 0)} dos últimos 30 dias",
    "cintilando_7d": lambda v: f"cintilou em {num(v, 0)} dos últimos 7 dias",
    "fator_arrhenius_30d": lambda v: f"calor acelerando o desgaste ({num(v, 2)}× o ritmo de referência)",
    "horas_efetivas_est": lambda v: f"{num(v, 0)} horas efetivas de uso (horas × efeito do calor)",
    "dias_desde_ultima_falha": lambda v: ("sem queima registrada nos últimos 2 anos" if v >= 730
                                          else f"{num(v, 0)} dias desde a última queima"),
    "ripple_pct": lambda v: f"ondulação da corrente de {num(v)}% no último dia",
    "ripple_7d": lambda v: f"ondulação da corrente alta na semana (média de {num(v)}%)",
    "ripple_max_7d": lambda v: f"pico de ondulação da corrente de {num(v)}% na semana",
    "ripple_tendencia": lambda v: f"ondulação da corrente {_direcao(v)} ({num(v, 1, True)} pontos)",
    "carga_rel": lambda v: f"consumo {num(100 * (v - 1), 1, True)}% em relação ao esperado no último dia",
    "carga_rel_7d": lambda v: f"consumo {num(100 * (v - 1), 1, True)}% em relação ao esperado na semana (driver desgastado puxa mais)",
    "carga_tendencia": lambda v: f"consumo {_direcao(v)} ({num(100 * v, 2, True)} pontos percentuais)",
    "horas_acumuladas": lambda v: f"{num(v, 0)} horas de uso acumuladas",
    "ciclos_acumulados": lambda v: f"{num(v, 0)} acendimentos acumulados",
    "ciclos_7d": lambda v: f"{num(v, 0)} acendimentos na última semana (religamentos indicam defeito)",
    "temp_media_c": lambda v: f"driver a {num(v)} °C no último dia",
    "temp_7d": lambda v: f"driver a {num(v)} °C na média da semana",
    "temp_30d": lambda v: f"driver a {num(v)} °C na média do mês",
    "temp_max_7d": lambda v: f"pico de {num(v)} °C no driver na semana",
    "temp_tendencia": lambda v: f"temperatura {_direcao(v)} ({num(v, 1, True)} °C na semana em relação ao mês)",
    "tensao_max_7d": lambda v: f"pico de tensão de {num(v, 0)} V na semana",
    "tensao_min_7d": lambda v: f"tensão mínima de {num(v, 0)} V na semana",
    "surtos_7d": lambda v: f"{num(v, 0)} surto(s) de tensão na semana",
    "surtos_30d": lambda v: f"{num(v, 0)} surto(s) de tensão no mês",
    "surtos_90d": lambda v: f"{num(v, 0)} surto(s) de tensão nos últimos 90 dias",
    "potencia_w": lambda v: f"luminária de {num(v, 0)} W (mais potência, mais calor no driver)",
}
EPOCA = ("mes_sin", "mes_cos")      # os dois juntos viram um fator só: a época do ano


def modelo_base(modelo):
    """Tira as camadas de calibração (CalibratedClassifierCV / FrozenEstimator) e devolve o modelo de árvores."""
    m = modelo
    for _ in range(5):
        if hasattr(m, "calibrated_classifiers_"):
            m = m.calibrated_classifiers_[0].estimator
        elif m.__class__.__name__ == "FrozenEstimator":
            m = m.estimator
        else:
            break
    return m


def _contribuicoes_xgboost(m, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    import xgboost as xgb
    contrib = m.get_booster().predict(xgb.DMatrix(X), pred_contribs=True)
    return contrib[:, :-1], contrib[:, -1]


def _contribuicoes_floresta(m, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Decomposição pelos caminhos das árvores, na escala da probabilidade da classe 1."""
    Xv = X.to_numpy(dtype=np.float32)
    total, base = np.zeros(Xv.shape), np.zeros(len(Xv))
    for arvore in m.estimators_:
        t = arvore.tree_
        valor = t.value[:, 0, 1] / t.value[:, 0, :].sum(axis=1)       # P(classe 1) em cada nó
        caminhos = arvore.decision_path(Xv)
        base += valor[0]
        for i in range(len(Xv)):
            nos = caminhos.indices[caminhos.indptr[i]:caminhos.indptr[i + 1]]
            for pai, filho in zip(nos[:-1], nos[1:]):
                total[i, t.feature[pai]] += valor[filho] - valor[pai]
    n = len(m.estimators_)
    return total / n, base / n


def contribuicoes(modelo, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, str]:
    """Matriz (linhas x atributos) de contribuições, valor de base e a escala usada."""
    m = modelo_base(modelo)
    X = X[features_do_modelo(modelo)]
    if hasattr(m, "get_booster"):
        c, b = _contribuicoes_xgboost(m, X)
        return c, b, "log-odds"
    if hasattr(m, "estimators_"):
        c, b = _contribuicoes_floresta(m, X)
        return c, b, "probabilidade"
    raise TypeError(f"Explicação não disponível para o modelo {type(m).__name__}")


def _fatores(linha: pd.Series, contrib: np.ndarray, colunas: list[str]) -> list[dict]:
    fatores = []
    for atributo, valor_c in zip(colunas, contrib):
        if atributo in EPOCA:
            continue
        valor = float(linha[atributo])
        fatores.append({"atributo": atributo, "valor": round(valor, 4), "contribuicao": round(float(valor_c), 4),
                        "texto": TEXTOS[atributo](valor) if atributo in TEXTOS else f"{atributo} = {num(valor, 2)}"})
    epoca = float(sum(c for a, c in zip(colunas, contrib) if a in EPOCA))
    fatores.append({"atributo": "mes", "valor": None, "contribuicao": round(epoca, 4),
                    "texto": "época do ano (a sazonalidade da Emlurb tem mais falhas em julho e agosto)"})
    return fatores


def explicar(modelo, linhas: pd.DataFrame, top: int = 3) -> list[dict]:
    """Para cada linha (luminária num dia): os `top` fatores que mais aumentam e os que mais reduzem o risco."""
    if linhas.empty:
        return []
    c, base, escala = contribuicoes(modelo, linhas)
    colunas = features_do_modelo(modelo)
    prob = modelo.predict_proba(linhas[colunas])[:, 1]
    saida = []
    for i, (_, linha) in enumerate(linhas.iterrows()):
        fatores = sorted(_fatores(linha, c[i], colunas), key=lambda f: f["contribuicao"], reverse=True)
        aumentam = [f for f in fatores if f["contribuicao"] > 0][:top]
        reduzem = [f for f in reversed(fatores) if f["contribuicao"] < 0][:top]
        saida.append({
            "id_luminaria": linha.get("id_luminaria"), "data": str(pd.Timestamp(linha["data"]).date()) if "data" in linha else None,
            "prob_falha_14d": round(float(prob[i]), 5), "escala": escala, "base": round(float(base[i]), 4),
            "aumentam": aumentam, "reduzem": reduzem,
            "resumo": "; ".join(f["texto"] for f in aumentam) or "nenhum fator acima do normal do parque",
        })
    return saida
