"""Baseline de regressão logística da falha em 14 dias (ml/src/baseline_logistico.py)."""
import numpy as np
import pandas as pd

import baseline_logistico as B
from parque_features import FEATURES


def _dados(n_dias: int, inicio: str, semente: int) -> pd.DataFrame:
    rng = np.random.default_rng(semente)
    linhas = n_dias * 20
    df = pd.DataFrame(rng.normal(size=(linhas, len(FEATURES))), columns=FEATURES)
    df["data"] = np.repeat(pd.date_range(inicio, periods=n_dias), 20)
    risco = 1 / (1 + np.exp(-(2.5 * df[FEATURES[0]] - 3.5)))
    df["y"] = (rng.uniform(size=linhas) < risco).astype(int)
    df["rotulo_completo"] = True
    return df


def test_matriz_conta_cada_caso():
    m = B.matriz(np.array([1, 1, 0, 0, 0]), np.array([0.9, 0.1, 0.8, 0.2, 0.1]), 0.5)
    assert (m["vp"], m["fn"], m["fp"], m["vn"]) == (1, 1, 1, 2)


def test_logistica_aprende_o_sinal_e_mede_validacao_e_teste():
    r = B.treinar_logistica(_dados(60, "2025-01-01", 1), _dados(20, "2025-03-15", 2), _dados(20, "2025-04-20", 3))
    assert r["metricas"]["teste_roc_auc"] > 0.8          # o sinal está no 1º atributo
    assert {"val_pr_auc", "teste_pr_auc", "teste_f1"} <= set(r["metricas"])
    assert next(iter(r["coeficientes"])) == FEATURES[0]  # o coeficiente maior é o do atributo com sinal
